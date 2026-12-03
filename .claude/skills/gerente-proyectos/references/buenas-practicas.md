# Buenas prácticas (checklists breves)

## Gestión del trabajo
- Una tarea = un resultado verificable en ≤ 4 h. Si no, desglosar.
- Limitar el trabajo en curso (WIP ≤ 3). Terminar antes de empezar.
- Toda tarea importante tiene fecha; toda fecha tiene motivo.
- Revisión semanal fija (viernes): cerrar, reprogramar o descartar.
- Escribir la decisión, no solo la tarea (nota o ADR) cuando haya alternativas.

## Desarrollo
- **Git**: rama por cambio (`feat/...`, `fix/...`), commits pequeños con mensaje en imperativo
  ("Añade exportación PNG"), nunca commitear `.env`/`secrets/`. `git status` antes de cada commit.
- **Antes de codificar**: definir el criterio de aceptación y cómo se va a probar.
- **Tests**: el caso feliz + 1 borde + 1 error por cada función nueva. Arreglar un bug = test que
  lo reproduce primero.
- **Revisión**: leer el propio diff antes de cerrar la tarea (o `/code-review`).
- **Dependencias**: cada una nueva se justifica; fijar versiones; `npm audit` y `pip-audit`.
- **Seguridad**: validar entradas, mínimo privilegio, secretos fuera del código, escuchar en
  127.0.0.1 en local, revisar permisos OAuth (scopes mínimos).
- **Docker**: usuario sin root, imagen slim, `.dockerignore`, no copiar secretos en la imagen.
- **Documentación**: README con "cómo arrancar" en ≤ 5 pasos; ADR para decisiones difíciles de revertir.

## Análisis de datos
1. Formula la pregunta y la decisión que depende de ella antes de abrir los datos.
2. Explora: tamaño, nulos, duplicados, rangos, distribución (no saques conclusiones aún).
3. Define métricas exactas (numerador, denominador, periodo, filtros).
4. Compara contra una línea base o grupo de control; cuidado con medias en datos sesgados (usa mediana).
5. Valida: recalcula una cifra por otro camino; busca sesgos de selección y Simpson.
6. Comunica: conclusión primero, 1 gráfico por idea, incertidumbre explícita, siguiente acción.

## Hábitos diarios sugeridos
- 07:00 leer el reporte diario (2 min) → elegir 3 tareas.
- Bloques de foco de 50–90 min con una sola tarea `doing`.
- Fin del día: actualizar estados y anotar bloqueos en la tarea.
