"""Asynchronous account-deletion handling.

Order of operations inside one transaction:
1. delete the track_identity_link rows of the member;
2. null contact_id on every raw event of the member (kept for aggregates);
3. anonymise aggregate rows: contact_id -> NULL and anon_id -> salted HMAC;
4. append an audit_log row with counts and a hashed contact reference.

The request row is the queue: pending -> running -> completed / failed. The
worker claims rows with SKIP LOCKED on PostgreSQL, so several workers can run.
"""
from __future__ import annotations

import hashlib
import hmac
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.core.config import load_settings, require_salt
from app.core.models import (
    AuditLog,
    DeletionRequest,
    TrackDailyAggregate,
    TrackEvent,
    TrackIdentityLink,
    utcnow,
)

ANON_PREFIX = "anon_"
PROCESSABLE = ("pending", "running")


def _require_salt(salt: str | None) -> str:
    if salt:
        return salt
    return require_salt()


def hash_identifier(value: str, salt: str | None = None) -> str:
    """Deterministic, non-reversible reference used in audit rows."""
    secret = _require_salt(salt).encode("utf-8")
    digest = hmac.new(secret, value.encode("utf-8"), hashlib.sha256).hexdigest()
    return "ref_" + digest[:32]


def anonymise_anon_id(anon_id: str, salt: str | None = None) -> str:
    secret = _require_salt(salt).encode("utf-8")
    digest = hmac.new(secret, anon_id.encode("utf-8"), hashlib.sha256).hexdigest()
    return ANON_PREFIX + digest[:40]


def enqueue_deletion(
    session: Session,
    *,
    org_id: str,
    site_id: str,
    contact_id: str,
    requested_by: str = "member",
) -> DeletionRequest:
    """Create a pending request; duplicates are coalesced onto the open row."""
    existing = session.scalars(
        select(DeletionRequest).where(
            DeletionRequest.org_id == org_id,
            DeletionRequest.contact_id == contact_id,
            DeletionRequest.status.in_(PROCESSABLE),
        )
    ).first()
    if existing is not None:
        return existing
    request = DeletionRequest(
        org_id=org_id,
        site_id=site_id,
        contact_id=contact_id,
        status="pending",
        requested_by=requested_by,
        created_by=requested_by,
    )
    session.add(request)
    session.flush()
    return request


def reclaim_stale(session: Session, stale_seconds: int | None = None) -> int:
    """Return crashed 'running' requests to the queue."""
    timeout = stale_seconds if stale_seconds is not None else load_settings().deletion_stale_seconds
    cutoff = utcnow() - timedelta(seconds=timeout)
    result = session.execute(
        update(DeletionRequest)
        .where(DeletionRequest.status == "running", DeletionRequest.started_at < cutoff)
        .values(status="pending", updated_at=utcnow())
    )
    session.commit()
    return int(result.rowcount or 0)


def requeue_failed(session: Session, max_attempts: int = 3) -> int:
    """Put failed requests with remaining retries back into the queue."""
    result = session.execute(
        update(DeletionRequest)
        .where(
            DeletionRequest.status == "failed",
            DeletionRequest.attempts < max_attempts,
        )
        .values(status="pending", updated_at=utcnow())
    )
    session.commit()
    return int(result.rowcount or 0)


def _batch_size(override: int | None = None) -> int:
    if override:
        return max(1, override)
    return max(1, load_settings().deletion_batch_size)


def _null_event_contact_ids(
    session: Session, org_id: str, contact_id: str, batch_size: int
) -> int:
    """Clear contact_id in bounded batches so a big table is never locked at once."""
    total = 0
    while True:
        ids = session.scalars(
            select(TrackEvent.id)
            .where(TrackEvent.org_id == org_id, TrackEvent.contact_id == contact_id)
            .limit(batch_size)
        ).all()
        if not ids:
            break
        result = session.execute(
            update(TrackEvent)
            .where(TrackEvent.id.in_(ids))
            .values(contact_id=None, updated_at=utcnow())
        )
        total += int(result.rowcount or 0)
        session.commit()
    return total


def _anonymise_aggregates(
    session: Session, org_id: str, contact_id: str, secret: str, batch_size: int
) -> int:
    total = 0
    while True:
        rows = session.scalars(
            select(TrackDailyAggregate)
            .where(
                TrackDailyAggregate.org_id == org_id,
                TrackDailyAggregate.contact_id == contact_id,
            )
            .limit(batch_size)
        ).all()
        if not rows:
            break
        for row in rows:
            target = anonymise_anon_id(row.anon_id, secret)
            existing = session.scalars(
                select(TrackDailyAggregate).where(
                    TrackDailyAggregate.org_id == org_id,
                    TrackDailyAggregate.stat_date == row.stat_date,
                    TrackDailyAggregate.event_key == row.event_key,
                    TrackDailyAggregate.anon_id == target,
                    TrackDailyAggregate.id != row.id,
                )
            ).first()
            if existing is not None:
                # The deterministic HMAC landed on an existing anonymous row:
                # merge counts so uq_track_agg_key is never violated.
                existing.event_count += row.event_count
                existing.updated_at = utcnow()
                session.delete(row)
            else:
                row.contact_id = None
                row.anon_id = target
                row.updated_at = utcnow()
        total += len(rows)
        session.commit()
    return total


def process_deletion(
    session: Session,
    request: DeletionRequest,
    *,
    salt: str | None = None,
    batch_size: int | None = None,
) -> dict[str, Any]:
    """Run the purge for one claimed request.

    Identity links go first, then raw-event contact_id is nulled and aggregates
    are anonymised in bounded batches (committed per batch), so a large
    track_event table is never locked by one long transaction. Every step is
    idempotent: a re-run after a crash continues where the last batch stopped.
    """
    if request.status == "completed":
        return {"request_id": request.id, "skipped": True, "status": "completed"}

    secret = _require_salt(salt)
    size = _batch_size(batch_size)
    org_id = request.org_id
    contact_id = request.contact_id
    request_id = request.id
    site_id = request.site_id
    requested_by = request.requested_by

    links = session.execute(
        delete(TrackIdentityLink).where(
            TrackIdentityLink.org_id == org_id,
            TrackIdentityLink.contact_id == contact_id,
        )
    ).rowcount or 0
    session.commit()

    events = _null_event_contact_ids(session, org_id, contact_id, size)
    aggregates = _anonymise_aggregates(session, org_id, contact_id, secret, size)

    request = session.get(DeletionRequest, request_id)
    request.status = "completed"
    request.completed_at = utcnow()
    request.updated_at = utcnow()
    request.last_error = None

    session.add(
        AuditLog(
            org_id=org_id,
            site_id=site_id,
            actor_id=requested_by,
            action="member.deletion.completed",
            target_type="contact",
            target_id=hash_identifier(contact_id, secret),
            detail={
                "request_id": request_id,
                "identity_links_deleted": links,
                "events_anonymised": events,
                "aggregates_anonymised": aggregates,
                "batch_size": size,
                "status": "completed",
            },
        )
    )
    session.flush()
    return {
        "request_id": request.id,
        "skipped": False,
        "identity_links_deleted": links,
        "events_anonymised": events,
        "aggregates_anonymised": aggregates,
        "batch_size": size,
        "status": "completed",
    }


def _claim_one(session: Session) -> DeletionRequest | None:
    stmt = (
        select(DeletionRequest)
        .where(DeletionRequest.status == "pending")
        .order_by(DeletionRequest.requested_at)
        .limit(1)
    )
    if session.get_bind().dialect.name == "postgresql":
        stmt = stmt.with_for_update(skip_locked=True)
    request = session.scalars(stmt).first()
    if request is None:
        return None
    request.status = "running"
    request.attempts = (request.attempts or 0) + 1
    request.started_at = utcnow()
    request.updated_at = utcnow()
    session.commit()
    return request


def run_pending(
    session_factory,
    *,
    limit: int = 20,
    salt: str | None = None,
    batch_size: int | None = None,
) -> list[dict[str, Any]]:
    """Worker entry point: claim and process up to *limit* requests."""
    results: list[dict[str, Any]] = []
    for _ in range(limit):
        session = session_factory()
        try:
            request = _claim_one(session)
            if request is None:
                return results
            request_id = request.id
            try:
                results.append(
                    process_deletion(session, request, salt=salt, batch_size=batch_size)
                )
                session.commit()
            except Exception as exc:  # noqa: BLE001 - recorded for retry
                session.rollback()
                failed = session.get(DeletionRequest, request_id)
                if failed is not None:
                    failed.status = "failed"
                    failed.last_error = str(exc)[:500]
                    failed.updated_at = utcnow()
                    session.commit()
                results.append({"request_id": request_id, "status": "failed", "error": str(exc)})
        finally:
            session.close()
    return results
