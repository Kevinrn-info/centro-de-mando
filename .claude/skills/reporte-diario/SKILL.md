---
name: reporte-diario
description: Genera el reporte diario del Centro de Mando (por defecto a las 7:00) con el estado de las tareas de data/tasks y un análisis tipo 3P (Progreso, Planes, Problemas). Úsala cuando el usuario pida el reporte del día, un resumen matutino, "¿cómo voy?", o cuando la tarea programada de las 7:00 la invoque. También explica cómo programarla o cambiar la hora.
---

# Reporte diario

Produce `data/reports/AAAA-MM-DD.md`: una parte automática (datos) + una parte de análisis (tú).

## Paso 1 — Generar la parte automática
Desde la raíz del proyecto:

```bash
cd backend && .venv/Scripts/python -m app.cli daily-report          # hoy
cd backend && .venv/Scripts/python -m app.cli daily-report --date 2026-12-05
```

Esto escribe el resumen, foco sugerido, vencidas, hoy, en curso, próximos 7 días,
completadas desde ayer y conteo por proyecto. Si el comando falla (no hay venv), lee
`data/tasks/*.md` directamente y construye las mismas secciones a mano.

## Paso 2 — Añadir el análisis
Lee el reporte generado, las tareas de `data/tasks/` y las notas recientes de `data/notes/`.
Añade AL FINAL del archivo (no reescribas la parte automática) esta sección:

```markdown
## 🧭 Análisis del gerente

**Progreso:** 1–3 frases con datos (qué se completó, % de avance por proyecto).
**Planes:** 1–3 frases: las 3 tareas que más mueven la aguja hoy y por qué.
**Problemas:** 1–3 frases: bloqueos, tareas vencidas repetidamente, exceso de trabajo en curso.

### Recomendaciones
- Máx. 3 acciones concretas (p. ej. "Divide `configurar-credenciales-google` en 3 subtareas",
  "Limita a 2 las tareas en curso", "Reprograma X al viernes").
```

Formato 3P inspirado en la skill `internal-comms` (ver `.claude/skills/internal-comms/examples/3p-updates.md`):
conciso, se lee en menos de 60 s, basado en datos, tono directo.

## Reglas
- No modifiques tareas durante el reporte; solo sugiere. Si el usuario acepta una sugerencia,
  usa la skill `administrador-tareas`.
- Señala explícitamente tareas vencidas más de 7 días: o se replanifican o se descartan.
- Si hay más de 3 tareas `doing`, recomiéndale cerrar antes de empezar otras (límite WIP).
- Termina mostrando al usuario el resumen 3P en el chat y la ruta del archivo.

## Programación a las 7:00 (Windows)
La tarea programada ya está preparada en `scripts/`:

```powershell
# registrar (solo datos, sin coste)
powershell -ExecutionPolicy Bypass -File scripts\registrar-reporte-diario.ps1
# registrar incluyendo el análisis de Claude
powershell -ExecutionPolicy Bypass -File scripts\registrar-reporte-diario.ps1 -ConClaude
# cambiar hora / quitar
powershell -ExecutionPolicy Bypass -File scripts\registrar-reporte-diario.ps1 -Hora 06:45
powershell -ExecutionPolicy Bypass -File scripts\registrar-reporte-diario.ps1 -Quitar
```

El registro de ejecuciones queda en `logs/reporte-diario.log`. Si el PC está apagado a las
7:00 se ejecuta al encenderlo. Alternativa en la nube: la skill `schedule` de Claude Code
(requiere que el repositorio esté en GitHub).
