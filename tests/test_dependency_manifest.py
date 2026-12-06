from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "check_dependencies.py"


def run_tool(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(TOOL), "--cwd", str(ROOT), *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
    )


def test_unmodified_manifests_have_no_analytics_sdk():
    result = run_tool()
    assert result.returncode == 0, result.stdout + result.stderr
    assert "PASS" in result.stdout
    assert "umeng" not in result.stdout.lower()


def test_scanner_rejects_analytics_sdk_fixture():
    result = run_tool("--manifests", "tests/fixtures/bad-requirements.txt")
    assert result.returncode == 1
    assert "FAIL" in result.stdout
    assert "umeng-analytics" in result.stdout
    assert "sensorsdata-track" in result.stdout


def test_allowlist_catches_an_unknown_analytics_sdk():
    result = run_tool("--manifests", "tests/fixtures/unknown-requirements.txt")
    assert result.returncode == 1
    assert "novel-insight-sdk" in result.stdout
    assert "allowlist" in result.stdout


def test_lockfile_is_scanned_too():
    result = run_tool("--manifests", "tests/fixtures/bad-package-lock.json")
    assert result.returncode == 1
    assert "mixpanel" in result.stdout


def test_sdk_package_declares_no_runtime_dependencies():
    manifest = json.loads((ROOT / "sdk-mini" / "package.json").read_text(encoding="utf-8"))
    assert manifest["dependencies"] == {}
    assert manifest["devDependencies"] == {}
