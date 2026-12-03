# ◆ Centro de Mando

Tu panel local para administrar proyectos y tareas: **calendario**, **lista de tareas** y
**notas** en una sola pantalla, conectados a una carpeta de archivos Markdown que puedes editar
desde la web, desde tu editor o pidiéndoselo a Claude.

- Cada tarea del calendario se puede **guardar como imagen** o **compartir** (hoja nativa de
  Windows, portapapeles o descarga).
- **Reporte diario** automático a las 7:00 en `data/reports/`.
- Preparado para sincronizar con **Google Tasks** y **Google Calendar**.
- Agentes de Claude Code (Arquitecto, Frontend, Backend) y skills de gestión incluidas.

## Inicio rápido (sin Docker)

Requisitos: Python ≥ 3.12, Node ≥ 20, Git.

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1   # venv + npm + .env
powershell -ExecutionPolicy Bypass -File scripts\dev.ps1     # abre http://127.0.0.1:5173
```

## Con Docker

```powershell
copy .env.example .env
docker compose up --build -d      # http://localhost:8080
```

## Reporte diario a las 7:00

```powershell
powershell -ExecutionPolicy Bypass -File scripts\registrar-reporte-diario.ps1            # solo datos
powershell -ExecutionPolicy Bypass -File scripts\registrar-reporte-diario.ps1 -ConClaude # + análisis de Claude
```

## Uso con Claude Code

Abre Claude Code en esta carpeta y prueba:

- `/gerente-proyectos` — "¿qué hago ahora?"
- `/administrador-tareas` — "crea tareas a partir de estas notas de reunión: …"
- `/reporte-diario`
- "Usa el agente arquitecto para diseñar la sincronización bidireccional con Google"

## Documentación

- [Arquitectura](docs/arquitectura.md)
- [Seguridad](docs/seguridad.md)
- [Integración con Google](docs/integracion-google.md)
- [Decisiones (ADR)](docs/adr/)
