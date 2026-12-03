import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


@pytest.fixture
def settings(tmp_path):
    return Settings(data_dir=tmp_path / "data")


@pytest.fixture
def client(settings):
    # Sin `with`: no arranca el vigilante de archivos (lifespan) en las pruebas.
    return TestClient(create_app(settings), headers={"Origin": "http://localhost:5173"})
