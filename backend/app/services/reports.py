"""Reporte diario en Markdown (lo usa la API, la CLI y la tarea programada de las 7:00)."""

from __future__ import annotations

from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

from app.models import Task
from app.storage import atomic_write_text

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]
PRIORIDAD = {"high": "alta", "medium": "media", "low": "baja"}
_PRIO_SCORE = {"high": 0, "medium": 1, "low": 2}


def fecha_larga(d: date) -> str:
    return f"{DIAS[d.weekday()]} {d.day} de {MESES[d.month - 1]} de {d.year}"


def _line(t: Task, today: date) -> str:
    parts = [f"**{t.title}**"]
    if t.project:
        parts.append(t.project)
    parts.append(f"prioridad {PRIORIDAD[t.priority]}")
    if t.due:
        delta = (t.due - today).days
        if delta < 0:
            parts.append(f"venció hace {-delta} d")
        elif delta == 0:
            parts.append(f"hoy{' ' + t.time if t.time else ''}")
        else:
            parts.append(f"vence {t.due:%d/%m}")
    box = "x" if t.status == "done" else " "
    return f"- [{box}] " + " · ".join(parts) + f"  `{t.id}`"


def _focus_key(t: Task, today: date) -> tuple:
    overdue = t.due is not None and t.due < today
    due_days = (t.due - today).days if t.due else 999
    return (not overdue, t.status != "doing", _PRIO_SCORE[t.priority], due_days)


def build_daily_report(tasks: list[Task], today: date, now: datetime | None = None) -> str:
    now = now or datetime.now()
    open_tasks = [t for t in tasks if t.status != "done"]
    overdue = sorted((t for t in open_tasks if t.due and t.due < today), key=lambda t: t.due)
    due_today = sorted(
        (t for t in open_tasks if t.due == today), key=lambda t: (t.time or "99", _PRIO_SCORE[t.priority])
    )
    doing = [t for t in open_tasks if t.status == "doing"]
    week_end = today + timedelta(days=7)
    upcoming = sorted(
        (t for t in open_tasks if t.due and today < t.due <= week_end), key=lambda t: t.due
    )
    since = datetime.combine(today - timedelta(days=1), datetime.min.time())
    recently_done = [
        t for t in tasks
        if t.status == "done" and t.updated and t.updated.replace(tzinfo=None) >= since
    ]
    focus = sorted(open_tasks, key=lambda t: _focus_key(t, today))[:3]

    out: list[str] = [
        f"# Reporte diario · {fecha_larga(today)}",
        "",
        f"> Generado automáticamente el {now:%d/%m/%Y a las %H:%M}.",
        "",
        "## Resumen",
        "",
        "| Abiertas | Vencidas | Para hoy | En curso | Próx. 7 días | Completadas (24 h) |",
        "|---:|---:|---:|---:|---:|---:|",
        f"| {len(open_tasks)} | {len(overdue)} | {len(due_today)} | {len(doing)} "
        f"| {len(upcoming)} | {len(recently_done)} |",
        "",
    ]

    def section(title: str, items: list[Task], empty: str) -> None:
        out.extend([f"## {title}", ""])
        if items:
            out.extend(_line(t, today) for t in items)
        else:
            out.append(f"_{empty}_")
        out.append("")

    section("🎯 Foco sugerido", focus, "No hay tareas abiertas.")
    section("🔴 Vencidas", overdue, "Nada vencido. Bien.")
    section("📅 Para hoy", due_today, "Sin tareas con fecha de hoy.")
    section("⏳ En curso", doing, "Nada en curso.")
    section("🔜 Próximos 7 días", upcoming, "Semana despejada.")
    section("✅ Completadas desde ayer", recently_done, "Sin tareas completadas desde ayer.")

    by_project = Counter(t.project or "Sin proyecto" for t in open_tasks)
    if by_project:
        out.extend(["## Abiertas por proyecto", ""])
        out.extend(f"- {name}: {n}" for name, n in by_project.most_common())
        out.append("")

    return "\n".join(out).rstrip() + "\n"


def report_path(reports_dir: Path, day: date) -> Path:
    return reports_dir / f"{day.isoformat()}.md"


def write_daily_report(tasks: list[Task], reports_dir: Path, day: date) -> Path:
    reports_dir.mkdir(parents=True, exist_ok=True)
    path = report_path(reports_dir, day)
    atomic_write_text(path, build_daily_report(tasks, day))
    return path
