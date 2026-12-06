"""Sensitive-value scrubbing applied in the SDK and again on the server.

Four formats are replaced with fixed placeholders: mobile number, ID card,
e-mail address and bank card number. The same patterns are implemented in
sdk-mini/src/patterns.mjs and both implementations are pinned by the shared
vector file tests/fixtures/scrub_vectors.json.
"""
from __future__ import annotations

import re
from typing import Any

PLACEHOLDERS: dict[str, str] = {
    "phone": "[PHONE]",
    "id_card": "[ID_CARD]",
    "email": "[EMAIL]",
    "bank_card": "[BANK_CARD]",
}

EMAIL = r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}"
# 18 characters: 6-digit region + YYYYMMDD + 3-digit sequence + check digit.
ID_CARD = (
    r"(?<!\d)\d{6}(?:18|19|20)\d{2}(?:0[1-9]|1[0-2])"
    r"(?:0[1-9]|[12]\d|3[01])\d{3}[\dXx](?!\d)"
)
# 16-19 digits, contiguous or grouped by single spaces/hyphens.
BANK_CARD = (
    r"(?<!\d)(?:\d{4}[ \-]){3}\d{4}(?:[ \-]?\d{1,3})?(?!\d)"
    r"|(?<!\d)\d{16,19}(?!\d)"
)
# Mainland mobile numbers, optionally prefixed with +86.
PHONE = r"(?<!\d)(?:\+?86[\- ]?)?1[3-9]\d{9}(?!\d)"

COMBINED = re.compile(
    f"(?P<email>{EMAIL})|(?P<id_card>{ID_CARD})"
    f"|(?P<bank_card>{BANK_CARD})|(?P<phone>{PHONE})",
    re.ASCII,
)

MAX_DEPTH = 6
DEPTH_MARKER = "[DEPTH_LIMIT]"


def scrub_text(text: str) -> tuple[str, int]:
    """Replace every sensitive match; returns the scrubbed text and hit count."""
    hits = 0

    def _replace(match: re.Match[str]) -> str:
        nonlocal hits
        hits += 1
        return PLACEHOLDERS[match.lastgroup or "phone"]

    return COMBINED.sub(_replace, text), hits


def scrub_value(value: Any, depth: int = 0) -> tuple[Any, int]:
    """Recursively scrub a JSON-compatible value.

    Numbers are stringified only for pattern matching; when a number matches a
    sensitive format it is replaced by the placeholder string, which is the
    documented type change (privacy wins over type fidelity).
    """
    if depth > MAX_DEPTH:
        return DEPTH_MARKER, 0
    if value is None or isinstance(value, bool):
        return value, 0
    if isinstance(value, str):
        return scrub_text(value)
    if isinstance(value, (int, float)):
        text, hits = scrub_text(str(value))
        return (text, hits) if hits else (value, 0)
    if isinstance(value, dict):
        out: dict[Any, Any] = {}
        total = 0
        for key, item in value.items():
            scrubbed, hits = scrub_value(item, depth + 1)
            out[key] = scrubbed
            total += hits
        return out, total
    if isinstance(value, (list, tuple, set)):
        items = []
        total = 0
        for item in value:
            scrubbed, hits = scrub_value(item, depth + 1)
            items.append(scrubbed)
            total += hits
        return items, total
    # Unknown object (e.g. datetime): stringify then scrub.
    text, hits = scrub_text(str(value))
    return text, hits


def scrub_props(props: dict[str, Any] | None) -> tuple[dict[str, Any], int]:
    """Scrub a props mapping; keys stay untouched, values are filtered."""
    if not props:
        return {}, 0
    scrubbed, hits = scrub_value(dict(props))
    assert isinstance(scrubbed, dict)
    return scrubbed, hits
