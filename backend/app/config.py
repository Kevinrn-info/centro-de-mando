"""Configuración central. Todo se lee de variables de entorno con prefijo CDM_ (o del archivo .env)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/config.py -> raíz del proyecto (centro-de-mando/)
PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="CDM_",
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Carpeta de trabajo: aquí viven tasks/, notes/ y reports/ como archivos Markdown.
    data_dir: Path = PROJECT_ROOT / "data"

    # Seguridad: orígenes y hosts permitidos (protección CSRF / DNS-rebinding en localhost).
    allowed_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8080",
        "http://127.0.0.1:8080",
    ]
    allowed_hosts: list[str] = ["localhost", "127.0.0.1", "backend"]

    # En Docker sobre Windows los eventos de archivos no cruzan el bind-mount: usar polling.
    watch_force_polling: bool = False

    # Integración con Google (desactivada por defecto; ver docs/integracion-google.md).
    google_enabled: bool = False
    google_client_secret_file: Path = PROJECT_ROOT / "secrets" / "google_client_secret.json"
    google_token_file: Path = PROJECT_ROOT / "secrets" / "google_token.json"
    google_tasklist_id: str = "@default"
    google_calendar_id: str = "primary"

    @field_validator("data_dir", "google_client_secret_file", "google_token_file", mode="after")
    @classmethod
    def _resolve_relative(cls, value: Path) -> Path:
        return value if value.is_absolute() else (PROJECT_ROOT / value).resolve()


@lru_cache
def get_settings() -> Settings:
    return Settings()
