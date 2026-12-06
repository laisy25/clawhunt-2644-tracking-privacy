"""PostgreSQL 16 smoke test for the deletion task (optional, not run by pytest).

Usage:
    PG_URL=postgresql+psycopg://postgres@127.0.0.1:64763/track2644 \
    TRACK_ANON_SALT=test-salt python scripts/pg_smoke.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sqlalchemy import func, select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core import db  # noqa: E402
from app.core.models import (  # noqa: E402
    AuditLog,
    DeletionRequest,
    TrackDailyAggregate,
    TrackEvent,
    TrackIdentityLink,
)
from app.deletion.service import enqueue_deletion, run_pending  # noqa: E402


def main() -> int:
    engine = db.configure()
    db.Base.metadata.drop_all(engine)
    db.Base.metadata.create_all(engine)
    print(f"connected: {engine.url.render_as_string(hide_password=True)}")
    print(f"server: {engine.dialect.name} {engine.dialect.server_version_info}")

    session = Session(engine, expire_on_commit=False)
    for org, contact in (("org-a", "contact-1"), ("org-b", "contact-1")):
        session.add(
            TrackIdentityLink(
                org_id=org, site_id="site-1", contact_id=contact, anon_id="anon-1"
            )
        )
        for index in range(4):
            session.add(
                TrackEvent(
                    org_id=org,
                    site_id="site-1",
                    event_key="booking_paid",
                    anon_id="anon-1",
                    contact_id=contact,
                    props={"amount_cent": 128800 + index, "pay_channel": "wechat"},
                )
            )
        for index in range(2):
            session.add(
                TrackDailyAggregate(
                    org_id=org,
                    site_id="site-1",
                    stat_date=f"2026-12-0{index + 1}",
                    event_key="booking_paid",
                    anon_id="anon-1",
                    contact_id=contact,
                    event_count=2,
                )
            )
    session.commit()

    request = enqueue_deletion(
        session, org_id="org-a", site_id="site-1", contact_id="contact-1"
    )
    session.commit()
    request_id = request.id

    # SKIP LOCKED: a second worker must not see the row locked by the first one.
    stmt = (
        select(DeletionRequest)
        .where(DeletionRequest.status == "pending")
        .with_for_update(skip_locked=True)
    )
    with Session(engine) as first, Session(engine) as second:
        locked = first.scalars(stmt).first()
        assert locked is not None and locked.id == request_id
        skipped = second.scalars(stmt).first()
        assert skipped is None, "SKIP LOCKED did not skip the locked row"
        first.rollback()
    print("skip locked: PASS (second worker saw no row)")

    results = run_pending(db.get_session_factory())
    assert [item["status"] for item in results] == ["completed"], results
    assert results[0]["events_anonymised"] == 4, results

    with Session(engine) as check:
        remaining_events = check.scalar(
            select(func.count())
            .select_from(TrackEvent)
            .where(TrackEvent.org_id == "org-a", TrackEvent.contact_id == "contact-1")
        )
        other_org = check.scalar(
            select(func.count())
            .select_from(TrackEvent)
            .where(TrackEvent.org_id == "org-b", TrackEvent.contact_id == "contact-1")
        )
        links = check.scalar(select(func.count()).select_from(TrackIdentityLink))
        aggregates_a = check.scalars(
            select(TrackDailyAggregate).where(TrackDailyAggregate.org_id == "org-a")
        ).all()
        aggregates_b = check.scalars(
            select(TrackDailyAggregate).where(TrackDailyAggregate.org_id == "org-b")
        ).all()
        audit = check.scalars(
            select(AuditLog).where(AuditLog.action == "member.deletion.completed")
        ).one()

        assert remaining_events == 0
        assert other_org == 4
        assert links == 1  # org-b link survives
        assert all(row.contact_id is None and row.anon_id.startswith("anon_") for row in aggregates_a)
        assert all(row.contact_id == "contact-1" for row in aggregates_b)
        assert "contact-1" not in json.dumps(audit.detail)
        print(f"events nulled: {results[0]['events_anonymised']} (org-a), other org kept: {other_org}")
        print(f"identity links left: {links} (org-b only), aggregates anonymised: {len(aggregates_a)}")
        print(f"audit target: {audit.target_id[:12]}... detail: {json.dumps(audit.detail, ensure_ascii=False)}")

    print("PASS postgres deletion smoke")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
