# Centro de Mando — guía para Claude

Espacio personal para administrar proyectos y tareas. Web local con **calendario**, **tareas**
y **notas** conectada a la carpeta `data/`. Idioma: español (código en inglés).

## Regla de oro
**`data/` es la fuente de verdad.** Cada tarea/nota es un archivo Markdown con frontmatter
YAML. La web, la API, la tarea de las 7:00 y tú leéis y escribís los mismos archivos; la web
se actualiza sola (SSE). Formato: `.claude/skills/administrador-tareas/reference/formato.md`.

## Estructura
```
backend/    FastAPI (Python, venv en backend/.venv) — API, almacenamiento, reportes, Google
frontend/   React + TS + Vite — UI azul oscuro "tecnológica"
data/       tasks/ · notes/ · reports/  (versionado en git; .trash/ no)
docs/       arquitectura.md · seguridad.md · integracion-google.md · adr/
scripts/    setup.ps1 · dev.ps1 · registrar-reporte-diario.ps1 · ejecutar-reporte-diario.ps1
logs/       registro de la tarea de las 7:00 (ignorado por git)
secrets/    credenciales (ignorado por git; lectura denegada a Claude)
```

## Comandos
| Qué | Cómo |
|---|---|
| Instalar todo | `powershell -ExecutionPolicy Bypass -File scripts\setup.ps1` |
| Arrancar (dev) | `powershell -ExecutionPolicy Bypass -File scripts\dev.ps1` → http://127.0.0.1:5173 |
| Backend solo | `cd backend && .venv/Scripts/python -m uvicorn --factory app.main:create_app --reload --host 127.0.0.1` |
| Docker | `docker compose up --build -d` → http://localhost:8080 |
| Tests backend | `cd backend && .venv/Scripts/python -m pytest && .venv/Scripts/ruff check app tests` |
| Build frontend | `cd frontend && npm run build` |
| Reporte diario | `cd backend && .venv/Scripts/python -m app.cli daily-report` |

## Agentes (`.claude/agents/`)
- `arquitecto` — diseña, escribe ADRs, reparte trabajo. Úsalo antes de cambios grandes.
- `backend` — Python/FastAPI, almacenamiento, integraciones, Docker backend.
- `frontend` — React/TS, UI, exportación de imágenes, tema visual.
- `seguridad` — audita (código, login/OAuth, Docker, nginx, dependencias) y repara fallos con tests.
  Úsalo tras cambios de auth/sesiones/CORS/rutas de archivos y antes de exponer la app.

## Skills (`.claude/skills/`)
Propias: `administrador-tareas`, `gerente-proyectos`, `reporte-diario`.
De anthropics/skills (Apache-2.0): `frontend-design`, `webapp-testing`, `internal-comms`, `mcp-builder`.

## Reglas
- Nunca leer/escribir `.env` ni `secrets/`. Nunca commitear credenciales.
- Servicios solo en `127.0.0.1`. Contenedores sin root.
- Validar todo con Pydantic; ids de archivo con `ID_RE`; YAML con `safe_load`.
- Borrar = mover a `data/.trash/`.
- Antes de dar por terminado un cambio: tests + ruff (backend) y `npm run build` (frontend).
- Cambios de arquitectura → ADR en `docs/adr/`.
- Instalar paquetes siempre con `.venv/Scripts/python -m pip`; si se copia el proyecto, recrear el
  venv (`python -m venv --clear backend/.venv` + `setup.ps1`).
- Login con Google opcional (`CDM_AUTH_ENABLED`); ver ADR 0002 y 0003.
