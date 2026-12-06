"""Server-side ingest: re-scrub, reject device identifiers, persist events."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.core.models import TrackEvent, utcnow
from app.tracking.registry import get_event
from app.tracking.scrub import scrub_props

# Device-level unique identifiers are never collected, neither from the SDK nor
# from a misbehaving client that replays an old payload.
FORBIDDEN_IDENTIFIER_KEYS = frozenset(
    {
        "device_id",
        "deviceid",
        "device_uuid",
        "idfa",
        "idfv",
        "oaid",
        "imei",
        "meid",
        "android_id",
        "mac_address",
        "macaddress",
        "serial_number",
        "wx_device_id",
    }
)


def _find_forbidden_key(value: Any, depth: int = 0) -> str | None:
    if depth > 6:
        return None
    if isinstance(value, dict):
        for key, item in value.items():
            if isinstance(key, str) and key.strip().lower() in FORBIDDEN_IDENTIFIER_KEYS:
                return key
            found = _find_forbidden_key(item, depth + 1)
            if found:
                return found
    elif isinstance(value, (list, tuple)):
        for item in value:
            found = _find_forbidden_key(item, depth + 1)
            if found:
                return found
    return None


def ingest_events(
    session: Session,
    *,
    org_id: str,
    site_id: str,
    events: list[dict[str, Any]],
    created_by: str = "sdk",
) -> dict[str, Any]:
    """Persist a batch; returns accepted count, rejections and scrub counters."""
    accepted = 0
    rejected: list[dict[str, Any]] = []
    scrubbed_values = 0
    identity_links_ignored = 0

    for index, raw in enumerate(events):
        event_key = str(raw.get("event_key", ""))
        spec = get_event(event_key)
        if spec is None:
            rejected.append({"index": index, "reason": "unknown_event_key"})
            continue
        anon_id = str(raw.get("anon_id") or "").strip()
        if not anon_id:
            rejected.append({"index": index, "reason": "missing_anon_id"})
            continue
        props = raw.get("props") or {}
        if not isinstance(props, dict):
            rejected.append({"index": index, "reason": "props_not_object"})
            continue
        forbidden = _find_forbidden_key(props)
        if forbidden:
            rejected.append(
                {"index": index, "reason": "forbidden_device_identifier", "field": forbidden}
            )
            continue

        scrubbed_props, hits = scrub_props(props)
        scrubbed_values += hits
        contact_id = raw.get("contact_id")
        if not spec.identity_linked and contact_id:
            # Minimisation: events declared as not identity-linked never store it.
            contact_id = None
            identity_links_ignored += 1

        occurred_at = raw.get("occurred_at")
        if isinstance(occurred_at, str):
            try:
                occurred_at = datetime.fromisoformat(occurred_at.replace("Z", "+00:00"))
                occurred_at = occurred_at.replace(tzinfo=None)
            except ValueError:
                occurred_at = None
        if not isinstance(occurred_at, datetime):
            occurred_at = utcnow()

        session.add(
            TrackEvent(
                org_id=org_id,
                site_id=site_id,
                event_key=event_key,
                anon_id=anon_id,
                contact_id=str(contact_id) if contact_id else None,
                props=scrubbed_props,
                occurred_at=occurred_at,
                created_by=created_by,
            )
        )
        accepted += 1

    session.flush()
    return {
        "accepted": accepted,
        "rejected": rejected,
        "scrubbed_values": scrubbed_values,
        "identity_links_ignored": identity_links_ignored,
    }
