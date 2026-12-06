"""Runtime configuration: environment variables only, no secrets in code."""
from __future__ import annotations

import os
from dataclasses import dataclass

DEFAULT_DB_URL = "sqlite+pysqlite:///./var/track.db"
DEFAULT_BATCH_LIMIT = 20


@dataclass(frozen=True)
class Settings:
    db_url: str
    anon_salt: str
    batch_limit: int
    deletion_stale_seconds: int
    deletion_batch_size: int


def load_settings() -> Settings:
    """Read settings from the process environment on every call."""
    return Settings(
        db_url=os.environ.get("TRACK_DB_URL", DEFAULT_DB_URL),
        anon_salt=os.environ.get("TRACK_ANON_SALT", ""),
        batch_limit=int(os.environ.get("TRACK_BATCH_LIMIT", str(DEFAULT_BATCH_LIMIT))),
        deletion_stale_seconds=int(os.environ.get("TRACK_DELETION_STALE_SECONDS", "300")),
        deletion_batch_size=int(os.environ.get("TRACK_DELETION_BATCH_SIZE", "2000")),
    )


def require_salt(settings: Settings | None = None) -> str:
    """The anonymisation salt must come from the environment; fail fast otherwise."""
    salt = (settings or load_settings()).anon_salt
    if not salt:
        raise RuntimeError(
            "TRACK_ANON_SALT is not set; refusing to hash identifiers without a secret"
        )
    return salt
