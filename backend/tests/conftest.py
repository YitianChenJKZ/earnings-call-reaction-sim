from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import config


@pytest.fixture(autouse=True)
def _isolate_db(tmp_path, monkeypatch):
    db_path = tmp_path / "test.db"
    monkeypatch.setattr(config, "FIXTURE_MODE", True)
    monkeypatch.setattr(config, "DB_PATH", db_path)
    monkeypatch.setattr(config, "VECTOR_DB_PATH", tmp_path / "emb.sqlite")
    monkeypatch.setattr(config, "CACHE_DB_PATH", tmp_path / "cache.sqlite")
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "TRANSCRIPTS_DIR", tmp_path / "transcripts")
    monkeypatch.setattr(config, "HOLDOUT_DIR", tmp_path / "holdout")
    monkeypatch.setattr(config, "PERSONAS_DIR", tmp_path / "personas")
    monkeypatch.setattr(config, "QUESTIONS_DIR", tmp_path / "questions")
    monkeypatch.setattr(config, "SAMPLES_DIR", tmp_path / "samples")
    monkeypatch.setattr(config, "SHARE_CARDS_DIR", tmp_path / "share_cards")

    import db as dbmod

    dbmod.engine.dispose()
    engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    dbmod.engine = engine
    dbmod.SessionLocal = Session
    dbmod.Base.metadata.create_all(engine)

    import api.routes as routes

    monkeypatch.setattr(routes, "SessionLocal", Session)
    dbmod.init_db()
    yield
    engine.dispose()


@pytest.fixture
def fixture_llm():
    from core.llm import FixtureLLM

    return FixtureLLM()


@pytest.fixture
def client(_isolate_db):
    from main import app

    with TestClient(app) as c:
        yield c
