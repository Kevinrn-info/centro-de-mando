import { useMemo, useState, type FormEvent } from 'react';
import { useToday } from '../hooks/useToday';
import { daysFromToday, relativeDue } from '../lib/dates';
import { STATUS_LABEL, type Status, type Task } from '../types';
import { Window } from './Window';

type Filter = 'open' | 'doing' | 'done' | 'all';

interface Props {
  tasks: Task[];
  onOpen: (task: Task) => void;
  /** Devuelve true si se creó; si falla, el texto escrito se conserva. */
  onQuickAdd: (title: string) => Promise<boolean>;
  onSetStatus: (task: Task, status: Status) => void;
}

const PRIO_ORDER = { high: 0, medium: 1, low: 2 } as const;
const STATUS_ORDER = { doing: 0, todo: 1, done: 2 } as const;

function compare(a: Task, b: Task) {
  return (
    STATUS_ORDER[a.status] - STATUS_ORDER[b.status] ||
    (a.due ?? '9999').localeCompare(b.due ?? '9999') ||
    PRIO_ORDER[a.priority] - PRIO_ORDER[b.priority] ||
    a.title.localeCompare(b.title)
  );
}

const NEXT: Record<Status, Status> = { todo: 'done', doing: 'done', done: 'todo' };

export function TaskList({ tasks, onOpen, onQuickAdd, onSetStatus }: Props) {
  const [filter, setFilter] = useState<Filter>('open');
  const [title, setTitle] = useState('');
  const [busy, setBusy] = useState(false);
  useToday(); // re-render a medianoche para actualizar «hoy» y los vencidos

  const visible = useMemo(() => {
    const f = tasks.filter((t) =>
      filter === 'all' ? true : filter === 'open' ? t.status !== 'done' : t.status === filter,
    );
    return f.sort(compare);
  }, [tasks, filter]);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!title.trim()) return;
    setBusy(true);
    try {
      if (await onQuickAdd(title.trim())) setTitle('');
    } finally {
      setBusy(false);
    }
  };

  const open = tasks.filter((t) => t.status !== 'done').length;

  return (
    <Window
      title="tareas"
      count={open}
      className="area-tasks"
      actions={
        <div className="segmented" role="group" aria-label="Filtrar tareas">
          {(
            [
              ['open', 'Abiertas'],
              ['doing', 'En curso'],
              ['done', 'Hechas'],
              ['all', 'Todas'],
            ] as [Filter, string][]
          ).map(([key, label]) => (
            <button key={key} className={filter === key ? 'active' : ''} onClick={() => setFilter(key)} aria-pressed={filter === key}>
              {label}
            </button>
          ))}
        </div>
      }
    >
      <form className="quick-add" onSubmit={submit}>
        <input className="input" aria-label="Nueva tarea rápida" placeholder="Añadir tarea rápida y pulsar Enter…" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={200} disabled={busy} />
      </form>
      {visible.length === 0 ? (
        <div className="empty">No hay tareas en esta vista.</div>
      ) : (
        <ul className="task-list">
          {visible.map((t) => {
            const n = t.due ? daysFromToday(t.due) : null;
            const dueClass = n === null || t.status === 'done' ? '' : n < 0 ? 'overdue' : n === 0 ? 'today' : '';
            return (
              <li key={t.id} className={`task ${t.status}`} onClick={() => onOpen(t)}>
                <button
                  className={`task-check ${t.status}`}
                  onClick={(e) => {
                    e.stopPropagation();
                    onSetStatus(t, NEXT[t.status]);
                  }}
                  aria-label={t.status === 'done' ? 'Marcar como pendiente' : 'Marcar como hecha'}
                  title={STATUS_LABEL[t.status]}
                >
                  {t.status === 'done' ? '✓' : ''}
                </button>
                <div className="task-main">
                  <div className="task-title">
                    <button
                      className="task-title-btn"
                      onClick={(e) => {
                        e.stopPropagation();
                        onOpen(t);
                      }}
                    >
                      {t.title}
                    </button>
                  </div>
                  <div className="task-meta">
                    <span className={`prio prio-${t.priority}`} title={`Prioridad ${t.priority}`} />
                    {t.due && (
                      <span className={`pill ${dueClass}`}>
                        {relativeDue(t.due)}
                        {t.time ? ` · ${t.time}` : ''}
                      </span>
                    )}
                    {t.status === 'doing' && <span className="pill" style={{ color: 'var(--accent)' }}>en curso</span>}
                    {t.project && <span className="pill">{t.project}</span>}
                  </div>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </Window>
  );
}
