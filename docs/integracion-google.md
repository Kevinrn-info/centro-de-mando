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
   .venv\Scripts\pip install -r requirements-google.txt
   .venv\Scripts\python -m app.cli google-auth
   ```
6. En `.env`: `CDM_GOOGLE_ENABLED=true`.
7. Sincroniza: `.venv\Scripts\python -m app.cli google-sync` (o `POST /api/integrations/google/sync`).

## Con Docker
La red `private` es `internal: true` (sin Internet). Para sincronizar desde el contenedor:
quita `internal: true`, monta `./secrets:/secrets:ro`, define
`CDM_GOOGLE_TOKEN_FILE=/secrets/google_token.json` e instala `requirements-google.txt` en la
imagen. Alternativa más segura: ejecutar `google-sync` desde el host con la tarea programada.

## Próximos pasos (para el agente arquitecto)
- ADR de sincronización bidireccional (importar cambios hechos en el móvil): estrategia de
  conflictos por `updated`, borrados remotos, sincronización incremental con `updatedMin` /
  `syncToken`.
- Tests con dobles de los protocolos `TaskSyncProvider` / `CalendarSyncProvider`.
- Alternativa: exponer `data/` como servidor MCP (skill `mcp-builder`) para usarlo desde
  Claude en otros clientes.
