# ADR 0001 — Archivos Markdown como fuente de verdad

- Estado: aceptado
- Fecha: 2026-12-03

## Contexto
El usuario quiere una web de tareas, calendario y notas "conectada a una carpeta donde van a ir
cambiando y agregando tareas", y que Claude (agentes y skills) pueda gestionarlas. Uso
personal, local, con integración futura con Google Tasks/Calendar.

## Decisión
Cada tarea y nota es un archivo `.md` con frontmatter YAML en `data/`. El backend FastAPI los
lee y escribe, y vigila la carpeta para avisar a la web por SSE. Google es un espejo
(sincronización unidireccional) a través de `providers/`.

## Alternativas
- **SQLite**: consultas más potentes, pero opaco para Claude y para editar a mano; diffs de Git inútiles.
- **Un JSON único**: simple, pero conflictos de escritura y diffs ruidosos.
- **Google como fuente de verdad**: dependencia de red y de la API; contradice "por ahora local".

## Consecuencias
- ✅ Legible, editable con cualquier herramienta, versionable en Git, ideal para Claude.
- ✅ Sin servidor de base de datos.
- ⚠️ Listar lee todos los archivos: correcto hasta miles de tareas. Si crece, añadir un índice
  en memoria invalidado por el vigilante.
- ⚠️ Escrituras concurrentes externas (editor + web a la vez): gana la última. Aceptable para un usuario.
