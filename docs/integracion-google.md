# Integración con Google Tasks y Google Calendar

Estado: **arquitectura lista, desactivada por defecto, sin probar contra la API real.**

## Cómo funciona
- Sincronización **unidireccional**: `data/` → Google. Tu carpeta sigue siendo la fuente de verdad.
- Tarea con `due` **y** `time` → evento en Google Calendar (duración `duration`, 60 min por defecto).
- Resto → tarea en Google Tasks (Google Tasks no guarda la hora).
- Los ids remotos se guardan en el frontmatter (`google_task_id`, `google_event_id`) para
  actualizar en lugar de duplicar.

## Activarla
1. En [Google Cloud Console](https://console.cloud.google.com/): crea un proyecto.
2. *APIs y servicios → Biblioteca*: habilita **Google Tasks API** y **Google Calendar API**.
3. *Pantalla de consentimiento OAuth*: tipo **Externo**, modo **Prueba**, añade tu cuenta como
   usuario de prueba.
4. *Credenciales → Crear credenciales → ID de cliente OAuth → Aplicación de escritorio*.
   Descarga el JSON como `secrets/google_client_secret.json`.
5. Instala las librerías y autoriza (abre el navegador):
   ```powershell
   cd backend
   .venv\Scripts\python -m pip install -r requirements-google.txt
   .venv\Scripts\python -m app.cli google-auth
   ```
6. En `.env`: `CDM_GOOGLE_ENABLED=true`.
7. Sincroniza: `.venv\Scripts\python -m app.cli google-sync` (o `POST /api/integrations/google/sync`).

## Login con Google (pantalla de inicio de sesión)
Con el login activado, la web muestra una pantalla de acceso y toda la API (salvo
`/api/health` y `/api/auth/*`) exige sesión. Iniciar sesión **también deja autorizada la
sincronización** (guarda `secrets/google_token.json`), así que no hace falta `google-auth`.

1. En Google Cloud, además de lo anterior, añade los scopes `openid`, `userinfo.email` y
   `userinfo.profile` a la pantalla de consentimiento.
2. *Credenciales → Crear credenciales → ID de cliente OAuth → **Aplicación web***, con estos
   *URI de redirección autorizados*:
   - `http://127.0.0.1:5173/api/auth/google/callback` (y/o `http://localhost:5173/...`, según
     cómo abras la web: debe coincidir exactamente)
   - `http://localhost:8080/api/auth/google/callback` y
     `http://127.0.0.1:8080/api/auth/google/callback` (Docker; registra los dos)

   Descarga el JSON como `secrets/google_client_secret.json`.

   **Cliente web vs. escritorio** (solo cabe uno en ese archivo):

   | Cliente OAuth | Sirve para | No sirve para |
   |---|---|---|
   | Aplicación web | Login de la web y `google-sync` (usa el token que guarda el login) | `google-auth` por CLI |
   | Aplicación de escritorio | `google-auth` por CLI y `google-sync` | Login de la web |

   Si activas el login, usa el **cliente web** y no ejecutes `google-auth`: iniciar sesión ya
   guarda el token. Usa el de escritorio solo si sincronizas sin login.
3. Librerías: `.venv\Scripts\python -m pip install -r requirements-google.txt`.
   Usa siempre `python -m pip` (no `pip.exe`): si el venv se copió de otra carpeta,
   `pip.exe` instala en la ruta antigua. Ante la duda, recrea el venv (ver README).
4. En `.env`:
   ```
   CDM_AUTH_ENABLED=true
   CDM_AUTH_ALLOWED_EMAILS=["tu-correo@gmail.com"]
   ```
   Opcionales: `CDM_SESSION_SECRET` (≥ 32 caracteres; si no, se genera `secrets/session_secret`),
   `CDM_SESSION_MAX_AGE_DAYS` (7), `CDM_PUBLIC_URL` (obligatoria si abres la web desde un origen
   que no está en `CDM_ALLOWED_ORIGINS`: el login responde 400 "Host no permitido").
5. Reinicia el backend y abre la web → **Continuar con Google**.

La tarea de las 7:00 y la CLI leen `data/` directamente: el login no les afecta.

## Con Docker
- **El contenedor no lee `.env`.** Dentro de la imagen la app busca `/.env`, que no existe, y
  `docker-compose.yml` no usa `env_file`. Compose solo lee `.env` para sustituir `${...}`
  en el propio `docker-compose.yml`. Para activar el login o la sincronización en Docker,
  define las variables en la sección `environment:` del servicio `backend` (las claves,
  como `${CDM_SESSION_SECRET}`, referenciadas desde `.env`; nunca escritas en el YAML).
- La red `private` es `internal: true` (sin Internet) y la imagen no incluye las librerías de
  Google: **hoy el login con Google no funciona en Docker**. El diseño para habilitarlo
  (red de salida solo para el backend, volumen `/state` para el token, Compose secrets) está
  en el [ADR 0003](adr/0003-login-con-google-en-docker.md), pendiente de aprobación.
- Mientras tanto, la opción recomendada es ejecutar `google-sync` desde el host
  (`.venv\Scripts\python -m app.cli google-sync`) o usar el login en modo desarrollo.

## Próximos pasos (para el agente arquitecto)
- ADR de sincronización bidireccional (importar cambios hechos en el móvil): estrategia de
  conflictos por `updated`, borrados remotos, sincronización incremental con `updatedMin` /
  `syncToken`.
- Tests con dobles de los protocolos `TaskSyncProvider` / `CalendarSyncProvider`.
- Alternativa: exponer `data/` como servidor MCP (skill `mcp-builder`) para usarlo desde
  Claude en otros clientes.
