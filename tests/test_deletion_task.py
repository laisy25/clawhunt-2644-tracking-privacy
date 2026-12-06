from __future__ import annotations

import json
from datetime import timedelta

from sqlalchemy import func, select

from app.core import db
from app.core.models import (
    AuditLog,
    DeletionRequest,
    TrackDailyAggregate,
    TrackEvent,
    TrackIdentityLink,
    utcnow,
)
from app.deletion import service as deletion_service
from app.deletion.service import (
    enqueue_deletion,
    process_deletion,
    reclaim_stale,
    requeue_failed,
    run_pending,
)


def _seed_member(session, *, org_id: str = "org-a", contact_id: str = "contact-1") -> None:
    session.add(
        TrackIdentityLink(
            org_id=org_id, site_id="site-1", contact_id=contact_id, anon_id="anon-1"
        )
    )
    for index in range(3):
        session.add(
            TrackEvent(
                org_id=org_id,
                site_id="site-1",
                event_key="page_view",
                anon_id="anon-1",
                contact_id=contact_id,
                props={"route": f"pages/{index}"},
            )
        )
    for index in range(2):
        session.add(
            TrackDailyAggregate(
                org_id=org_id,
                site_id="site-1",
                stat_date=f"2026-12-0{index + 1}",
                event_key="page_view",
                anon_id="anon-1",
                contact_id=contact_id,
                event_count=2,
            )
        )
    session.commit()


def _count(session, model, *where) -> int:
    statement = select(func.count()).select_from(model)
    for clause in where:
        statement = statement.where(clause)
    return int(session.scalar(statement) or 0)


def test_deletion_nulls_contact_id_on_all_raw_events(engine):
    factory = db.get_session_factory()
    with factory() as session:
        _seed_member(session)
        request = enqueue_deletion(
            session, org_id="org-a", site_id="site-1", contact_id="contact-1"
        )
        session.commit()
        request_id = request.id

    results = run_pending(factory)
    assert [item["status"] for item in results] == ["completed"]
    assert results[0]["events_anonymised"] == 3

    with factory() as session:
        assert _count(session, TrackEvent, TrackEvent.contact_id == "contact-1") == 0
        assert _count(session, TrackIdentityLink) == 0
        aggregates = session.scalars(select(TrackDailyAggregate)).all()
        assert len(aggregates) == 2
        for row in aggregates:
            assert row.contact_id is None
            assert row.anon_id.startswith("anon_")
        audit = session.scalars(
            select(AuditLog).where(AuditLog.action == "member.deletion.completed")
        ).one()
        assert audit.target_id.startswith("ref_")
        assert "contact-1" not in json.dumps(audit.detail)
        assert audit.detail["identity_links_deleted"] == 1
        assert audit.detail["aggregates_anonymised"] == 2
        assert audit.detail["request_id"] == request_id
        stored = session.get(DeletionRequest, request_id)
        assert stored.status == "completed"
        assert stored.completed_at is not None


def test_deletion_is_scoped_to_one_org(engine):
    factory = db.get_session_factory()
    with factory() as session:
        _seed_member(session, org_id="org-a", contact_id="contact-1")
        _seed_member(session, org_id="org-b", contact_id="contact-1")
        enqueue_deletion(session, org_id="org-a", site_id="site-1", contact_id="contact-1")
        session.commit()

    run_pending(factory)
    with factory() as session:
        assert _count(session, TrackEvent, TrackEvent.org_id == "org-a", TrackEvent.contact_id.is_(None)) == 3
        assert _count(session, TrackEvent, TrackEvent.org_id == "org-b", TrackEvent.contact_id == "contact-1") == 3
        assert _count(session, TrackIdentityLink, TrackIdentityLink.org_id == "org-b") == 1


def test_completed_request_is_idempotent(engine):
    factory = db.get_session_factory()
    with factory() as session:
        _seed_member(session)
        request = enqueue_deletion(
            session, org_id="org-a", site_id="site-1", contact_id="contact-1"
        )
        session.commit()
        request_id = request.id

    run_pending(factory)
    assert run_pending(factory) == []

    with factory() as session:
        stored = session.get(DeletionRequest, request_id)
        result = process_deletion(session, stored)
        session.commit()
        assert result["skipped"] is True
        assert _count(session, AuditLog) == 1


def test_failed_request_is_requeued_and_completes(engine, monkeypatch):
    factory = db.get_session_factory()
    with factory() as session:
        _seed_member(session)
        request = enqueue_deletion(
            session, org_id="org-a", site_id="site-1", contact_id="contact-1"
        )
        session.commit()
        request_id = request.id

    real_process = deletion_service.process_deletion

    def boom(*args, **kwargs):
        raise RuntimeError("transient database error")

    monkeypatch.setattr(deletion_service, "process_deletion", boom)
    failed = run_pending(factory)
    assert failed[0]["status"] == "failed"

    monkeypatch.setattr(deletion_service, "process_deletion", real_process)
    with factory() as session:
        assert requeue_failed(session) == 1
    retried = run_pending(factory)
    assert retried[0]["status"] == "completed"

    with factory() as session:
        stored = session.get(DeletionRequest, request_id)
        assert stored.status == "completed"
        assert stored.attempts == 2


def test_aggregate_anon_collision_merges_counts(engine):
    from app.deletion.service import anonymise_anon_id

    factory = db.get_session_factory()
    with factory() as session:
        session.add(
            TrackIdentityLink(
                org_id="org-a", site_id="site-1", contact_id="contact-1", anon_id="anon-1"
            )
        )
        session.add(
            TrackDailyAggregate(
                org_id="org-a",
                site_id="site-1",
                stat_date="2026-12-05",
                event_key="page_view",
                anon_id="anon-1",
                contact_id="contact-1",
                event_count=2,
            )
        )
        session.add(
            TrackDailyAggregate(
                org_id="org-a",
                site_id="site-1",
                stat_date="2026-12-05",
                event_key="page_view",
                anon_id=anonymise_anon_id("anon-1"),
                contact_id=None,
                event_count=7,
            )
        )
        enqueue_deletion(session, org_id="org-a", site_id="site-1", contact_id="contact-1")
        session.commit()

    results = run_pending(factory)
    assert results[0]["status"] == "completed"

    with factory() as session:
        rows = session.scalars(select(TrackDailyAggregate)).all()
        assert len(rows) == 1
        assert rows[0].event_count == 9
        assert rows[0].contact_id is None
        assert rows[0].anon_id == anonymise_anon_id("anon-1")


def test_deletion_batches_cover_every_page_of_raw_events(engine):
    factory = db.get_session_factory()
    with factory() as session:
        session.add(
            TrackIdentityLink(
                org_id="org-a", site_id="site-1", contact_id="contact-1", anon_id="anon-1"
            )
        )
        for index in range(5):
            session.add(
                TrackEvent(
                    org_id="org-a",
                    site_id="site-1",
                    event_key="page_view",
                    anon_id="anon-1",
                    contact_id="contact-1",
                    props={"route": f"p{index}"},
                )
            )
        request = enqueue_deletion(
            session, org_id="org-a", site_id="site-1", contact_id="contact-1"
        )
        session.commit()
        request_id = request.id

    results = run_pending(factory, batch_size=2)
    assert results[0]["status"] == "completed"
    assert results[0]["events_anonymised"] == 5
    assert results[0]["batch_size"] == 2

    with factory() as session:
        assert _count(session, TrackEvent, TrackEvent.org_id == "org-a") == 5
        assert _count(
            session,
            TrackEvent,
            TrackEvent.org_id == "org-a",
            TrackEvent.contact_id.is_not(None),
        ) == 0
        audit = session.scalars(
            select(AuditLog).where(AuditLog.action == "member.deletion.completed")
        ).one()
        assert audit.detail["batch_size"] == 2
        assert session.get(DeletionRequest, request_id).status == "completed"


def test_stale_running_request_is_reclaimed(engine):
    factory = db.get_session_factory()
    with factory() as session:
        request = enqueue_deletion(
            session, org_id="org-a", site_id="site-1", contact_id="contact-9"
        )
        request.status = "running"
        request.started_at = utcnow() - timedelta(seconds=999)
        session.commit()
        request_id = request.id
        assert reclaim_stale(session, stale_seconds=300) == 1
        assert session.get(DeletionRequest, request_id).status == "pending"
