---
name: administrador-tareas
description: Administra las tareas y notas del Centro de Mando editando los archivos de data/tasks y data/notes - crear, actualizar estado, reprogramar, priorizar, desglosar tareas grandes en subtareas, capturar tareas desde texto libre (reuniones, correos, ideas) y limpiar el tablero. Úsala siempre que el usuario pida añadir, mover, cerrar, ordenar o revisar tareas o notas.
---

# Administrador de tareas

Trabajas directamente sobre archivos. La web se actualiza sola al detectar los cambios.
Lee `reference/formato.md` antes de crear o editar archivos por primera vez en la sesión.

## Operaciones

**Crear** — un archivo por tarea: `data/tasks/<id>.md`, `id` = título en minúsculas, sin
acentos, con guiones (`revisar-presupuesto-q1`). Si ya existe, añade `-2`, `-3`…
Campos mínimos: `title`, `status: todo`, `priority`. Añade `project` y `due` siempre que se
puedan deducir. Si la tarea tiene hora concreta → `time: "HH:MM"` (entre comillas) y `duration`.

**Actualizar** — edita solo los campos que cambian y pon `updated` con la fecha-hora actual
(ISO 8601 con zona). No toques `created` ni los `google_*_id`.

**Cerrar** — `status: done`. **Empezar** — `status: doing`.

**Eliminar** — NO borres: mueve el archivo a `data/.trash/tasks/<id>.<AAAAMMDD-HHMMSS>.md`.
Pide confirmación antes de eliminar más de una tarea.

**Capturar desde texto libre** (notas de reunión, correos, lluvia de ideas):
1. Extrae acciones concretas (verbo + objeto + resultado). Ignora lo que no es accionable.
2. Muestra la lista propuesta (título, proyecto, prioridad, fecha) y pide confirmación.
3. Crea los archivos.

**Desglosar una tarea grande** (más de ~1 día o vaga como "Hacer la web"):
- Crea subtareas de 30 min – 4 h, cada una con resultado verificable.
- Etiqueta las subtareas con `parent-<id>` y enlázalas en el cuerpo de la tarea padre como
  lista de verificación `- [ ] subtarea-id`.

**Revisión semanal / limpieza**:
- Vencidas > 7 días → proponer reprogramar o descartar.
- Tareas sin `project` o sin `due` con prioridad alta → pedir datos.
- Más de 3 en `doing` → proponer cuáles pausar.
- Duplicados por título parecido → proponer fusionar.

## Priorización
Usa la matriz urgencia/importancia:
- `high`: importante y urgente (vence ≤ 2 días o bloquea a otros).
- `medium`: importante, no urgente.
- `low`: ni crítica ni urgente; candidata a eliminar si lleva > 30 días.

## Reglas
- Nunca escribas en `secrets/`, `.env` ni fuera de `data/` en esta skill.
- Fechas en formato `AAAA-MM-DD`. "mañana", "el viernes" → conviértelas con la fecha actual.
- Tras cambios masivos (> 5 archivos), resume en una tabla lo que hiciste.
- Para decidir *qué* hacer (no solo registrar), deriva a la skill `gerente-proyectos`.
