from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "check_device_identifiers.py"


def run_tool(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(TOOL), "--cwd", str(ROOT), *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
    )


def test_sdk_source_is_clean():
    result = run_tool()
    assert result.returncode == 0, result.stdout + result.stderr
    assert "PASS" in result.stdout


def test_scanner_flags_device_identifier_fixture():
    result = run_tool("--root", "tests/fixtures/bad_device_id")
    assert result.returncode == 1
    assert "FAIL" in result.stdout
    assert "deviceId" in result.stdout
    assert "legacy-tracker.mjs" in result.stdout
