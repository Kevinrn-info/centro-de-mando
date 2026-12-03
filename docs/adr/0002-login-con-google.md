# ADR 0002 — Login con Google

- Estado: aceptado
- Fecha: 2026-12-03

## Contexto
Se pide una pantalla de login conectada con Google. Hasta ahora la API no tenía
autenticación (solo escuchaba en 127.0.0.1) y Google se autorizaba por CLI (`google-auth`).

## Decisión
- **OAuth 2.0 web (código + PKCE + `state`)** gestionado por el backend:
  `/api/auth/google/login` → Google → `/api/auth/google/callback`. La URL de vuelta pasa por el
  origen de la web (proxy de Vite o nginx) para que la cookie quede en ese origen.
- Se piden a la vez identidad (`openid email profile`) y los scopes de sincronización
  (`tasks`, `calendar.events`): un solo login deja conectado Google Tasks/Calendar.
- **Lista blanca** `CDM_AUTH_ALLOWED_EMAILS` + `email_verified`. Vacía = nadie entra. El token
  de Google solo se guarda si el correo está autorizado.
- **Sesión sin estado**: cookie `cdm_session` `HttpOnly`, `SameSite=Lax`, firmada con
  HMAC-SHA256 (stdlib, sin dependencias nuevas), caducidad 7 días. Quitar un correo de la
  lista invalida su sesión al instante.
- **Endurecimiento** (revisión de seguridad): la firma incluye el propósito del token
  (`session` u `oauth`), la clave debe tener ≥ 32 caracteres, y la URL de vuelta se deduce del
  `Host` solo si está en `CDM_ALLOWED_ORIGINS` (si no, define `CDM_PUBLIC_URL`).
- **Desactivado por defecto** (`CDM_AUTH_ENABLED=false`): sin credenciales de Google la app
  sigue funcionando como antes. La CLI y la tarea de las 7:00 no pasan por la API.

## Alternativas
- **Google Identity Services en el frontend (botón JS + id_token)**: requiere cargar scripts de
  `accounts.google.com` (rompe la CSP `default-src 'self'`) y no da tokens para sincronizar.
- **Sesiones en servidor / `SessionMiddleware`**: más piezas (almacén o `itsdangerous`) para un
  único usuario.
- **Usuario/contraseña local**: más superficie (hash, recuperación) y no conecta Google.

## Consecuencias
- ✅ Una sola acción para entrar y conectar Google; CSP intacta; sin dependencias nuevas obligatorias.
- ⚠️ Cerrar sesión no revoca la cookie en el servidor (es sin estado): caduca sola o al
  rotar `CDM_SESSION_SECRET` / borrar `secrets/session_secret`.
- ⚠️ En Docker el backend necesita salida a Internet para el login (la red `private` es interna).
