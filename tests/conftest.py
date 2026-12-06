from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("TRACK_ANON_SALT", "unit-test-salt-not-a-real-secret")

from sqlalchemy.orm import Session  # noqa: E402

from app.core import db  # noqa: E402


@pytest.fixture()
def engine(tmp_path):
    engine = db.configure(f"sqlite+pysqlite:///{tmp_path / 'track.db'}")
    db.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture()
def session(engine):
    with Session(engine, expire_on_commit=False) as current:
        yield current


@pytest.fixture()
def client(engine):
    from fastapi.testclient import TestClient

    from app.main import create_app

    return TestClient(create_app())
