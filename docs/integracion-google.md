# Integración con Google Tasks y Google Calendar

Estado: **arquitectura lista, desactivada por defecto, sin probar contra la API real.**

## Cómo funciona
- Sincronización **unidireccional**: `data/` → Google. Tu carpeta sigue siendo la fuente de verdad.
- Tarea con `due` **y** `time` → evento en Google Calendar (duración `duration`, 60 min por defecto).
- Resto → tarea en Google Tasks (Google Tasks no guarda la hora).
- Los ids remotos se guardan en el frontmatter (`google_task_id`, `google_event_id`) para
  actualizar en lugar de duplicar. Los eventos usan además un **id determinista** derivado
  del id de la tarea: si una sincronización se corta, la siguiente no crea duplicados.
- Si una tarea pasa de evento a tarea (o al revés, al poner o quitar la hora), se **borra el
  elemento remoto anterior**.
- **Solo se tocan elementos remotos propios.** Antes de modificar o borrar, se comprueba:
  - un evento, si su id es el determinista de la tarea o su `cdm_id` coincide;
  - una tarea de Google Tasks, si sus notas terminan con la marca `[cdm:<id>]`.

  Si no cuadra (p. ej. un `google_*_id` editado a mano), el remoto no se toca y el error
  aparece en `errors`.
- **Los borrados locales no se propagan a Google**: borrar una tarea en `data/` (papelera)
  no borra su copia remota. Queda para el ADR de sincronización bidireccional.
- No se pueden lanzar dos sincronizaciones a la vez (la segunda recibe 409).

### Zona horaria de los eventos (`CDM_TIMEZONE`)
Orden de preferencia:
1. `CDM_TIMEZONE`, un nombre IANA (`Europe/Madrid`, `America/Mexico_City`...).
2. La variable de entorno `TZ`, si es un nombre IANA.
3. Sin nombre conocido: el **desfase horario local explícito** de cada evento (p. ej. `+01:00`).
   Google lo respeta, pero no ajusta el cambio de horario de los eventos que se repiten.

Si `CDM_TIMEZONE` está mal escrita, se usa **UTC** y se registra un aviso en el log del backend.

### Respuesta de `POST /api/integrations/google/sync`
```json
{"ok": true, "tasks_pushed": 3, "events_pushed": 1, "removed": 0, "errors": []}
```
| Código | Significado |
|---|---|
| 200 `ok: true` | Todo sincronizado |
| 200 `ok: false` | Fallo **parcial**: algunos elementos fallaron (ver `errors`) y el resto se sincronizó |
| 409 | Integración desactivada, Google sin autorizar o sin librerías, o ya hay una sincronización en curso |
| 502 | Google no responde o rechazó todos los elementos |

Los mensajes de error no incluyen rutas ni detalles internos del servidor.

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
  en los archivos de compose. Las variables se pasan una a una en `environment:`.
- **Imágenes fijadas por digest:** `python:3.12-slim` (3.12.16), `node:22-alpine` (22.23.5),
  `nginxinc/nginx-unprivileged:1.28-alpine` (1.28.2).
- **Librerías de Google en la imagen:** argumento de construcción `INSTALL_GOOGLE`, por
  defecto `false` para que la imagen siga siendo mínima. Compose lo toma de `.env` o del entorno:
  ```powershell
  $env:INSTALL_GOOGLE='true'; docker compose build backend
  # o bien
  docker build --build-arg INSTALL_GOOGLE=true backend
  ```
- **Sin Google (por defecto):** `docker compose up -d`. El backend no tiene Internet y no se
  lee `secrets/`; compose no falla aunque falten esos archivos.
- Si no necesitas el login en Docker, lo más sencillo es ejecutar `google-sync` desde el host
  (`.venv\Scripts\python -m app.cli google-sync`) con la tarea programada.

### Login con Google en Docker
Es **opcional** y se activa con el archivo adicional `docker-compose.google.yml`
([ADR 0003](adr/0003-login-con-google-en-docker.md)). Solo cambia esto:

| Pieza | Valor |
|---|---|
| Red de salida | El backend se une a `egress` (con Internet). `private` sigue `internal: true`; el frontend **nunca** entra en `egress` |
| Compose secrets (solo lectura) | `google_client_secret` ← `./secrets/google_client_secret.json` → `CDM_GOOGLE_CLIENT_SECRET_FILE=/run/secrets/google_client_secret` · `session_secret` ← `./secrets/session_secret` → `CDM_SESSION_SECRET_FILE=/run/secrets/session_secret` |
| Estado | Volumen con nombre `cdm-state` en `/state` (propietario 10001, permisos 0700) → `CDM_GOOGLE_TOKEN_FILE=/state/google_token.json`. `./secrets` no se monta |
| Variables (de `.env`) | `CDM_AUTH_ENABLED` (por defecto `true`), `CDM_AUTH_ALLOWED_EMAILS` (por defecto `[]` = nadie entra), `CDM_GOOGLE_SYNC_EMAIL`, `CDM_GOOGLE_ENABLED` (por defecto `false`), `CDM_PUBLIC_URL` (vacío = se deduce del Host). Base: `CDM_TIMEZONE` |

Pasos (una sola vez):
1. `secrets/google_client_secret.json`: cliente OAuth **Aplicación web** con las URI de
   redirección `http://localhost:8080/api/auth/google/callback` y
   `http://127.0.0.1:8080/api/auth/google/callback`.
2. `secrets/session_secret`: si ya usaste el login en desarrollo, existe. Si no, desde la raíz:
   ```powershell
   backend\.venv\Scripts\python -c "import secrets,pathlib; pathlib.Path('secrets/session_secret').write_text(secrets.token_urlsafe(48))"
   ```
3. En `.env`:
   ```
   INSTALL_GOOGLE=true
   CDM_AUTH_ALLOWED_EMAILS=["tu-correo@gmail.com"]
   CDM_GOOGLE_SYNC_EMAIL=tu-correo@gmail.com
   CDM_GOOGLE_ENABLED=true
   ```
4. Arranca con los dos archivos:
   ```powershell
   docker compose -f docker-compose.yml -f docker-compose.google.yml up --build -d
   ```
5. Abre http://localhost:8080 → **Continuar con Google**.

**Linux:** los Compose secrets son bind mounts con los permisos del host; el uid 10001 debe
poder leerlos (p. ej. `sudo chown 10001 secrets/session_secret secrets/google_client_secret.json`).

**Copia de seguridad del token.** Compose antepone el nombre del proyecto al volumen, así que
el volumen real es `centro-de-mando_cdm-state` (`docker volume ls`):
```powershell
docker run --rm -v centro-de-mando_cdm-state:/state -v "${PWD}:/backup" alpine tar czf /backup/cdm-state.tgz -C /state .
```
⚠️ `cdm-state.tgz` contiene el **refresh token** de Google: guárdalo fuera del repositorio y
nunca lo subas a git. Si se pierde el volumen, basta con volver a iniciar sesión.
Para borrarlo: `docker volume rm centro-de-mando_cdm-state`.

Sin probar todavía: la construcción de las imágenes (el daemon de Docker estaba parado), nginx
1.28 con nuestro `nginx.conf` y el login completo con Google.

### Dueño del token de sincronización (`CDM_GOOGLE_SYNC_EMAIL`)
Aplica en desarrollo y en Docker. El login guarda el token de Google (para `google-sync`)
solo para una cuenta:

| Configuración | Resultado |
|---|---|
| `CDM_GOOGLE_SYNC_EMAIL` definido (se pasa a minúsculas) | Solo se guarda el token cuando entra ese correo; otro correo autorizado entra en la web, pero no cambia el token |
| Sin definir y **un** correo en `CDM_AUTH_ALLOWED_EMAILS` | Se usa ese correo |
| Sin definir y **varios** correos | **No se guarda** el token y se registra un aviso en el log del backend; la sincronización queda desactivada |

- El token guarda su dueño (`cdm_owner`) y se comprueba al cargarlo. Con el login configurado,
  un token de otra cuenta **o sin dueño** se rechaza: `POST /api/integrations/google/sync`
  responde **409** con un mensaje genérico (sin rutas ni correos). La CLI muestra el detalle:
  «El token de Google no pertenece a la cuenta de sincronización. Vuelve a iniciar sesión con esa
  cuenta (CDM_GOOGLE_SYNC_EMAIL).»
- Un token nunca hereda el refresh token de otra cuenta.

### Migración desde versiones anteriores (una sola vez)
- **Token sin dueño:** los tokens guardados antes de este cambio no llevan `cdm_owner`. Vuelve a
  autorizar **una vez**, iniciando sesión en la web con la cuenta de sincronización o con
  `.venv\Scripts\python -m app.cli google-auth` (que ahora anota el correo efectivo).
- **Google Tasks sin marca:** las tareas creadas en Google Tasks antes del cambio no llevan
  `[cdm:<id>]` y la sincronización no las modificará (aparecen en `errors`). Bórralas en Google
  Tasks o quita `google_task_id` del frontmatter de la tarea local para que se cree de nuevo.

## Próximos pasos (para el agente arquitecto)
- ADR de sincronización bidireccional (importar cambios hechos en el móvil): estrategia de
  conflictos por `updated`, borrados remotos, sincronización incremental con `updatedMin` /
  `syncToken`.
- Tests con dobles de los protocolos `TaskSyncProvider` / `CalendarSyncProvider`.
- Alternativa: exponer `data/` como servidor MCP (skill `mcp-builder`) para usarlo desde
  Claude en otros clientes.
