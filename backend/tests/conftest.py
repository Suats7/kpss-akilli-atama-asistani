from __future__ import annotations

import os
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

os.environ["APP_ENV"] = "test"
os.environ["ENABLE_SCHEDULER"] = "false"
os.environ["COOKIE_SECURE"] = "false"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-with-at-least-32-characters-12345"

from app.config import get_settings
from app.db.base import Base
from app.db.seed import seed_demo_announcements
from app.db.session import create_app_engine, get_db
from app.main import create_app
from app.security.rate_limit import rate_limiter


@pytest.fixture
def db_session(tmp_path: Path) -> Generator[Session, None, None]:
    db_file = tmp_path / "test_kpss.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    os.environ["DATABASE_URL"] = db_url
    get_settings.cache_clear()

    engine = create_app_engine(db_url)
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(
        bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
    )
    session = TestingSessionLocal()
    seed_demo_announcements(session)
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture
def client(db_session: Session) -> Generator[TestClient, None, None]:
    rate_limiter.reset()
    app = create_app()

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    rate_limiter.reset()
