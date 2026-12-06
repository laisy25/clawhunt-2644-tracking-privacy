from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_node_sdk_suite_passes():
    files = sorted((ROOT / "sdk-mini" / "test").glob("*.test.mjs"))
    assert len(files) >= 4
    result = subprocess.run(
        [NODE, "--test", *[str(path) for path in files]],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=180,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "fail 0" in result.stdout
