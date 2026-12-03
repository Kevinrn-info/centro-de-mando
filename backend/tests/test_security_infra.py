"""Invariantes de seguridad de Docker (ADR 0003): se comprueban leyendo los archivos, sin Docker.

Si alguno falla, alguien ha abierto la red, publicado un puerto o quitado el endurecimiento.
"""

import re

import pytest
import yaml

from app.config import PROJECT_ROOT

BASE = PROJECT_ROOT / "docker-compose.yml"
GOOGLE = PROJECT_ROOT / "docker-compose.google.yml"
DIGEST_RE = re.compile(r"^FROM\s+\S+:\S+@sha256:[0-9a-f]{64}(\s|$)", re.MULTILINE)


def _load(path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _networks(service: dict) -> set[str]:
    nets = service.get("networks") or []
    return set(nets) if isinstance(nets, list) else set(nets)


@pytest.fixture(scope="module")
def base():
    return _load(BASE)


@pytest.fixture(scope="module")
def google():
    return _load(GOOGLE)


def test_private_network_stays_internal(base, google):
    assert base["networks"]["private"]["internal"] is True
    assert "private" not in (google.get("networks") or {})  # el override no la redefine


def test_only_frontend_publishes_and_only_on_loopback(base, google):
    assert "ports" not in base["services"]["backend"]
    assert all(p.startswith("127.0.0.1:") for p in base["services"]["frontend"]["ports"])
    for svc in google["services"].values():
        assert "ports" not in svc


def test_egress_only_for_backend_and_only_with_google(base, google):
    assert "egress" not in (base.get("networks") or {})
    assert all("egress" not in _networks(s) for s in base["services"].values())
    assert google["networks"]["egress"].get("internal") is not True
    assert _networks(google["services"]["backend"]) == {"private", "egress"}
    assert "frontend" not in google["services"]


def test_hardening_kept(base):
    for name in ("backend", "frontend"):
        svc = base["services"][name]
        assert svc["read_only"] is True
        assert svc["cap_drop"] == ["ALL"]
        assert "no-new-privileges:true" in svc["security_opt"]
        assert svc["pids_limit"] and svc["mem_limit"]


def test_secrets_are_compose_secrets_not_writable_mounts(base, google):
    backend = google["services"]["backend"]
    volumes = (backend.get("volumes") or []) + (base["services"]["backend"].get("volumes") or [])
    mounts = [str(v) for v in volumes]
    assert not any("secrets" in m for m in mounts), "no montar ./secrets: usar Compose secrets"
    assert set(backend["secrets"]) == {"google_client_secret", "session_secret"}
    env = backend["environment"]
    assert env["CDM_GOOGLE_CLIENT_SECRET_FILE"] == "/run/secrets/google_client_secret"
    assert env["CDM_SESSION_SECRET_FILE"] == "/run/secrets/session_secret"
    assert env["CDM_GOOGLE_TOKEN_FILE"].startswith("/state/")
    assert "CDM_SESSION_SECRET" not in env  # la clave nunca en variables de entorno
    assert "env_file" not in backend and "env_file" not in base["services"]["backend"]


def test_allowed_emails_default_is_nobody(google):
    assert google["services"]["backend"]["environment"]["CDM_AUTH_ALLOWED_EMAILS"].endswith(":-[]}")


@pytest.mark.parametrize("dockerfile", ["backend/Dockerfile", "frontend/Dockerfile"])
def test_base_images_pinned_by_digest(dockerfile):
    text = (PROJECT_ROOT / dockerfile).read_text(encoding="utf-8")
    froms = re.findall(r"^FROM\s.+$", text, re.MULTILINE)
    assert froms and len(DIGEST_RE.findall(text)) == len(froms)


def test_backend_image_non_root_with_state_dir():
    text = (PROJECT_ROOT / "backend/Dockerfile").read_text(encoding="utf-8")
    assert "USER 10001:10001" in text
    assert text.index("chown 10001:10001 /state") < text.index("USER 10001:10001")
