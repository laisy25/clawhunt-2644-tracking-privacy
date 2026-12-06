from __future__ import annotations

import re
from pathlib import Path

from app.tracking.registry import EVENTS, EVENT_KEYS, identity_linked_keys

ROOT = Path(__file__).resolve().parents[1]


def test_thirteen_unique_events():
    assert len(EVENTS) == 13
    assert len(set(EVENT_KEYS)) == 13


def test_every_event_declares_purpose_and_retention():
    for spec in EVENTS.values():
        assert spec.purpose.strip()
        assert "天" in spec.retention
        assert spec.trigger.strip()
        assert spec.props


def test_identity_linkage_is_declared():
    assert len(identity_linked_keys()) == 11
    assert "app_launch" not in identity_linked_keys()
    assert "page_view" not in identity_linked_keys()


def test_sdk_event_list_matches_backend_registry():
    source = (ROOT / "sdk-mini" / "src" / "events.mjs").read_text(encoding="utf-8")
    sdk_keys = re.findall(r'key:\s*"([a-z0-9_]+)"', source)
    assert tuple(sdk_keys) == EVENT_KEYS
