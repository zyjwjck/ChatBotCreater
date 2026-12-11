"""Pytest fixtures: isolated DB per session, test client."""
import pytest
from fastapi.testclient import TestClient

import src.storage.models as models
from src.service.app import app


@pytest.fixture(scope="session", autouse=True)
def setup_db(tmp_path_factory):
    """Use a fresh temporary SQLite database for the whole test session."""
    db_path = tmp_path_factory.mktemp("chatbot_test") / "test.db"
    models.DB_PATH = db_path
    models._engine = None
    models._SessionLocal = None
    models.Base.metadata.create_all(models.get_engine())
    yield


@pytest.fixture
def client():
    return TestClient(app)
