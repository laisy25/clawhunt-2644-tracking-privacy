from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.tracking.scrub import PLACEHOLDERS, scrub_props, scrub_text, scrub_value

VECTORS = json.loads(
    (Path(__file__).resolve().parent / "fixtures" / "scrub_vectors.json").read_text(
        encoding="utf-8"
    )
)


@pytest.mark.parametrize(
    "case", VECTORS["cases"], ids=[item["name"] for item in VECTORS["cases"]]
)
def test_shared_vector(case):
    assert scrub_text(case["input"])[0] == case["expected"]


def test_all_four_formats_get_distinct_placeholders():
    text = "13800138000 110101199003071234 a@b.co 6222021234567890"
    scrubbed, hits = scrub_text(text)
    assert hits == 4
    assert scrubbed == "[PHONE] [ID_CARD] [EMAIL] [BANK_CARD]"


def test_nested_props_are_scrubbed_recursively():
    value, hits = scrub_props(
        {
            "contact": {"phone": "13800138000", "email": "a@b.co"},
            "ids": ["110101199003071234", {"card": "6222 0212 3456 7890"}],
            "amount_cent": 128800,
            "remark": "call 13800138000",
        }
    )
    assert hits == 5
    assert value["contact"] == {"phone": "[PHONE]", "email": "[EMAIL]"}
    assert value["ids"][0] == "[ID_CARD]"
    assert value["ids"][1]["card"] == "[BANK_CARD]"
    assert value["amount_cent"] == 128800
    assert value["remark"] == "call [PHONE]"


def test_numeric_phone_is_replaced():
    value, hits = scrub_value(13800138000)
    assert (value, hits) == ("[PHONE]", 1)


def test_scrubbing_is_idempotent():
    once, _ = scrub_text("tel 13800138000 / mail a@b.co")
    twice, hits = scrub_text(once)
    assert hits == 0
    assert twice == once


def test_placeholders_are_not_rematched():
    for placeholder in PLACEHOLDERS.values():
        scrubbed, hits = scrub_text(f"x {placeholder} y")
        assert hits == 0
        assert scrubbed == f"x {placeholder} y"


def test_business_numbers_are_not_over_scrubbed():
    for value in ("128800", "202412310001", "2024-12-31", "SKU-889900"):
        scrubbed, hits = scrub_text(value)
        assert hits == 0, value
        assert scrubbed == value


def test_depth_is_bounded():
    payload: dict = {}
    cursor = payload
    for _ in range(9):
        cursor["child"] = {}
        cursor = cursor["child"]
    cursor["phone"] = "13800138000"
    value, hits = scrub_props(payload)
    assert hits == 0
    assert "[DEPTH_LIMIT]" in json.dumps(value)
