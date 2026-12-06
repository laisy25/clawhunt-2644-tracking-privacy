#!/usr/bin/env python
"""Check dependency manifests for third-party analytics SDKs.

Usage:
    python tools/check_dependencies.py [--manifests FILE ...] [--json]
Exit code 0 = clean, 1 = analytics SDK found or manifest unreadable.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

# Dual gate: known third-party analytics SDKs (denylist) AND any dependency
# outside the reviewed allowlist (so a brand-new analytics SDK cannot slip in
# just because its name is not on the denylist yet).
APPROVED_DEPENDENCIES = frozenset(
    {
        "fastapi",
        "uvicorn",
        "sqlalchemy",
        "pydantic",
        "pytest",
        "httpx",
    }
)

ANALYTICS_TOKENS = (
    "umeng",
    "sensorsdata",
    "sensors-analytics",
    "sensors_analytics",
    "growingio",
    "mixpanel",
    "amplitude",
    "segmentio",
    "segment-analytics",
    "firebase",
    "appsflyer",
    "adjust",
    "talkingdata",
    "hotjar",
    "fullstory",
    "matomo",
    "piwik",
    "posthog",
    "countly",
    "smartlook",
    "webtrends",
    "statcounter",
    "cnzz",
    "51.la",
    "hm.baidu",
    "rangersapplog",
    "bytedance-applog",
    "openpanel",
    "waggle",
    "analytics",
    "tracking-sdk",
)

DEFAULT_MANIFESTS = (
    "requirements.txt",
    "requirements-test.txt",
    "sdk-mini/package.json",
)
OPTIONAL_MANIFESTS = (
    "sdk-mini/package-lock.json",
    "package-lock.json",
)


def normalize(name: str) -> str:
    return name.strip().lower().replace("_", "-")


def parse_requirements(path: Path) -> list[str]:
    names: list[str] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or line.startswith("-"):
            continue
        match = re.match(r"([A-Za-z0-9_.\-\[\]]+)", line)
        if match:
            name = match.group(1).split("[", 1)[0]
            names.append(name)
    return names


def parse_package_json(path: Path) -> list[str]:
    data = json.loads(path.read_text(encoding="utf-8"))
    names: list[str] = []
    for section in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
        names.extend(data.get(section, {}).keys())
    return names



def parse_lockfile(path: Path) -> list[str]:
    """Return every package name from an npm package-lock.json (v1/v2/v3)."""
    data = json.loads(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    packages = data.get("packages")
    if isinstance(packages, dict):
        for key in packages:
            if key.startswith("node_modules/"):
                names.add(key.rsplit("node_modules/", 1)[-1])
    dependencies = data.get("dependencies")
    if isinstance(dependencies, dict):
        for key, value in dependencies.items():
            names.add(key)
            if isinstance(value, dict) and isinstance(value.get("dependencies"), dict):
                names.update(value["dependencies"].keys())
    return sorted(names)


def parse_manifest(path: Path) -> list[str]:
    if path.name == "package.json":
        return parse_package_json(path)
    if path.name.endswith("package-lock.json"):
        return parse_lockfile(path)
    if path.suffix == ".txt":
        return parse_requirements(path)
    if path.name == "pyproject.toml":
        names = []
        for line in path.read_text(encoding="utf-8").splitlines():
            match = re.match(r'\s*"([A-Za-z0-9_.\-]+)', line)
            if match:
                names.append(match.group(1))
        return names
    return []


def find_analytics(names: list[str]) -> list[str]:
    hits = []
    for name in names:
        normalized = normalize(name)
        if any(token in normalized for token in ANALYTICS_TOKENS):
            hits.append(name)
    return hits


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifests", nargs="*", default=None)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--cwd", default=".")
    args = parser.parse_args(argv)

    root = Path(args.cwd)
    explicit = args.manifests is not None
    requested = list(args.manifests) if explicit else list(DEFAULT_MANIFESTS)
    manifests = [root / item for item in requested]
    if not explicit:
        manifests.extend(root / item for item in OPTIONAL_MANIFESTS if (root / item).exists())
    report: dict = {"manifests": [], "violations": [], "unapproved": []}

    for path in manifests:
        if not path.exists():
            if explicit:
                print(f"FAIL missing manifest: {path}", file=sys.stderr)
                return 1
            continue
        try:
            names = parse_manifest(path)
        except (json.JSONDecodeError, OSError) as exc:
            print(f"FAIL unreadable manifest {path}: {exc}", file=sys.stderr)
            return 1
        hits = find_analytics(names)
        unapproved = [
            name for name in names if normalize(name) not in APPROVED_DEPENDENCIES
        ]
        report["manifests"].append(
            {
                "path": str(path),
                "packages": names,
                "violations": hits,
                "unapproved": unapproved,
            }
        )
        report["violations"].extend(f"{path}: {hit}" for hit in hits)
        report["unapproved"].extend(f"{path}: {name}" for name in unapproved)

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        for item in report["manifests"]:
            listed = ", ".join(item["packages"]) if item["packages"] else "(none)"
            print(f"manifest: {item['path']} -> {listed}")
        if report["violations"]:
            print("FAIL third-party analytics SDK detected:")
            for violation in report["violations"]:
                print(f"  - {violation}")
        if report["unapproved"]:
            print("FAIL dependency outside the reviewed allowlist (compliance review required):")
            for item in report["unapproved"]:
                print(f"  - {item}")
        if not report["violations"] and not report["unapproved"]:
            print("PASS no third-party analytics SDK and every dependency is allowlisted")

    return 1 if (report["violations"] or report["unapproved"]) else 0


if __name__ == "__main__":
    raise SystemExit(main())
