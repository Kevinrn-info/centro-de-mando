# Arquitectura

## Vista general

```
                    ┌──────────────────────────── tu PC (127.0.0.1) ────────────────────────────┐
                    │                                                                            │
 Navegador ──HTTP──▶│  Frontend (React)        ──/api──▶  Backend (FastAPI)                       │
   ▲                │  Vite :5173 (dev)                     :8000                                │
   │   SSE /api/events  nginx :8080 (Docker)                 │                                   │
   └────────────────│◀──────────── cambios ───────────── watcher ◀── data/ (Markdown) ◀── Claude │
                    │                                        │                       ◀── editor │
                    │                                        └── providers/ ──▶ Google Tasks    │
                    │                                                        ──▶ Google Calendar │
                    │  Programador de tareas de Windows 07:00 ──▶ app.cli daily-report           │
                    └────────────────────────────────────────────────────────────────────────────┘
```

## Componentes

| Capa | Ruta | Responsabilidad |
|---|---|---|
| UI | `frontend/src/components` | Ventanas de calendario, tareas, notas; modal de tarea con tarjeta exportable |
| Estado en vivo | `frontend/src/hooks/useWorkspace.ts` | Carga inicial + `EventSource('/api/events')` |
| API | `backend/app/api/routes.py` | REST `/api/tasks`, `/api/notes`, `/api/projects`, `/api/reports`, `/api/integrations`, SSE `/api/events` |
| Dominio | `backend/app/models.py` | Validación Pydantic (alias en español) |
| Almacenamiento | `backend/app/storage/markdown_store.py` | Archivos `.md` + YAML, escritura atómica, papelera |
| Servicios | `backend/app/services/` | Reporte diario, vigilante de archivos, sincronización |
| Proveedores | `backend/app/providers/` | Protocolos + adaptadores de Google |
| Seguridad | `backend/app/security.py` | Guardia de Origin + cabeceras |
| Autenticación | `backend/app/auth.py` · `backend/app/api/auth_routes.py` | Sesión en cookie firmada (HMAC) y dependencia `require_user` · rutas `/api/auth/*` del login con Google (opcional, ADR 0002) |
| Arranque | `backend/app/main.py` | Factoría `create_app()`; se arranca con `uvicorn --factory app.main:create_app` (no se crea la app al importar el módulo) |
| CLI | `backend/app/cli.py` | `daily-report`, `google-auth`, `google-sync` |

## Arranque del backend
```powershell
cd backend
.venv\Scripts\python -m uvicorn --factory app.main:create_app --reload --host 127.0.0.1 --port 8000
```
`scripts/dev.ps1` y la imagen Docker usan este mismo comando (en Docker con `--host 0.0.0.0`
dentro de la red interna). Con el login activado, `create_app()` carga la clave de sesión al
arrancar: si es corta o está vacía, el arranque falla a propósito.

## Flujo de un cambio
1. Alguien (web, Claude, editor) escribe `data/tasks/x.md`.
2. `watchfiles` detecta el cambio → `ChangeBroadcaster.publish({"kinds": ["tasks"]})`.
3. Cada navegador conectado recibe `event: change` y vuelve a pedir `/api/tasks`.

## API (resumen)

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/api/tasks?project=&status=&from=&to=` | Listar tareas |
| POST | `/api/tasks` | Crear |
| GET/PATCH/DELETE | `/api/tasks/{id}` | Leer / actualizar parcial / mover a papelera |
| GET/POST | `/api/notes` · `/api/notes/{id}` | Igual para notas |
| GET | `/api/projects` | Proyectos derivados con conteos |
| POST | `/api/reports/daily?day=` | Generar y guardar reporte |
| GET | `/api/reports` · `/api/reports/{AAAA-MM-DD}` | Listar / leer reportes |
| GET | `/api/integrations` | Estado de Google |
| POST | `/api/integrations/google/sync` | Empujar tareas a Google |
| GET | `/api/auth/me` | Estado del login (público) |
| GET | `/api/auth/google/login` · `/callback` | Login con Google (OAuth web + PKCE, público) |
| POST | `/api/auth/logout` | Cerrar sesión |
| GET | `/api/events` | Stream SSE de cambios |
| GET | `/api/docs` | Documentación interactiva (OpenAPI) |

## Extender
- **Nuevo servicio externo** (Notion, Todoist…): implementar `TaskSyncProvider` /
  `CalendarSyncProvider` en `providers/`, registrarlo en `services/sync.py`. Escribir un ADR.
- **Nuevo tipo de elemento** (p. ej. `events/`): modelo en `models.py`, `Repository` en
  `main.py`, rutas en `routes.py`, añadir la carpeta a `WATCHED_KINDS`.
