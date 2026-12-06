from __future__ import annotations

import re
from pathlib import Path

from app.tracking.registry import EVENTS, EVENT_KEYS

DOC = Path(__file__).resolve().parents[1] / "docs" / "tracking-data-inventory.md"
ROW = re.compile(r"^\|\s*\d+\s*\|\s*`([a-z0-9_]+)`\s*\|")


def _rows() -> dict[str, list[str]]:
    rows: dict[str, list[str]] = {}
    for line in DOC.read_text(encoding="utf-8").splitlines():
        match = ROW.match(line)
        if not match:
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        rows[match.group(1)] = cells
    return rows


def test_inventory_exists_and_lists_all_thirteen_events():
    assert DOC.exists()
    rows = _rows()
    assert set(rows) == set(EVENT_KEYS)
    assert len(rows) == 13


def test_every_row_has_purpose_retention_and_identity_flag():
    rows = _rows()
    for key, cells in rows.items():
        assert len(cells) == 7, key
        purpose, retention, linked = cells[4], cells[5], cells[6]
        assert purpose, key
        assert "天" in retention, key
        expected = "是" if EVENTS[key].identity_linked else "否"
        assert linked == expected, key


def test_inventory_documents_columns_and_minimisation():
    text = DOC.read_text(encoding="utf-8")
    for column in ("事件", "触发时机", "收集项", "用途", "保留期限", "是否关联身份"):
        assert column in text
    assert "设备唯一标识" in text
    assert "不上报" in text or "不收集" in text
    assert "注销" in text
    assert "登记流程" in text
    assert "数据主体" in text
    assert "共享方" in text
