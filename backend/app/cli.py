"""Línea de comandos.  Ejecutar desde backend/ con el entorno virtual activo:

    python -m app.cli daily-report            # genera data/reports/AAAA-MM-DD.md
    python -m app.cli daily-report --date 2026-12-05
    python -m app.cli google-auth             # autoriza Google (abre el navegador)
    python -m app.cli google-sync             # empuja tareas locales a Google
"""

from __future__ import annotations

import argparse
import sys
from datetime import date

from app.config import get_settings
from app.models import Task
from app.storage import MarkdownStore, Repository


def _repo() -> Repository[Task]:
    return Repository(MarkdownStore(get_settings().data_dir / "tasks"), Task)


def cmd_daily_report(args: argparse.Namespace) -> int:
    from app.services.reports import write_daily_report

    try:
        day = date.fromisoformat(args.date) if args.date else date.today()
    except ValueError:
        print("Fecha no válida: usa AAAA-MM-DD.", file=sys.stderr)
        return 2
    path = write_daily_report(_repo().list(), get_settings().data_dir / "reports", day)
    print(f"Reporte generado: {path}")
    return 0


def cmd_google_auth(_: argparse.Namespace) -> int:
    from app.providers.google_auth import GoogleUnavailableError, run_consent_flow
    from app.services.auth import effective_sync_email

    s = get_settings()
    try:
        # El token queda ligado a la cuenta de sincronización (si está definida; ver CDM_GOOGLE_SYNC_EMAIL).
        run_consent_flow(s.google_client_secret_file, s.google_token_file, effective_sync_email(s))
    except GoogleUnavailableError as exc:
        print(f"{exc} (ruta esperada: {s.google_client_secret_file})", file=sys.stderr)
        return 1
    print(f"Token guardado en {s.google_token_file}")
    return 0


def cmd_google_sync(_: argparse.Namespace) -> int:
    from app.services.sync import build_google_providers, push_all

    s = get_settings()
    if not s.google_enabled:
        print("Activa CDM_GOOGLE_ENABLED=true en .env primero.", file=sys.stderr)
        return 1
    result = push_all(_repo(), *build_google_providers(s))
    print(result)
    return 1 if result.errors else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="centro-de-mando")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("daily-report", help="Genera el reporte diario")
    p.add_argument("--date", help="AAAA-MM-DD (por defecto hoy)")
    p.set_defaults(func=cmd_daily_report)

    sub.add_parser("google-auth", help="Autoriza el acceso a Google").set_defaults(func=cmd_google_auth)
    sub.add_parser("google-sync", help="Sincroniza con Google").set_defaults(func=cmd_google_sync)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
