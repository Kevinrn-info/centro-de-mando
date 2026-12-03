import { useEffect, useState } from 'react';
import type { AuthUser } from '../api';
import { longDate, todayISO } from '../lib/dates';

interface Props {
  projects: string[];
  project: string;
  onProject: (p: string) => void;
  live: boolean;
  onNewTask: () => void;
  onReport: () => void;
  user: AuthUser | null;
  onLogout?: () => void;
}

export function TopBar({ projects, project, onProject, live, onNewTask, onReport, user, onLogout }: Props) {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const id = window.setInterval(() => setNow(new Date()), 30_000);
    return () => window.clearInterval(id);
  }, []);
  const hhmm = now.toLocaleTimeString('es', { hour: '2-digit', minute: '2-digit' });

  return (
    <header className="topbar">
      <div className="brand">
        <svg className="brand-mark" viewBox="0 0 32 32" aria-hidden>
          <path d="M16 4 28 16 16 28 4 16Z" fill="none" stroke="var(--accent)" strokeWidth="2.2" />
          <path d="M16 10 22 16 16 22 10 16Z" fill="rgba(62,166,255,.18)" stroke="var(--accent-2)" strokeWidth="1.4" />
        </svg>
        Centro de Mando
      </div>
      <span className="clock">
        {longDate(todayISO())} · {hhmm}
      </span>
      <div className="topbar-spacer" />
      <select className="select project-select" value={project} onChange={(e) => onProject(e.target.value)} aria-label="Filtrar por proyecto">
        <option value="">Todos los proyectos</option>
        {projects.map((p) => (
          <option key={p} value={p}>
            {p}
          </option>
        ))}
      </select>
      <span className="live" role="status" title={live ? 'Sincronizado con la carpeta data/' : 'Sin conexión con la API'}>
        <span className={`live-dot ${live ? 'on' : ''}`} />
        {live ? 'en vivo' : 'desconectado'}
      </span>
      <button className="btn" onClick={onReport}>
        Reporte del día
      </button>
      <button className="btn btn-primary" onClick={onNewTask}>
        + Nueva tarea
      </button>
      {user && (
        <div className="user-chip" title={user.email}>
          <span className="user-avatar" aria-hidden>
            {(user.name || user.email).charAt(0).toUpperCase()}
          </span>
          <span className="user-name">{user.name || user.email}</span>
          {onLogout && (
            <button className="btn btn-ghost btn-icon" onClick={onLogout} title="Cerrar sesión" aria-label="Cerrar sesión">
              ⏻
            </button>
          )}
        </div>
      )}
    </header>
  );
}
