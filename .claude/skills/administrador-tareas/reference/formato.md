# Formato de archivos de `data/`

## Tarea — `data/tasks/<id>.md`

```markdown
---
title: Configurar credenciales de Google      # obligatorio, ≤ 200 caracteres
status: todo                                  # todo | doing | done
priority: medium                              # low | medium | high
project: Centro de Mando                      # opcional, ≤ 80 caracteres
due: 2026-12-09                               # opcional, AAAA-MM-DD
time: "09:30"                                 # opcional, HH:MM entre comillas
duration: 45                                  # opcional, minutos (5–1440)
tags: [integracion, google]                   # opcional, ≤ 20
created: 2026-12-03 10:00:00-06:00            # lo pone la app
updated: 2026-12-03 10:00:00-06:00            # actualízalo al editar
google_task_id: ...                           # interno: NO editar
google_event_id: ...                          # interno: NO editar
---

Descripción libre en Markdown. Listas de verificación permitidas:

- [ ] paso 1
- [x] paso 2
```

- El `id` es el nombre del archivo sin `.md`: solo `a-z`, `0-9`, `-`, `_`; empieza por letra o número.
  Archivos con otro nombre (mayúsculas, espacios) se ignoran y aparecen en el log del backend.
- Se aceptan valores en español escritos a mano: `pendiente`, `en progreso`, `hecha`,
  `alta`, `media`, `baja`. La app los normaliza.
- `time` sin comillas (`time: 10:30`) también funciona, pero escribe comillas por claridad.
- Tareas con `due` + `time` se sincronizan como **eventos de Google Calendar**; el resto como
  **Google Tasks** (cuando la integración esté activa).

## Nota — `data/notes/<id>.md`

```markdown
---
title: Ideas para el proyecto X
project: Proyecto X
tags: [ideas]
pinned: false          # true = aparece arriba
---

Contenido en Markdown.
```

## Reporte — `data/reports/AAAA-MM-DD.md`
Markdown libre generado por `python -m app.cli daily-report` (+ análisis de la skill `reporte-diario`).
