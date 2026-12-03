import { useMemo, useState } from 'react';
import { useToday } from '../hooks/useToday';
import { MONTHS, WEEKDAYS_SHORT, longDate, monthGrid } from '../lib/dates';
import type { Task } from '../types';
import { Window } from './Window';

interface Props {
  tasks: Task[];
  onOpen: (task: Task) => void;
  onCreate: (due: string) => void;
  onMove: (task: Task, due: string) => void;
}

const sortInDay = (a: Task, b: Task) =>
  (a.status === 'done' ? 1 : 0) - (b.status === 'done' ? 1 : 0) ||
  (a.time ?? '99').localeCompare(b.time ?? '99');

export function Calendar({ tasks, onOpen, onCreate, onMove }: Props) {
  const today = useToday();
  const [cursor, setCursor] = useState(() => {
    const d = new Date();
    return { y: d.getFullYear(), m: d.getMonth() };
  });
  const [dropTarget, setDropTarget] = useState<string | null>(null);

  const days = useMemo(() => monthGrid(cursor.y, cursor.m), [cursor]);
  const byDay = useMemo(() => {
    const map = new Map<string, Task[]>();
    for (const t of tasks) {
      if (!t.due) continue;
      map.set(t.due, [...(map.get(t.due) ?? []), t]);
    }
    map.forEach((list) => list.sort(sortInDay));
    return map;
  }, [tasks]);

  const shift = (delta: number) =>
    setCursor(({ y, m }) => {
      const d = new Date(y, m + delta, 1);
      return { y: d.getFullYear(), m: d.getMonth() };
    });
  const goToday = () => {
    const d = new Date();
    setCursor({ y: d.getFullYear(), m: d.getMonth() });
  };
  const monthPrefix = `${cursor.y}-${String(cursor.m + 1).padStart(2, '0')}`;
  const inMonth = tasks.filter((t) => t.due?.startsWith(monthPrefix)).length;

  return (
    <Window
      title="calendario"
      count={inMonth}
      className="area-cal"
      actions={
        <>
          <button className="btn btn-ghost btn-icon" onClick={() => shift(-1)} aria-label="Mes anterior">
            ‹
          </button>
          <span className="cal-month">
            {MONTHS[cursor.m]} {cursor.y}
          </span>
          <button className="btn btn-ghost btn-icon" onClick={() => shift(1)} aria-label="Mes siguiente">
            ›
          </button>
          <button className="btn" onClick={goToday}>
            Hoy
          </button>
        </>
      }
    >
      <div className="cal">
        <div className="cal-weekdays">
          {WEEKDAYS_SHORT.map((d) => (
            <div key={d}>{d}</div>
          ))}
        </div>
        <div className="cal-grid">
          {days.map((iso) => {
            const items = byDay.get(iso) ?? [];
            const classes = [
              'cal-day',
              iso.startsWith(monthPrefix) ? '' : 'outside',
              iso === today ? 'today' : '',
              dropTarget === iso ? 'drop' : '',
            ].join(' ');
            return (
              <div
                key={iso}
                role="group"
                aria-label={`${longDate(iso)}${items.length ? `, ${items.length} tarea${items.length > 1 ? 's' : ''}` : ''}`}
                className={classes}
                onDoubleClick={(e) => e.target === e.currentTarget && onCreate(iso)}
                onDragOver={(e) => {
                  e.preventDefault();
                  setDropTarget(iso);
                }}
                onDragLeave={() => setDropTarget((cur) => (cur === iso ? null : cur))}
                onDrop={(e) => {
                  e.preventDefault();
                  setDropTarget(null);
                  const task = tasks.find((t) => t.id === e.dataTransfer.getData('text/task-id'));
                  if (task && task.due !== iso) onMove(task, iso);
                }}
              >
                <div className="cal-head">
                  <span className="cal-num">{Number(iso.slice(8))}</span>
                  <button className="cal-add" onClick={() => onCreate(iso)} aria-label={`Nueva tarea el ${iso}`}>
                    +
                  </button>
                </div>
                <div className="cal-items">
                  {items.map((t) => (
                    <button
                      key={t.id}
                      className={`chip p-${t.priority} ${t.status === 'done' ? 'done' : ''}`}
                      draggable
                      onDragStart={(e) => e.dataTransfer.setData('text/task-id', t.id)}
                      onClick={() => onOpen(t)}
                      title={t.title}
                    >
                      {t.time && <span className="chip-time">{t.time}</span>}
                      <span className="chip-label">{t.title}</span>
                    </button>
                  ))}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </Window>
  );
}
