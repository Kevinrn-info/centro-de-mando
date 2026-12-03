import os

import pytest
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import create_app


@pytest.fixture(autouse=True)
def _hermetic_env(monkeypatch):
    """Las pruebas no leen el .env real ni variables CDM_* del entorno."""
    for name in [k for k in os.environ if k.startswith("CDM_")]:
        monkeypatch.delenv(name)
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def settings(tmp_path):
    # "testserver" es el Host por defecto de TestClient; en producción no se confía en él.
    return Settings(data_dir=tmp_path / "data", allowed_hosts=["localhost", "127.0.0.1", "testserver"])


@pytest.fixture
def client(settings):
    # Sin `with`: no arranca el vigilante de archivos (lifespan) en las pruebas.
    return TestClient(create_app(settings), headers={"Origin": "http://localhost:5173"})
