# Seguridad

Modelo de amenazas: aplicación personal en un PC. Los riesgos realistas son (1) que otra web
abierta en tu navegador manipule tu API local, (2) filtrar credenciales de Google en Git, en una
imagen Docker o en la nube, (3) paquetes maliciosos en dependencias y (4) contenido malicioso en
archivos Markdown (incluida la inyección de instrucciones a Claude).

| Riesgo | Medida |
|---|---|
| Exposición en la red | Backend y Vite escuchan en `127.0.0.1`. Docker publica solo `127.0.0.1:8080`. Backend en la red `private` (`internal: true`), sin salida a Internet. Solo con el override `docker-compose.google.yml` (ADR 0003) el backend se une además a la red `egress` para hablar con Google; el frontend nunca entra en `egress` (su red `public` existe solo para publicar el puerto). |
| CSRF desde otra web | `SecurityMiddleware`: peticiones que modifican datos con `Origin` ajeno → 403; sin `Origin`, `Sec-Fetch-Site` distinto de `same-origin`/`none` → 403. CORS restringido. |
| DNS rebinding | `TrustedHostMiddleware` solo acepta `localhost` y `127.0.0.1` por defecto; `backend` solo lo añade `docker-compose.yml` (`testserver` solo en tests). nginx reenvía el `Host` original para que se valide. |
| Path traversal | Ids validados con `^[a-z0-9][a-z0-9_-]{0,119}$` y comprobación de ruta resuelta (un enlace simbólico que sale de la carpeta se rechaza). |
| YAML malicioso | Loader derivado de `yaml.SafeLoader` **sin alias** (anclas/alias → archivo inválido: evita la expansión exponencial). Tests incluidos. |
| Archivos enormes (DoS) | Lectura de `.md` limitada a 1 MB (`MAX_FILE_BYTES`): en el listado se ignora con aviso; al pedirlo → 409. Entrada validada con Pydantic: longitudes máximas en título, cuerpo, proyecto y cada etiqueta (≤ 40 caracteres, ≤ 20 etiquetas). nginx: `client_max_body_size 1m`. |
| Fugas en errores | Contrato de errores: `{"detail": "<mensaje>"}` sin rutas, contenido de archivos ni valores enviados. Archivo dañado → 409 genérico; validación → 422 (campo y motivo); Google → 409 (no listo/ocupado) o 502, con el detalle solo en el log. `/api/health` devuelve solo `{status, watcher_alive}` (sin número de clientes). |
| XSS / contenido hostil en Markdown | `marked` + `DOMPurify` antes de cualquier `innerHTML`, con `FORBID_TAGS` (`style`, `form`, `input`, `button`, `textarea`, `select`, `iframe`, `object`…) y `FORBID_ATTR` (`style`, `formaction`, `srcset`); se eliminan las imágenes remotas y los enlaces llevan `rel="noopener noreferrer"`. CSP estricta en nginx (`default-src 'self'`) y CSP de desarrollo en Vite (`img-src`, `form-action`, `object-src`, `base-uri`). |
| Cabeceras HTTP | `add_header` solo a nivel `server` en nginx (ningún `location` lo redefine, así se heredan CSP, `nosniff`, `X-Frame-Options`, `Referrer-Policy`, `COOP`); la caché se controla con `expires` (`index.html` sin caché, `/assets/` 1 año). El backend añade sus propias cabeceras (`default-src 'none'`). |
| Pérdida de datos | Escritura atómica; borrar mueve a `data/.trash/`; `data/` versionado en Git. |
| Secretos en disco | El token de Google y `session_secret` se escriben de forma atómica (temporal con `mkstemp` = `O_EXCL` + `0600`, después `os.replace`); la clave de sesión no se pisa si otro proceso la crea a la vez. En Windows los permisos los hereda la carpeta del perfil. Test: `test_security_auth.py`. |
| Secretos en Git / Docker | `.gitignore`: `.env`, `.env.*`, `secrets/*` y, en cualquier carpeta, `*token*.json`, `*client_secret*.json`, `session_secret*`. Los contextos de build son `backend/` y `frontend/` (no incluyen `secrets/`) y sus `.dockerignore` excluyen además `.env`, `.env.*`, `secrets`, `*token*.json`, `*client_secret*.json`, `session_secret*`. Claude Code con lectura denegada (`.claude/settings.json`; solo afecta a sus herramientas de archivo, no a Bash). `gitleaks` **solo** si instalas pre-commit (`pip install pre-commit && pre-commit install`). |
| Tarea de las 7:00 con Claude | `scripts/ejecutar-reporte-diario.ps1` lanza `claude -p` con `--allowedTools "Read,Glob,Grep,Edit(data/reports/**),Write(data/reports/**)"` y `--disallowedTools "Bash"`: un `.md` malicioso no puede hacer que edite scripts ni ejecute comandos. Se comprueba `$LASTEXITCODE` y los fallos quedan en `logs/`. |
| OAuth | Scopes mínimos: `tasks` y `calendar.events` (+ `openid`/correo/perfil para el login). Token solo local. Flujo de escritorio con puerto aleatorio en 127.0.0.1 o login web (ADR 0002). |
| Acceso a la API | Opcional (`CDM_AUTH_ENABLED=true`): login con Google, solo correos de `CDM_AUTH_ALLOWED_EMAILS` con `email_verified`. Sesión en cookie `HttpOnly` + `SameSite=Lax` firmada con HMAC-SHA256 (7 días), con propósito separado (`session`/`oauth`) dentro de la firma. Clave ≥ 32 caracteres (vacía/corta → error al arrancar). Cookies malformadas → 401, nunca 500. OAuth con `state` (comparado en tiempo constante) + PKCE. URL de vuelta: `CDM_PUBLIC_URL` o el `Host` solo si coincide con `CDM_ALLOWED_ORIGINS` (si no, 400). `/api/docs` y `/api/openapi.json` ocultos con login activo. Tests: `test_auth.py`, `test_security_auth.py`. Ver ADR 0002. |
| Límites conocidos de la sesión | Las cookies no se aíslan por puerto: cualquier otro servidor que corra en `localhost:*` recibe `cdm_session`. Cerrar sesión no la revoca en el servidor (sin estado): caduca sola o al rotar `session_secret`. Aceptado en el modelo (quien controla otro servidor local ya ejecuta código en el PC). |
| Contenedores | Usuario no root (uid 10001), `read_only`, `cap_drop: ALL`, `no-new-privileges`, límites de memoria y `pids_limit` en ambos servicios. Librerías de Google solo con `INSTALL_GOOGLE=true` (menos superficie por defecto). Único directorio con escritura además de `/data` y `/tmp`: `/state` (volumen `cdm-state`, propietario 10001, `0700`), solo con el override de Google. |
| Credenciales en Docker | Override `docker-compose.google.yml`: `google_client_secret.json` y `session_secret` entran como **Compose secrets** (`/run/secrets`, solo lectura; no se monta `./secrets` ni la clave viaja en variables de entorno). El token de Google vive en `/state/google_token.json`, fuera del árbol del proyecto. Sin `env_file`: el contenedor solo recibe variables explícitas (`CDM_AUTH_*`, `CDM_GOOGLE_SYNC_EMAIL`, `CDM_PUBLIC_URL`, `CDM_TIMEZONE`…) interpoladas desde `.env`; `CDM_AUTH_ALLOWED_EMAILS` vacío por defecto = nadie entra. Sin el override, compose no lee ningún archivo de `secrets/`. Tests: `test_security_infra.py` (red interna, puertos en loopback, egress solo backend, endurecimiento, secrets, digests). |
| Cadena de suministro | Versiones exactas (`requirements.txt`, `requirements-google.txt`, `package-lock.json`), `ignore-scripts=true` en npm, `npm audit` y `pip-audit`. Fuentes servidas localmente (sin CDNs). Imágenes base fijadas por **digest** (`python:3.12-slim`, `node:22-alpine`, `nginx-unprivileged:1.28-alpine`, rama estable): para actualizarlas, `docker buildx imagetools inspect <imagen>` y cambiar el digest. Pendiente: hashes de pip. |

## Rutina recomendada
- Tras cambios en login, sesiones, CORS/CSRF, rutas de archivos o integraciones: pide al agente
  `seguridad` una revisión (revisa, reporta por gravedad y repara con tests).
- Mensual: revisar los digests de las imágenes base (parches de seguridad) y `npm audit --omit=dev` (frontend) y `.venv/Scripts/python -m pip_audit -r requirements.txt`
  (backend; usa `python -m`, los `.exe` del venv guardan la ruta absoluta donde se creó).
- Antes de subir a un remoto: `gitleaks detect` (si lo tienes) o `git log -p | findstr /i "secret token password"`.
- Si algún día expones la app fuera de tu PC: activa el login con Google (`CDM_AUTH_ENABLED=true`),
  define `CDM_PUBLIC_URL` con `https://` (la cookie pasa a `Secure`) y pon HTTPS delante.

## Copias del proyecto y OneDrive
El proyecto ya no vive en OneDrive (`C:\Users\<usuario>\Desktop\centro-de-mando`). Si alguna vez
lo copias o lo mueves:
- **Recrea `backend/.venv`** (`scripts\setup.ps1`): los lanzadores `.exe` del venv apuntan a la
  ruta original y ejecutarían el Python de la copia antigua.
- No dejes copias con `.env` o `secrets/` dentro de carpetas sincronizadas con la nube. Si alguna
  vez lo estuvieron, **revoca y rota** las credenciales (acceso de la app en tu cuenta de Google,
  client secret en Google Cloud y `secrets/session_secret`): borrar la copia no basta.
