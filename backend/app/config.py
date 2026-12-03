"""Configuración central. Todo se lee de variables de entorno con prefijo CDM_ (o del archivo .env)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/config.py -> raíz del proyecto (centro-de-mando/)
PROJECT_ROOT = Path(__file__).resolve().parents[2]
MIN_SESSION_SECRET_LEN = 32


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
    allowed_hosts: list[str] = ["localhost", "127.0.0.1"]  # en Docker, compose añade "backend"

    # En Docker sobre Windows los eventos de archivos no cruzan el bind-mount: usar polling.
    watch_force_polling: bool = False

    # Integración con Google (desactivada por defecto; ver docs/integracion-google.md).
    google_enabled: bool = False
    google_client_secret_file: Path = PROJECT_ROOT / "secrets" / "google_client_secret.json"
    google_token_file: Path = PROJECT_ROOT / "secrets" / "google_token.json"
    google_tasklist_id: str = "@default"
    google_calendar_id: str = "primary"
    # Zona horaria IANA (p. ej. Europe/Madrid) para los eventos de Calendar. Vacío = la del sistema
    # (variable TZ) o, si no se conoce el nombre, el desfase horario local de cada evento.
    timezone: str | None = None

    # Login con Google (desactivado por defecto; ver docs/integracion-google.md).
    # Con auth_enabled=true toda la API (salvo /api/health y /api/auth/*) exige sesión.
    auth_enabled: bool = False
    # Correos autorizados a entrar. Vacío = nadie puede entrar (seguro por defecto).
    auth_allowed_emails: list[str] = []
    # Cuenta cuyo token de Google se guarda y se usa para sincronizar Tasks/Calendar. Solo el login de
    # ese correo guarda el token. Vacío = el único correo de auth_allowed_emails; con varios correos y
    # sin definirlo, no se guarda ningún token (la sincronización queda desactivada).
    google_sync_email: str | None = None
    # Clave para firmar la cookie de sesión. Si no se define, se genera y guarda en session_secret_file.
    session_secret: SecretStr | None = None
    session_secret_file: Path = PROJECT_ROOT / "secrets" / "session_secret"
    session_max_age_days: int = 7
    # URL pública de la web (p. ej. http://127.0.0.1:5173). Si no se define, se deduce de la petición.
    public_url: str | None = None

    @field_validator("auth_allowed_emails", mode="after")
    @classmethod
    def _lower_emails(cls, value: list[str]) -> list[str]:
        return [e.strip().lower() for e in value if e.strip()]

    @field_validator("google_sync_email", mode="after")
    @classmethod
    def _lower_sync_email(cls, value: str | None) -> str | None:
        return value.strip().lower() or None if value else None

    @field_validator("session_secret", mode="after")
    @classmethod
    def _strong_secret(cls, value: SecretStr | None) -> SecretStr | None:
        # Una clave HMAC vacía o corta permite falsificar sesiones: vacío = usar session_secret_file.
        if value is None or not value.get_secret_value().strip():
            return None
        if len(value.get_secret_value().strip()) < MIN_SESSION_SECRET_LEN:
            raise ValueError(f"CDM_SESSION_SECRET debe tener al menos {MIN_SESSION_SECRET_LEN} caracteres")
        return value

    @field_validator(
        "data_dir", "google_client_secret_file", "google_token_file", "session_secret_file", mode="after"
    )
    @classmethod
    def _resolve_relative(cls, value: Path) -> Path:
        return value if value.is_absolute() else (PROJECT_ROOT / value).resolve()


@lru_cache
def get_settings() -> Settings:
    return Settings()
