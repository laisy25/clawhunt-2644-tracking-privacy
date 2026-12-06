"""CLI worker: python -m app.deletion.worker --once --limit 20."""
from __future__ import annotations

import argparse
import time

from app.core import db
from app.deletion.service import reclaim_stale, requeue_failed, run_pending


def main() -> int:
    parser = argparse.ArgumentParser(description="Process pending account-deletion requests")
    parser.add_argument("--once", action="store_true", help="drain the queue and exit")
    parser.add_argument("--limit", type=int, default=20, help="max requests per round")
    parser.add_argument("--interval", type=float, default=5.0, help="idle sleep seconds")
    args = parser.parse_args()

    db.configure()
    db.create_all()
    factory = db.get_session_factory()
    with factory() as session:
        reclaimed = reclaim_stale(session)
    if reclaimed:
        print(f"reclaimed {reclaimed} stale request(s)")
    retried = requeue_failed(session)
    if retried:
        print(f"requeued {retried} failed request(s)")

    while True:
        processed = run_pending(factory, limit=args.limit)
        for item in processed:
            print(item)
        if args.once:
            return 0
        if not processed:
            time.sleep(args.interval)


if __name__ == "__main__":
    raise SystemExit(main())
