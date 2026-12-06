"""FastAPI application factory for the tracking privacy unit."""
from __future__ import annotations

from fastapi import FastAPI

from app.api.routes import router
from app.core import db


def create_app() -> FastAPI:
    application = FastAPI(
        title="Member-space tracking privacy",
        version="1.0.0",
        description="PII-filtered tracking ingest, 13-event inventory, account deletion.",
    )
    application.include_router(router, prefix="/api/v1")

    @application.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    return application


app = create_app()


def bootstrap() -> None:
    """Create tables for the local demo database (Alembic owns production)."""
    db.configure()
    db.create_all()

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="127.0.0.1", port=8099)
