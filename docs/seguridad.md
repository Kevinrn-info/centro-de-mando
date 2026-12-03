# Seguridad

Modelo de amenazas: aplicación personal en un PC. Los riesgos realistas son (1) que otra web
abierta en tu navegador manipule tu API local, (2) filtrar credenciales de Google en Git o
en una imagen Docker, (3) paquetes maliciosos en dependencias y (4) contenido malicioso en
archivos Markdown.

| Riesgo | Medida |
|---|---|
| Exposición en la red | Backend y Vite escuchan en `127.0.0.1`. Docker publica solo `127.0.0.1:8080`. Backend en red interna sin salida a Internet. |
| CSRF desde otra web | `SecurityMiddleware`: peticiones que modifican datos con `Origin` ajeno → 403; sin `Origin`, `Sec-Fetch-Site` distinto de `same-origin`/`none` → 403. CORS restringido. |
| DNS rebinding | `TrustedHostMiddleware` solo acepta `localhost`, `127.0.0.1`, `backend` (`testserver` solo en tests). nginx reenvía el `Host` original para que se valide. |
| Path traversal | Ids validados con `^[a-z0-9][a-z0-9_-]{0,119}$` y comprobación de ruta resuelta. |
| YAML malicioso | `yaml.safe_load` siempre (test incluido). |
| XSS por Markdown | `marked` + `DOMPurify` antes de cualquier `innerHTML`. CSP estricta en nginx (`default-src 'self'`). |
| Pérdida de datos | Escritura atómica; borrar mueve a `data/.trash/`; `data/` versionado en Git. |
| Secretos | `.env` y `secrets/` en `.gitignore` y en `.dockerignore`; Claude Code con lectura denegada (`.claude/settings.json`); `gitleaks` en pre-commit. |
| OAuth | Scopes mínimos: `tasks` y `calendar.events`. Token solo local. Flujo de escritorio con puerto aleatorio en 127.0.0.1. |
| Acceso a la API | Opcional (`CDM_AUTH_ENABLED=true`): login con Google, solo correos de `CDM_AUTH_ALLOWED_EMAILS` con `email_verified`. Sesión en cookie `HttpOnly` + `SameSite=Lax` firmada con HMAC-SHA256 (7 días), con propósito separado (`session`/`oauth`) dentro de la firma. Clave ≥ 32 caracteres (vacía/corta → error al arrancar). Cookies malformadas → 401, nunca 500. OAuth con `state` (comparado en tiempo constante) + PKCE. URL de vuelta: `CDM_PUBLIC_URL` o el `Host` solo si coincide con `CDM_ALLOWED_ORIGINS` (si no, 400). `/api/docs` y `/api/openapi.json` ocultos con login activo. Tests: `test_auth.py`, `test_security_auth.py`. Ver ADR 0002. |
| Contenedores | Usuario no root (uid 10001), `read_only`, `cap_drop: ALL`, `no-new-privileges`, límites de memoria/pids. |
| Cadena de suministro | Versiones fijadas (`requirements.txt`, `package-lock.json`), `ignore-scripts=true` en npm, `npm audit` y `pip-audit`. Fuentes servidas localmente (sin CDNs). |

## Rutina recomendada
- Tras cambios en login, sesiones, CORS/CSRF, rutas de archivos o integraciones: pide al agente
  `seguridad` una revisión (revisa, reporta por gravedad y repara con tests).
- Mensual: `npm audit` (frontend) y `pip-audit -r requirements.txt` (backend).
- Antes de subir a un remoto: `git log -p | findstr /i "secret token password"` o `gitleaks detect`.
- Si algún día expones la app fuera de tu PC: activa el login con Google (`CDM_AUTH_ENABLED=true`),
  define `CDM_PUBLIC_URL` con `https://` (la cookie pasa a `Secure`) y pon HTTPS delante.

## Nota sobre OneDrive
El proyecto está dentro de OneDrive. `node_modules/` y `.venv/` contienen miles de archivos
que OneDrive intentará sincronizar. Recomendado: mover el proyecto fuera de OneDrive
(p. ej. `C:\dev\centro-de-mando`) y usar Git (+ un remoto privado) como copia de seguridad.
