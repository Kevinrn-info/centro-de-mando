import type { ReactNode } from 'react';

interface Props {
  title: string;
  count?: number;
  actions?: ReactNode;
  className?: string;
  children: ReactNode;
}

/** Panel con aspecto de "ventana" que agrupa cada módulo (calendario, tareas, notas). */
export function Window({ title, count, actions, className = '', children }: Props) {
  return (
    <section className={`window ${className}`} aria-label={title}>
      <header className="window-head">
        <span className="window-dots" aria-hidden>
          <i />
          <i />
          <i />
        </span>
        <h2 className="window-title" style={{ margin: 0, fontWeight: 500 }}>
          {title}
        </h2>
        {count !== undefined && <span className="window-count">{count}</span>}
        <div className="window-actions">{actions}</div>
      </header>
      <div className="window-body">{children}</div>
    </section>
  );
}
