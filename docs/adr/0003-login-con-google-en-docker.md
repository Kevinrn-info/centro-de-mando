# ADR 0003 — Login con Google en Docker y capa de autenticación

- Estado: **aceptado**
- Fecha: 2026-12-03
- Aprobación del usuario (2026-12-03): **U2** (red de salida solo para el backend), **U3**
  (`CDM_GOOGLE_SYNC_EMAIL`) y **U4** (volumen `/state` + Compose secrets). Se implementa en la
  oleada 3 (rama `oleada-3`).
- Relacionado: ADR 0002 (login con Google), acta `docs/reuniones/2026-12-03-revision-final.md`

## Contexto
El ADR 0002 dejó el login con Google funcionando en desarrollo, pero en Docker no puede funcionar:
1. ~~La imagen del backend solo instala `requirements.txt`.~~ **Resuelto en la oleada 2:**
   `ARG INSTALL_GOOGLE` (ver Decisión 1). Imagen base `python:3.12-slim`, arranque con
   `uvicorn app.main:create_app --factory`.
2. El backend vive en la red `private` (`internal: true`), sin salida a Internet para canjear el
   código ni verificar el `id_token`.
3. `secrets/` se montaría en solo lectura: no se puede guardar ni refrescar
   `google_token.json`, ni generar `session_secret`.
4. El contenedor no lee `.env` (no hay `env_file`; dentro de la imagen la raíz del proyecto es `/`).
5. Capas: `api/auth_routes.py` llama directamente a `providers/google_auth.py` y decide la
   política de guardado del token (lógica de negocio en la API).
6. Con varios correos en `CDM_AUTH_ALLOWED_EMAILS`, el último que inicia sesión sobrescribe el
   token de sincronización: las tareas podrían acabar en la cuenta de Google de otra persona.

## Decisión
1. **Imagen con extra opcional** — **ya implementado (oleada 2, backend)**:
   `ARG INSTALL_GOOGLE=false` en `backend/Dockerfile`; con `true` instala
   `requirements-google.txt` (versiones exactas). En compose:
   `build.args.INSTALL_GOOGLE: ${INSTALL_GOOGLE:-false}`. Por sí solo no habilita el login:
   faltan los puntos 2–4.
2. **Red de salida solo para el backend** *(U2)*: nueva red `egress` (no interna) a la que
   se une únicamente `backend`, y solo cuando se activa Google. `private` sigue siendo
   `internal: true` y el frontend no gana salida. No se publica ningún puerto nuevo.
   *Implementado* como archivo adicional `docker-compose.google.yml` (opt-in): sin él, el backend
   no tiene Internet y no se lee `secrets/`.
3. **Estado con escritura en `/state`** *(U4)*: volumen con nombre `cdm-state` montado en
   `/state` (la imagen crea `/state` con propietario 10001 y permisos 0700). Ahí va
   `CDM_GOOGLE_TOKEN_FILE=/state/google_token.json`, con escritura atómica y permisos 0600 (S10).
   *Implementado:* la clave de sesión no vive en `/state`; llega siempre por Compose secret (punto 4).
4. **Compose secrets** *(U4)*: `google_client_secret.json` y la clave de sesión entran como
   `secrets:` de Compose (`/run/secrets/...`, solo lectura) en lugar de montar `./secrets`
   entero. Sin `env_file` general: solo variables explícitas en `environment:`
   (`CDM_AUTH_ENABLED`, `CDM_AUTH_ALLOWED_EMAILS`, `CDM_GOOGLE_SYNC_EMAIL`...) tomadas de `.env`
   por interpolación `${...}`.
5. **Dueño del token de sincronización** *(U3)*: nueva opción `CDM_GOOGLE_SYNC_EMAIL`.
   - Si está definida, el token solo se guarda cuando inicia sesión ese correo.
   - Si no lo está y la allowlist tiene **un** correo, se usa ese.
   - Si no lo está y hay **varios**, **no se guarda** el token y se avisa en el log.
     *(Implementado solo el aviso en el log; `/api/auth/me` no lo expone.)*
   - Con el login configurado, un token sin dueño también se rechaza: los tokens anteriores
     obligan a reautorizar una vez.
   - El correo dueño se guarda dentro del JSON del token y se comprueba en `load_credentials`.
6. **Capa de servicios**: la orquestación del login (validar el correo, decidir si se guarda el
   token, construir la sesión) pasa a `services/auth.py`. `api/auth_routes.py` queda como
   HTTP fino (cookies, redirecciones) y `providers/google_auth.py` solo habla con Google.
   Sigue la regla API → services → providers.

## Alternativas
- **Montar `./secrets` con escritura**: más simple, pero el contenedor podría modificar o
  borrar credenciales del host. Descartada.
- **Quitar `internal: true` a `private`**: daría Internet también al frontend. Descartada.
- **`env_file: .env`**: pasaría al contenedor variables que no necesita. Descartada.
- **No soportar el login en Docker**: sincronizar desde el host con la tarea programada. Sigue
  siendo la opción recomendada si no se necesita el login en Docker; este ADR lo hace posible,
  no obligatorio.

## Consecuencias
- ✅ El login funciona igual en desarrollo y en Docker, con privilegios mínimos (solo el backend
  sale a Internet, y solo con Google activado).
- ✅ Las credenciales del host no se pueden modificar desde el contenedor; el estado mutable
  queda aislado en un volumen.
- ✅ El token de sincronización ya no cambia de cuenta según quién inicie sesión.
- ⚠️ Dos imágenes posibles (con y sin Google) y un volumen más que respaldar (`cdm-state`).
- ⚠️ Cambio de configuración: con varios correos permitidos hay que definir
  `CDM_GOOGLE_SYNC_EMAIL` o no habrá sincronización (fallo seguro).
- Sin dependencias nuevas: solo se usa `requirements-google.txt`, ya existente.

## Implementación (oleada 3, en curso en la rama `oleada-3`)
Además de lo anterior, backend valida el formato de los ids de Google guardados en el
frontmatter antes de `patch`/`delete`, y las excepciones de Google no exponen rutas del servidor.
Seguridad fija las imágenes base por digest y sube nginx a 1.28.

| Parte | Responsable | Archivos |
|---|---|---|
| ~~`ARG INSTALL_GOOGLE`~~ (hecho en O2) | backend | `backend/Dockerfile`, `docker-compose.yml` |
| Red `egress`, volumen `/state`, Compose secrets, `mkdir /state` + `chown` (sobre la imagen `python:3.12-slim` de O2) | seguridad | `docker-compose.yml`, `backend/Dockerfile` |
| `services/auth.py`, `CDM_GOOGLE_SYNC_EMAIL`, dueño en el token, tests | backend | `api/auth_routes.py`, `providers/google_auth.py`, `services/auth.py`, `config.py`, tests |
| Documentación | arquitecto | `docs/arquitectura.md`, `docs/integracion-google.md` |
