# Revisión final — 2026-12-03

- Estado: **oleadas 1 y 2 commiteadas (03416d7, 92073ca) y fusionadas en `main` local (sin push); U2–U4 aprobados; oleada 3 hecha en la rama `oleada-3`, pendiente de verificación y commit** (ver §7–§9)
- Moderador: arquitecto · Participantes: backend, frontend, seguridad, arquitecto
- Base: 4 informes de revisión (fase 1). Verificaciones de partida: pytest 49 ok, ruff ok,
  `npm run build` ok, `npm audit`/`pip-audit` 0, `docker compose config -q` ok.

Responsables: **BE** backend · **FE** frontend · **SEG** seguridad · **ARQ** arquitecto.
Gravedad: A Alta · M Media · B Baja. Esfuerzo: S pequeño · M medio · L grande.

## 1. Arreglos acordados

| Id | Grav. | Resp. | Qué | Archivos | Depende de |
|---|---|---|---|---|---|
| B1 | A | BE | Leer `.md` con BOM (`utf-8-sig`) sin perder el frontmatter | `backend/app/storage/markdown_store.py`, `tests/test_store.py` | — |
| B4 | A | BE | Separar modelos de lectura y de entrada: los límites no deben ocultar tareas existentes. Los modelos de entrada conservan todos los `max_length` y `extra="ignore"`; incluye S7 (longitud máx. de tags) | `backend/app/models.py`, `routes.py`, tests | B1 |
| B2 | A | BE | PATCH con `title/status/priority: null` → 422, no 500 (incluye S8). Sin cambiar el esquema | `models.py`, `routes.py`, `tests/test_api.py` | B4 (mismo `models.py`) |
| B3 | A | BE | YAML roto en GET/PATCH/DELETE → 4xx controlado; **el error no incluye contenido YAML ni rutas absolutas** | `markdown_store.py`, `routes.py`, tests | B2 |
| S9 | M | BE | Lectura ≤ 1 MB; loader **sin alias** derivado de `SafeLoader` (nunca `Loader`/`FullLoader`); test *billion laughs*. Las claves desconocidas del frontmatter **no se filtran** (se mantiene el comportamiento actual; conflicto 1 resuelto) | `markdown_store.py`, tests | B3 (SEG revisa) |
| B10/B11 | M | BE | `allocate_id` con `O_EXCL` + reintento corto (Windows/OneDrive); limpiar `.tmp`; reporte atómico | `markdown_store.py`, `services/reports.py` | S9 |
| A5 | A | BE | Tests herméticos: `Settings(_env_file=None)`, limpiar `CDM_*`; factoría `uvicorn --factory app.main:create_app`. Se mantiene `session_key()` al arrancar (una clave corta falla al inicio) y `--host 127.0.0.1` en dev. Suite completa, incluido `test_security_auth.py` | `tests/conftest.py`, `backend/app/main.py`, `scripts/dev.ps1`, `backend/Dockerfile` (CMD); `scripts/registrar-reporte-diario.ps1` **solo se revisa** (conflicto 4) | B10/B11; ARQ ya documentó el comando en `arquitectura.md` |
| A2 | M | BE | `setup.ps1` detecta un venv copiado (`pyvenv.cfg` → `command`) y avisa | `scripts/setup.ps1` | — |
| A6 | A | BE | `ARG INSTALL_GOOGLE=false` + `build.args`. **La red `private` sigue con `internal: true`**; ninguna red de salida hasta aprobar ADR 0003 y U2 | `backend/Dockerfile`, `docker-compose.yml` | A5 |
| PY | B | BE | Python 3.12 en `backend/Dockerfile` (alineado con `requires-python` y ruff) | `backend/Dockerfile` | A6 |
| B5 | M | BE | Zona horaria IANA (`CDM_TIMEZONE` + `zoneinfo`) | `backend/app/providers/google.py`, `config.py` | — |
| B6/B7 | M | BE | Sync idempotente (404/410, duplicados, huérfanos, lock, **ids de evento deterministas**); errores de credenciales capturados en `routes.py`/`sync.py` **sin editar `google_auth.py`** → 502 controlado; el 409 no revela rutas. Decidir en O2 si se conectan `delete_task/delete_event` (no se borran aún) | `services/sync.py`, `routes.py`, `providers/google.py`, tests con fakes | B5 |
| B8/B9 | M | BE | SSE: `subscribe()` dentro del `try` y corte al apagar; vigilante con backoff y `watcher_alive` en `/api/health`; se quita `listeners` (antes, comprobar que nada lo usa) | `routes.py`, `services/watcher.py`, `main.py` | A5 |
| F1/S2 | M | FE | **Lo esencial:** DOMPurify estricto (FORBID style/form/input/button; hook que fuerza `rel` en enlaces y elimina `<img>` con `src` http(s)); test e2e **sin dependencias nuevas** (Chrome headless + script Node, U8) que demuestre que se eliminan `<form>`, `<style>` e `<img>` externas. **Opcional:** CSP de dev en `server.headers` sin restringir `script-src` (HMR), con `connect-src` + `ws:` y restringiendo `img-src`, `form-action` y `object-src`; si rompe HMR, se aplaza. La CSP de producción no cambia | `frontend/src/lib/markdown.ts`, `frontend/vite.config.ts`, script de test e2e | SEG revisa |
| F2/F3 | M | FE | SSE con reconexión tras 401/502; limpiar timers; una sola carga inicial | `frontend/src/hooks/useWorkspace.ts`, `frontend/src/AuthGate.tsx` | — |
| F4–F6 | M | FE | Errores sin `try/catch` (NotesPanel, TaskModal); el borrador de la nota vuelve atrás tras guardar (hallazgo FE 4); **mostrar los 422/409/400 de B2–B4** | `NotesPanel.tsx`, `TaskModal.tsx`, `api.ts` | Contrato de errores (§6) |
| F10 | M | FE | `guard` devuelve un booleano: el quick-add no pierde el texto si falla | `App.tsx`, `TaskList.tsx` | — |
| F12 | M | FE | ReportModal: sin doble POST en StrictMode; `try` en `saveImage` | `ReportModal.tsx` | — |
| Login | M | FE | `auth_error`: solo códigos conocidos; si no se reconoce, mensaje genérico sin mostrar el código | `frontend/src/components/Login.tsx` | SEG revisa |
| F7–F9/F11 | M | FE | Accesibilidad: foco en Modal, teclado en lista y calendario, `.cal-add` táctil, contraste `--faint`, aria en notas (hallazgo FE 15) | `Modal.tsx`, `TaskList.tsx`, `Calendar.tsx`, `NotesPanel.tsx`, `styles.css` | O1 |
| nginx | M | FE | `index.html` con `expires -1`; `/assets/` con `expires 1y;` **sin `immutable`** (hallazgo FE 17, conflicto 2 resuelto). **Nada de `add_header` dentro de `location`** | `frontend/nginx.conf` | SEG revisa |
| S10 | M | SEG | Escritura atómica 0600 de token y `session_secret` (`O_EXCL` + `os.replace`) | `backend/app/auth.py`, `backend/app/providers/google_auth.py`, `tests/test_security_auth.py` | — |
| S5 | M | SEG | Ignorar `*token*.json`, `*client_secret*.json` y `session_secret` en todo el árbol; `secrets` en los `.dockerignore` | `.gitignore`, `backend/.dockerignore`, `frontend/.dockerignore` | — |
| S4+A15 | M | SEG | `claude -p --allowedTools "Read,Glob,Grep,Edit(data/reports/**),Write(data/reports/**)" --disallowedTools "Bash"`; comprobar `$LASTEXITCODE` | `scripts/ejecutar-reporte-diario.ps1` | — |
| Docs | M | ARQ | `python -m pip` siempre; quitar la nota de OneDrive; `.env` no llega a Docker; registrar también `127.0.0.1:8080`; cliente web vs escritorio; fila Autenticación; comando `--factory` (A5) | `docs/integracion-google.md`, `docs/arquitectura.md`, `README.md` | A5 (texto del comando) |
| DocSeg | M | SEG | Corregir lo de `.dockerignore`/secrets, gitleaks no instalado, cookies no aisladas por puerto | `docs/seguridad.md` | S5 |
| ADR3 | M | ARQ | ADR 0003 «Login con Google en Docker y capas»: salida a Internet solo del backend, volumen `/state`, Compose secrets, `CDM_GOOGLE_SYNC_EMAIL`, `services/auth.py` | `docs/adr/0003-*.md` | U2–U4 |
| A7 | M | SEG | Token y `session_secret` en volumen con escritura `/state` (`mkdir /state` + `chown 10001` en la imagen) y Compose secrets (sin `env_file` general) | `docker-compose.yml`, `backend/Dockerfile` | ADR3 aprobado, PY |
| S11 | M | SEG | Imágenes base con digest; nginx 1.28. Avisa a FE para verificar el build | `backend/Dockerfile`, `frontend/Dockerfile` | PY |
| A12+SYNC | M | BE | Orquestación del login en `services/auth.py`. Token solo para `CDM_GOOGLE_SYNC_EMAIL`; si hay varios correos y no está definido → **no se guarda + aviso**. El correo dueño se guarda en el JSON del token y se verifica en `load_credentials`; test con un segundo correo | `api/auth_routes.py`, `providers/google_auth.py`, `services/auth.py`, `config.py`, tests de auth | ADR3 aprobado, S10 |
| Bajas BE | B | BE | Nombres reservados de Windows, sello de papelera, orden de prioridad (`reports.py:422`), `_norm_tags` en TaskUpdate, frontmatter vacío, quitar `backend` de `allowed_hosts` por defecto, tests ausentes (filtros, notas 400/404, reports, cli) | `markdown_store.py`, `reports.py`, `models.py`, `config.py`, `tests/*` | O1 |
| Bajas varias | B | BE | ruff de pre-commit fijado a la misma versión que en `requirements-dev.txt`; pins exactos en `requirements-google.txt`; `pids_limit` en frontend | `.pre-commit-config.yaml`, `backend/requirements-dev.txt`, `backend/requirements-google.txt`, `docker-compose.yml` | A6 |
| Bajas FE | B | FE | Nota fuera del filtro (hallazgo FE 13), aria-labels, tablist, `role=status`, topbar móvil, `todayISO` a medianoche, fecha UTC en notas, `JSON.parse` con try, payload sin `id/created`, `fonts.ready` antes de exportar, Escape, estado de carga, chips táctiles | `frontend/src/**` | F7–F9/F11 |

## 2. Oleadas (un único dueño por archivo en cada oleada)

| Oleada | BE (dueño) — orden | FE (dueño) | SEG (dueño) | ARQ (dueño) |
|---|---|---|---|---|
| **1** | B1 → B4 → B2 → B3 → S9 → B10/B11 → A5 → A2. Archivos: `markdown_store.py`, `models.py`, `routes.py`, `reports.py`, `main.py`, `conftest.py`, `test_api.py`, `test_store.py`, `dev.ps1`, `setup.ps1`, `backend/Dockerfile` (CMD); revisa sin editar `registrar-reporte-diario.ps1` | F1/S2, F2/F3, F4–F6, F10, F12, Login → `markdown.ts`, `vite.config.ts`, `useWorkspace.ts`, `AuthGate.tsx`, `api.ts`, `NotesPanel.tsx`, `TaskModal.tsx`, `TaskList.tsx`, `ReportModal.tsx`, `App.tsx`, `Login.tsx`, script e2e | S10, S5, S4+A15 → `auth.py`, `google_auth.py`, `test_security_auth.py`, `.gitignore`, ambos `.dockerignore`, `ejecutar-reporte-diario.ps1` | **Hecho:** `integracion-google.md`, `arquitectura.md`, `README.md`, borrador `docs/adr/0003-login-con-google-en-docker.md`, este acta |
| **2** | A6, PY, B5, B6/B7, B8/B9, bajas BE y bajas varias → `backend/Dockerfile`, `docker-compose.yml`, `google.py`, `sync.py`, `watcher.py`, `routes.py`, `main.py`, `config.py`, `models.py`, `markdown_store.py`, `reports.py`, `.pre-commit-config.yaml`, `requirements-dev.txt`, `requirements-google.txt` | Tanda 1: F7–F9/F11, nginx → `Modal.tsx`, `TaskList.tsx`, `Calendar.tsx`, `NotesPanel.tsx`, `styles.css`, `nginx.conf`. Tanda 2: bajas FE → `frontend/src/**` | Revisa compose, nginx, `markdown.ts` y `Login.tsx`; DocSeg → `docs/seguridad.md` | Revisa capas; cierra el ADR 0003 con las decisiones del usuario |
| **3** (tras aprobar el ADR 0003) | A12+SYNC → `auth_routes.py`, `google_auth.py`, `services/auth.py`, `config.py`, tests de auth | Verifica el build tras S11 | A7, S11 → `docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile` | Actualiza `arquitectura.md` e `integracion-google.md` |

Esfuerzo estimado: BE O1 L · O2 L · O3 M — FE O1 M · O2 M · bajas S–M — SEG O1 M · O2 S–M · O3 M.

Zonas compartidas: dueño y revisor.

| Archivo | O1 | O2 | O3 | Revisor |
|---|---|---|---|---|
| `docker-compose.yml` | — | BE | SEG | el otro |
| `backend/Dockerfile` | BE (CMD) | BE (A6, PY) | SEG (A7, S11) | el otro |
| `frontend/Dockerfile` | — | — | SEG | FE (build) |
| `backend/app/main.py` | BE | BE | — | SEG |
| `backend/app/models.py` | BE | BE | — | SEG (S7, B4) |
| `auth_routes.py` / `google_auth.py` | SEG (S10) | — (B6/B7 no lo tocan) | BE | SEG |
| `frontend/nginx.conf` | — | FE | — | SEG |
| `frontend/src/lib/markdown.ts` | FE | — | — | SEG |

## 3. Decisiones del usuario (no se ejecutan sin su OK)

| # | Decisión | Propuesta |
|---|---|---|
| U1 | Recrear `backend/.venv` y decidir qué hacer con la copia `C:\Users\krobl\OneDrive\Desktop\centro-de-mando` | Recrear el venv (`setup.ps1` + `requirements-google.txt`). La copia puede tener `.env`/`secrets/` sincronizados en la nube: si hay tokens o client secret, **revocar/rotar** (Google Cloud + `session_secret`) y después borrar la copia |
| U2 | Abrir la salida a Internet del backend en Docker para Google | Red de salida aparte solo para el backend; `private` sigue `internal` |
| U3 | `CDM_GOOGLE_SYNC_EMAIL` | El token solo se guarda para ese correo (por defecto, el único de la allowlist; con varios y sin definir, no se guarda) |
| U4 | Volumen `/state` y Compose secrets | Volumen con nombre para el token; client secret y `session_secret` como Compose secrets |
| U5 | **Cualquier** cambio en `.claude/settings.json` (S3 sandbox `denyRead`, S13 acotar `npm audit*`/`git diff*`/`git log*`, regla `pip-audit` → `python -m pip_audit`) | Los agentes no modifican permisos ni sandbox sin aprobación explícita del usuario |
| U6 | Cambios en `CLAUDE.md` (`ejecutar-reporte-diario.ps1`, `logs/`, login, comando `--factory`) | El ARQ propone el texto; lo aplica el usuario o lo autoriza expresamente |
| U7 | Instalar pre-commit + gitleaks | `pip install pre-commit` y `pre-commit install` |
| U8 | Dependencia de test en el frontend para F1/S2 (vitest + jsdom) | **Resuelto:** e2e sin dependencias nuevas (Chrome headless + script Node) |

Estado (2026-12-03): **U1 hecho**, **U2–U4 aprobados**, **U8 resuelto**; **U5–U7 pendientes**.

## 4. Aplazado / descartado

| Tema | Decisión | Motivo |
|---|---|---|
| Sincronización bidireccional con Google | Aplazado | Necesita un ADR propio (conflictos por `updated`, borrados remotos) |
| Control de conflictos de edición (`updated`/ETag) | Aplazado | Cambia el contrato de la API; va al mismo ADR |
| GET idempotente para reportes | Aplazado | Basta con evitar el doble POST en el frontend (F12) |
| CSP de dev si rompe HMR | Aplazado si falla | Lo esencial es DOMPurify estricto |
| Borrar `delete_task/delete_event` | Aplazado | En O2 solo se usan para borrar el remoto anterior al pasar de evento a tarea o al revés. Los borrados locales **no** se propagan a Google: va al ADR de sincronización bidireccional |
| Memoización / rendimiento React | Aplazado | Sin problema medido |
| `pip-compile` con hashes | Aplazado | Coste alto en Windows; se fijan versiones exactas mientras tanto |
| `env_file: .env` general en compose | Descartado | Pasaría secretos de más al contenedor; usar variables explícitas y secrets |
| Desbloquear `.env.example` a Claude | Descartado | Mejor mantener la denegación |

## 5. Criterio de cierre (después de cada oleada)

1. `cd backend && .venv/Scripts/python -m pytest -p no:warnings && .venv/Scripts/ruff check app tests`, todo en verde (incluido `test_security_auth.py`) y con tests nuevos para cada id A/M de BE y SEG.
2. `cd frontend && npm run build` sin errores (y el test de F1/S2).
3. `docker compose config -q` válido.
4. Cada revisor confirma los archivos compartidos de la oleada; `git diff --stat` solo muestra archivos del dueño asignado.

## 6. Acuerdos de la reunión

- **Aceptación:** backend, frontend y seguridad aceptan el plan con los matices ya incorporados en §1–§2.
- **Backend:**
  - Orden interno de O1: B1, B4, B2, B3, S9, B10/B11, A5, A2.
  - A5 toca el CMD del Dockerfile en O1 y avisa a ARQ.
  - B2–B4 solo cambian códigos (500 → 4xx), no el esquema.
  - B6/B7 no editan `google_auth.py`.
  - Python 3.12 en O2; SEG parte de ahí en O3.
- **Frontend:**
  - DOMPurify estricto es lo esencial; la CSP de dev es opcional.
  - Login con mensaje genérico, adelantado a O1.
  - `guard` booleano en O1.
  - Hallazgos FE 4, 13, 15 y 17 integrados.
  - Las bajas FE se adelantan a una segunda tanda de O2.
- **Seguridad (condiciones de revisión):**
  - A5: se mantienen `session_key()` al arrancar y `127.0.0.1`.
  - A6: sin red de salida.
  - B3: el error no revela YAML ni rutas.
  - B4: se conservan `max_length` y `extra="ignore"`.
  - nginx: nada de `add_header` en `location`.
  - A7 incluye `backend/Dockerfile`.
  - U3: sin `CDM_GOOGLE_SYNC_EMAIL` y con varios correos, no se guarda el token.
  - S9 con loader sin alias.
  - S4 con herramientas acotadas.
- **Contrato de errores para trabajar en paralelo (BE ↔ FE, O1):** 400 (id/consulta inválidos), 404, 409 (conflicto/archivo dañado), 422 (validación), 502 (Google). Cuerpo: `{"detail": "<mensaje en español>"}`, sin rutas ni contenido de archivos. El FE muestra `detail`.
- **Conflictos residuales** (todos resueltos por el usuario; ver §7):
  1. **S9 «conservar solo claves conocidas al reescribir»** choca con «`data/` es la fuente de verdad» (Claude o el usuario pueden añadir claves propias al frontmatter). Propuesta: mantener el comportamiento actual para claves desconocidas (no ampliar la pérdida de datos); si se quiere filtrar, se hace en un ADR con migración.
  2. **`immutable` en `/assets/` (FE 17)** exige `add_header Cache-Control` dentro de `location`, lo que prohíbe SEG. Propuesta: solo `expires 1y;` (sin `immutable`), o un `include` con todas las cabeceras de seguridad repetidas; ARQ recomienda lo primero.
  3. **Test de F1/S2 con vitest + jsdom** es una dependencia nueva de desarrollo que hay que justificar (U8). Alternativa sin dependencias: test e2e con la skill `webapp-testing` (Playwright fuera de `package.json`).
  4. **`registrar-reporte-diario.ps1`** no usa `app.main:app` (llama a `ejecutar-reporte-diario.ps1` → `app.cli`). BE solo lo revisa; si no hace falta cambiarlo, no se toca y no hay solapamiento con S4 (otro archivo).

## 7. Decisiones del usuario registradas (2026-12-03)

| Tema | Decisión |
|---|---|
| Plan | Aprobado. Oleada 1 en curso |
| U1 | Aprobado y **hecho**: `backend/.venv` recreado en su ruta con `python -m venv --clear`. Según el usuario, OneDrive ya no almacena nada del proyecto. **Pendiente (usuario, opcional):** borrar la carpeta que aún existe en disco, `C:\Users\krobl\OneDrive\Desktop\centro-de-mando` |
| U8 | Test e2e de F1/S2 sin dependencias nuevas: Chrome headless + script Node |
| Conflicto 1 | Aprobado: no se filtran claves desconocidas del frontmatter (sin pérdida de datos en `data/`) |
| Conflicto 2 | Aprobado: `/assets/` con `expires 1y;`, sin `immutable` ni `add_header` en `location` |
| Conflicto 3 | Cerrado por U8 |
| Conflicto 4 | Backend solo revisa `registrar-reporte-diario.ps1` |
| U2–U4 | **Aprobados** (ADR 0003 aceptado). U5–U7 pendientes |

### Texto propuesto para `CLAUDE.md` (U6: **aplicado** con autorización del usuario, 2026-12-03)
- En «Estructura», línea `scripts/`:
  `scripts/    setup.ps1 · dev.ps1 · registrar-reporte-diario.ps1 · ejecutar-reporte-diario.ps1`
  y añadir `logs/       registro de la tarea de las 7:00 (ignorado por git)`.
- En «Comandos», nueva fila: `| Backend solo | cd backend && .venv/Scripts/python -m uvicorn --factory app.main:create_app --reload --host 127.0.0.1 |`
- En «Reglas», añadir: «Instalar paquetes siempre con `.venv/Scripts/python -m pip`; si se copia
  el proyecto, recrear el venv (`python -m venv --clear backend/.venv` + `setup.ps1`).»
- En «Reglas», añadir: «Login con Google opcional (`CDM_AUTH_ENABLED`); ver ADR 0002 y 0003.»

## 8. Oleada 2 — hecho (commit 92073ca)

| Agente | Resumen |
|---|---|
| BE | **A6:** `ARG INSTALL_GOOGLE=false` + `build.args`; `private` sigue `internal: true`. **PY:** imagen `python:3.12-slim`; arranque `uvicorn app.main:create_app --factory --timeout-graceful-shutdown 5` (3 en `dev.ps1`). **B5:** `CDM_TIMEZONE` (valor configurado → `TZ` → desfase local explícito; mal escrito → UTC con aviso). **B6/B7:** sync con lock (409 si está en curso), ids de evento deterministas, al pasar de evento a tarea (o al revés) se borra el remoto anterior; respuesta `{ok, tasks_pushed, events_pushed, removed, errors}` (`ok:false` = parcial, 200; 502 si todo falla; 409 sin autorizar), sin rutas en los errores; los borrados locales **no** se propagan (aplazado). **B8/B9:** SSE con corte al apagar; vigilante con backoff; `/api/health` → `{status, watcher_alive}` (sin `listeners`). **Bajas:** `allowed_hosts` por defecto sin `backend` (compose lo añade), ruff 0.17.6 en pre-commit y `requirements-dev.txt`, pins exactos de Google, `pids_limit` en frontend. Tests nuevos: `test_sync.py`, `test_watcher.py`, `test_cli.py` |
| FE | **F7–F9/F11:** Modal accesible, lista y calendario con teclado, `.cal-add` táctil, contraste. **nginx:** `/assets/` con `expires 1y`, `location = /index.html` con `expires -1`, sin `add_header` en `location`. **Bajas FE:** hook `useToday` (cambio de día a medianoche), fechas, exportación de imagen (`ShareCard`, `exportImage`), `TopBar`, tipos |
| SEG | Revisión de compose, nginx, `markdown.ts` y `Login.tsx`; `docs/seguridad.md` (en curso) |
| ARQ | Documentado en `integracion-google.md` (`CDM_TIMEZONE`, contrato del sync, `INSTALL_GOOGLE`, borrados no propagados), `arquitectura.md` (arranque, `/api/health`, `allowed_hosts`, API), `README.md` (Docker); ADR 0003 actualizado con la Decisión 1 implementada (al cierre de O2 seguía «propuesto»; aceptado al aprobarse U2–U4, ver §9) |

Cerrada: commit 92073ca, fusionada en `main` local.
Texto propuesto para `CLAUDE.md` (U6): la fila «Backend solo» de §7 pasa a
`uvicorn app.main:create_app --factory --reload --host 127.0.0.1`.

## 9. Oleada 3 — hecho, pendiente de verificación y commit (rama `oleada-3`)

Decisiones del usuario: **U2, U3 y U4 aprobados** → ADR 0003 «aceptado».

| Agente | Tarea | Archivos |
|---|---|---|
| BE | `services/auth.py` (orquestación del login); `CDM_GOOGLE_SYNC_EMAIL` (dueño del token, comprobado al cargarlo); validar el formato de los ids de Google antes de `patch`/`delete`; excepciones sin rutas del servidor | `api/auth_routes.py`, `providers/google_auth.py`, `providers/google.py`, `services/auth.py`, `config.py`, tests |
| SEG | Red de salida solo para el backend; volumen `/state`; Compose secrets; imágenes base por digest; nginx 1.28 | `docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile`, `docs/seguridad.md` |
| FE | Verificar el build tras los cambios de `frontend/Dockerfile` | — |
| ARQ | ADR 0003 aceptado; esqueletos «Login con Google en Docker» y capas de `services/auth.py` con marcadores pendientes (ya completados) | `docs/adr/0003-*.md`, `docs/integracion-google.md`, `docs/arquitectura.md`, este acta |

### Resultado por agente

| Agente | Hecho |
|---|---|
| BE | `services/auth.py`: `google_problem`, `effective_sync_email`, `sync_owner_policy`, `begin_login`, `complete_login`, `LoginError(reason)`. `auth_routes.py` queda como capa HTTP. `CDM_GOOGLE_SYNC_EMAIL`: con un solo correo autorizado se usa ese; con varios y sin definir no se guarda el token y se avisa en el log; otro correo autorizado entra pero no cambia el token. El token guarda `cdm_owner` y `load_credentials` aplica `OwnerPolicy` (dueño distinto o sin dueño → 409 genérico). `store_token` ya no hereda el refresh token de otra cuenta. Propiedad de los elementos remotos: id determinista o `cdm_id` en eventos, marca `[cdm:<id>]` en Google Tasks; si no cuadra → `ForeignRemoteError` en `errors`. Excepciones sin rutas. `delete_task/delete_event(remote_id, task_id)` |
| SEG | `docker-compose.google.yml` opcional: red `egress` solo para el backend, Compose secrets `google_client_secret` y `session_secret` (`/run/secrets`), volumen `cdm-state:/state` (0700, uid 10001), variables explícitas sin `env_file`. Imágenes por digest: `python:3.12-slim` 3.12.16, `node:22-alpine` 22.23.5, `nginx-unprivileged:1.28-alpine` 1.28.2 |
| FE | Pendiente: verificar el build con la nueva `frontend/Dockerfile` |
| ARQ | Marcadores completados. `integracion-google.md`: sección «Login con Google en Docker» (tabla, pasos, Linux, copia de seguridad del volumen real `centro-de-mando_cdm-state`, aviso de refresh token), dueño del token, migración (reautorizar una vez; Google Tasks sin marca). `arquitectura.md`: capas y funciones de `services/auth.py`. `README.md`: Docker opcional con el override. ADR 0003: notas de implementación (opt-in por override; `session_secret` por secret y no en `/state`; aviso solo en el log, no en `/api/auth/me`) |

Sin probar: construcción de imágenes (daemon de Docker parado), nginx 1.28 con `nginx.conf`
y el login con Google de extremo a extremo. Para cerrar O3: criterio §5 + `docker compose
-f docker-compose.yml -f docker-compose.google.yml config -q` + build de imágenes, y commit.

Pendientes del usuario: **U5** (`.claude/settings.json`), **U6** (`CLAUDE.md`, texto en §7–§8),
**U7** (pre-commit + gitleaks) y, si quiere, borrar la carpeta
`C:\Users\krobl\OneDrive\Desktop\centro-de-mando`. Pendiente también: `git push` de `main`.
