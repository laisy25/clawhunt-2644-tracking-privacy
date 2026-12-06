from __future__ import annotations

import pytest
from sqlalchemy import select

from app.core import db
from app.core.models import TrackEvent
from app.deletion.service import run_pending
from app.tracking.registry import EVENT_KEYS

HEADERS = {"X-Org-Id": "org-a", "X-Site-Id": "site-1"}


def batch(event_key: str = "business_card_scan", **props) -> dict:
    return {
        "events": [
            {
                "event_key": event_key,
                "anon_id": "anon-00000001",
                "contact_id": "contact-1",
                "props": props or {"scan_source": "camera"},
            }
        ]
    }


def test_event_catalog_exposes_thirteen_events(client):
    response = client.get("/api/v1/events")
    assert response.status_code == 200
    body = response.json()
    assert body["count"] == 13
    assert [item["event_key"] for item in body["events"]] == list(EVENT_KEYS)


def test_all_thirteen_events_are_accepted(client):
    events = [
        {
            "event_key": key,
            "anon_id": "anon-00000001",
            "contact_id": "contact-1",
            "props": {"route": "pages/home"},
        }
        for key in EVENT_KEYS
    ]
    response = client.post("/api/v1/track/events", json={"events": events}, headers=HEADERS)
    assert response.status_code == 202
    body = response.json()
    assert body["accepted"] == 13
    assert body["rejected"] == []
    # app_launch / page_view are declared as not identity-linked: the server
    # strips the contact_id they were (incorrectly) sent with.
    assert body["identity_links_ignored"] == 2


def test_server_scrubs_props_even_if_client_did_not(client, session):
    response = client.post(
        "/api/v1/track/events",
        json=batch(remark="手机 13800138000，证件 110101199003071234，卡 6222021234567890"),
        headers=HEADERS,
    )
    assert response.status_code == 202
    assert response.json()["scrubbed_values"] == 3
    event = session.scalars(select(TrackEvent)).one()
    assert event.props["remark"] == "手机 [PHONE]，证件 [ID_CARD]，卡 [BANK_CARD]"


def test_unknown_event_is_rejected(client):
    response = client.post(
        "/api/v1/track/events",
        json=batch(event_key="purchase_completed"),
        headers=HEADERS,
    )
    assert response.status_code == 422
    assert response.json()["detail"]["rejected"][0]["reason"] == "unknown_event_key"


def test_device_identifier_payload_is_rejected(client):
    payload = batch(scan_source="camera", device_id="0123456789abcdef")
    response = client.post("/api/v1/track/events", json=payload, headers=HEADERS)
    assert response.status_code == 422
    rejected = response.json()["detail"]["rejected"][0]
    assert rejected["reason"] == "forbidden_device_identifier"
    assert rejected["field"] == "device_id"


def test_batch_limit_and_org_header_are_enforced(client):
    too_many = {
        "events": [
            {"event_key": "page_view", "anon_id": "anon-00000001", "props": {}}
            for _ in range(21)
        ]
    }
    assert client.post("/api/v1/track/events", json=too_many, headers=HEADERS).status_code == 422

    response = client.post(
        "/api/v1/track/events",
        json=batch(),
        headers={"X-Site-Id": "site-1"},
    )
    assert response.status_code == 422


def test_deletion_request_runs_through_worker(client, session):
    response = client.post(
        "/api/v1/members/contact-1/deletion-request", json={"site_id": "site-1"}, headers=HEADERS
    )
    assert response.status_code == 202
    assert response.json()["status"] == "pending"

    results = run_pending(db.get_session_factory())
    assert results[0]["status"] == "completed"

    status = client.get("/api/v1/members/contact-1/deletion-request", headers=HEADERS)
    assert status.status_code == 200
    assert status.json()["status"] == "completed"


def test_stored_event_view_is_scrubbed(client):
    created = client.post("/api/v1/track/events", json=batch(note="call 13800138000"), headers=HEADERS)
    assert created.status_code == 202

    with db.get_session_factory()() as session:
        event_id = session.scalars(select(TrackEvent)).one().id
    response = client.get(f"/api/v1/track/events/{event_id}", headers=HEADERS)
    assert response.status_code == 200
    assert response.json()["props"]["note"] == "call [PHONE]"
