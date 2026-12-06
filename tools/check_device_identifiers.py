#!/usr/bin/env python
"""Static check: the tracking SDK must not call device-unique-identifier APIs.

Usage:
    python tools/check_device_identifiers.py [--root DIR ...] [--json]
Exit code 0 = clean, 1 = forbidden API usage found.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

DEFAULT_ROOTS = ("sdk-mini/src", "sdk-mini/dist", "sdk-mini/build")

DENY_PATTERNS = (
    r"\bgetDeviceId\b",
    r"\bdeviceId\b",
    r"\bdevice_id\b",
    r"\bdevice_uuid\b",
    r"\bidfa\b",
    r"\bidfv\b",
    r"\boaoid\b",
    r"\bimei\b",
    r"\bmeid\b",
    r"\bandroidId\b",
    r"\bandroid_id\b",
    r"\bmacAddress\b",
    r"\bgetMacAddress\b",
    r"\bgetSerialNumber\b",
    r"\bopenudid\b",
    r"\budid\b",
    r"\bwx\.reportAnalytics\b",
    r"\bwx\.reportMonitor\b",
    r"\breportAnalytics\b",
    r"\breportMonitor\b",
    r"\bgetSystemInfoSync\b",
)

SCAN_SUFFIXES = (".mjs", ".js", ".ts", ".tsx", ".jsx")


def scan_file(path: Path) -> list[dict]:
    findings = []
    text = path.read_text(encoding="utf-8", errors="replace")
    for line_no, line in enumerate(text.splitlines(), start=1):
        for pattern in DENY_PATTERNS:
            match = re.search(pattern, line)
            if match:
                findings.append(
                    {
                        "file": str(path),
                        "line": line_no,
                        "token": match.group(0),
                        "pattern": pattern,
                    }
                )
    return findings


def iter_files(root: Path):
    if root.is_file():
        yield root
        return
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.suffix in SCAN_SUFFIXES:
            yield path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", action="append", default=None)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--cwd", default=".")
    args = parser.parse_args(argv)

    cwd = Path(args.cwd)
    roots = [cwd / item for item in (args.root or DEFAULT_ROOTS)]
    findings: list[dict] = []
    scanned = 0
    for root in roots:
        if not root.exists():
            if args.root:
                print(f"FAIL missing scan root: {root}", file=sys.stderr)
                return 1
            print(f"skip absent build directory: {root}")
            continue
        for file in iter_files(root):
            scanned += 1
            findings.extend(scan_file(file))

    report = {"scanned_files": scanned, "findings": findings}
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"scanned {scanned} SDK source file(s)")
        if findings:
            print("FAIL forbidden device-identifier / built-in analytics usage:")
            for item in findings:
                print(f"  - {item['file']}:{item['line']}: {item['token']}")
        else:
            print(
                "PASS no device-unique-identifier API and no built-in analytics call in "
                "SDK source or build output"
            )
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
