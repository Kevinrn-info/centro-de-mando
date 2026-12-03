import { forwardRef } from 'react';
import { MONTHS, fromISODate, isISODate } from '../lib/dates';
import { PRIORITY_LABEL, STATUS_LABEL, type TaskInput } from '../types';

const WEEKDAYS = ['Domingo', 'Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado'];

/** Tarjeta visual de una tarea. Es lo que se exporta como imagen PNG para compartir. */
export const ShareCard = forwardRef<HTMLDivElement, { task: TaskInput }>(({ task }, ref) => {
  const d = isISODate(task.due) ? fromISODate(task.due) : null;
  return (
    <div ref={ref} className="share-card">
      <div className="sc-top">
        <span>◆ centro de mando</span>
        <span>{task.project || 'tarea'}</span>
      </div>
      {d ? (
        <div className="sc-date">
          <span className="sc-day">{String(d.getDate()).padStart(2, '0')}</span>
          <span className="sc-month">
            {WEEKDAYS[d.getDay()]}
            <br />
            {MONTHS[d.getMonth()]} {d.getFullYear()}
          </span>
        </div>
      ) : (
        <div className="sc-date">
          <span className="sc-month">Sin fecha asignada</span>
        </div>
      )}
      <h3 className="sc-title">{task.title || 'Tarea sin título'}</h3>
      <div className="sc-tags">
        {task.time && (
          <span>
            ⏱ {task.time}
            {task.duration ? ` · ${task.duration} min` : ''}
          </span>
        )}
        <span>Prioridad {PRIORITY_LABEL[task.priority].toLowerCase()}</span>
        {task.tags.map((t) => (
          <span key={t}>#{t}</span>
        ))}
      </div>
      <div className="sc-body">{plainText(task.body)}</div>
      <div className="sc-foot">
        <span className="sc-status">● {STATUS_LABEL[task.status]}</span>
        <span>{new Date().toLocaleDateString('es')}</span>
      </div>
    </div>
  );
});
ShareCard.displayName = 'ShareCard';

/** Quita la sintaxis Markdown para que la imagen muestre texto limpio. */
function plainText(md: string): string {
  return md
    .replace(/^```.*$/gm, '')
    .replace(/^#{1,6}\s+/gm, '')
    .replace(/^\s*[-*]\s+\[( |x)\]\s+/gim, (_, x: string) => (x.trim() ? '✓ ' : '○ '))
    .replace(/^\s*[-*]\s+/gm, '• ')
    .replace(/\*\*(.+?)\*\*|__(.+?)__/g, '$1$2')
    .replace(/`([^`]+)`/g, '$1')
    .replace(/\[([^\]]+)\]\([^)]+\)/g, '$1')
    .replace(/\n{3,}/g, '\n\n')
    .trim();
}
