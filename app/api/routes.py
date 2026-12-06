"""HTTP surface: batch event upload and member deletion requests."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import db
from app.core.models import DeletionRequest, TrackEvent
from app.deletion.service import enqueue_deletion
from app.tracking.ingest import ingest_events
from app.tracking.registry import EVENTS
from app.tracking.scrub import scrub_props

router = APIRouter()


class EventIn(BaseModel):
    event_key: str = Field(min_length=1, max_length=64)
    anon_id: str = Field(min_length=8, max_length=64)
    contact_id: str | None = Field(default=None, max_length=64)
    occurred_at: datetime | None = None
    props: dict[str, Any] = Field(default_factory=dict)


class TrackBatch(BaseModel):
    events: list[EventIn] = Field(min_length=1, max_length=20)


class DeletionRequestIn(BaseModel):
    site_id: str = Field(default="site-default", max_length=36)
    reason_code: str = Field(default="member_initiated", max_length=32)


def get_session():
    factory = db.get_session_factory()
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def org_context(
    x_org_id: str = Header(..., alias="X-Org-Id"),
    x_site_id: str = Header(default="site-default", alias="X-Site-Id"),
) -> tuple[str, str]:
    """S2-IAM integration point: real deployment resolves org/site from the token."""
    org = x_org_id.strip()
    if not org:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="missing org")
    return org, x_site_id.strip() or "site-default"


@router.get("/events", summary="List the 13 tracked events")
def list_events() -> dict[str, Any]:
    return {
        "events": [
            {"event_key": spec.key, "title": spec.title, "identity_linked": spec.identity_linked}
            for spec in EVENTS.values()
        ],
        "count": len(EVENTS),
    }


@router.post("/track/events", status_code=status.HTTP_202_ACCEPTED)
def upload_events(
    batch: TrackBatch,
    ctx: tuple[str, str] = Depends(org_context),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    org_id, site_id = ctx
    payload = [event.model_dump() for event in batch.events]
    result = ingest_events(session, org_id=org_id, site_id=site_id, events=payload)
    if result["accepted"] == 0 and result["rejected"]:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"message": "no event accepted", "rejected": result["rejected"]},
        )
    return result


@router.get("/track/events/{event_id}", summary="Read one stored event (scrubbed view)")
def read_event(
    event_id: str,
    ctx: tuple[str, str] = Depends(org_context),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    org_id, _ = ctx
    event = session.scalars(
        select(TrackEvent).where(TrackEvent.id == event_id, TrackEvent.org_id == org_id)
    ).first()
    if event is None:
        raise HTTPException(status_code=404, detail="event not found")
    scrubbed, _ = scrub_props(event.props)
    return {
        "id": event.id,
        "event_key": event.event_key,
        "contact_id": event.contact_id,
        "props": scrubbed,
        "occurred_at": event.occurred_at.isoformat(),
    }


@router.post(
    "/members/{contact_id}/deletion-request",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Enqueue an account deletion (processed by the async worker)",
)
def create_deletion_request(
    contact_id: str,
    body: DeletionRequestIn,
    ctx: tuple[str, str] = Depends(org_context),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    org_id, _ = ctx
    request = enqueue_deletion(
        session, org_id=org_id, site_id=body.site_id, contact_id=contact_id
    )
    return {
        "request_id": request.id,
        "status": request.status,
        "contact_id": request.contact_id,
    }


@router.get("/members/{contact_id}/deletion-request", summary="Latest deletion status")
def get_deletion_request(
    contact_id: str,
    ctx: tuple[str, str] = Depends(org_context),
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    org_id, _ = ctx
    request = session.scalars(
        select(DeletionRequest)
        .where(
            DeletionRequest.org_id == org_id,
            DeletionRequest.contact_id == contact_id,
        )
        .order_by(DeletionRequest.requested_at.desc())
    ).first()
    if request is None:
        raise HTTPException(status_code=404, detail="no deletion request")
    return {
        "request_id": request.id,
        "status": request.status,
        "attempts": request.attempts,
        "completed_at": request.completed_at.isoformat() if request.completed_at else None,
    }
