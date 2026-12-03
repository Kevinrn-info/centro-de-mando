import { useCallback, useMemo, useRef, useState } from 'react';
import { api, type AuthUser } from './api';
import { Calendar } from './components/Calendar';
import { NotesPanel } from './components/NotesPanel';
import { ReportModal } from './components/ReportModal';
import { TaskList } from './components/TaskList';
import { TaskModal } from './components/TaskModal';
import { TopBar } from './components/TopBar';
import { useWorkspace } from './hooks/useWorkspace';
import type { Status, Task, TaskInput } from './types';

type Editing = { task: Task | null; defaults?: Partial<TaskInput> } | null;

interface Props {
  user: AuthUser | null;
  onLogout?: () => void;
}

export default function App({ user, onLogout }: Props) {
  const { tasks, notes, live, error, reload } = useWorkspace();
  const [project, setProject] = useState('');
  const [editing, setEditing] = useState<Editing>(null);
  const [showReport, setShowReport] = useState(false);
  const [toast, setToast] = useState<string | null>(null);
  const toastTimer = useRef<number>();

  const notify = useCallback((msg: string) => {
    setToast(msg);
    window.clearTimeout(toastTimer.current);
    toastTimer.current = window.setTimeout(() => setToast(null), 2600);
  }, []);

  const projects = useMemo(
    () =>
      [...new Set([...tasks, ...notes].map((x) => x.project).filter((p): p is string => !!p))].sort((a, b) =>
        a.localeCompare(b),
      ),
    [tasks, notes],
  );
  const visibleTasks = useMemo(() => (project ? tasks.filter((t) => t.project === project) : tasks), [tasks, project]);

  const closeEditor = useCallback(() => {
    setEditing(null);
    void reload('tasks');
  }, [reload]);

  /** Ejecuta una acción de la API y recarga; devuelve false (y avisa) si falla. */
  const guard = async (fn: () => Promise<unknown>): Promise<boolean> => {
    try {
      await fn();
      await reload('tasks');
      return true;
    } catch (err) {
      notify(`Error: ${(err as Error).message}`);
      return false;
    }
  };

  return (
    <div className="app">
      <TopBar
        projects={projects}
        project={project}
        onProject={setProject}
        live={live}
        onNewTask={() => setEditing({ task: null, defaults: { project } })}
        onReport={() => setShowReport(true)}
        user={user}
        onLogout={onLogout}
      />
      {error && <div className="banner">No se pudo conectar con la API ({error}). ¿Está corriendo el backend?</div>}

      <main className="layout">
        <Calendar
          tasks={visibleTasks}
          onOpen={(task) => setEditing({ task })}
          onCreate={(due) => setEditing({ task: null, defaults: { due, project } })}
          onMove={(task, due) => guard(() => api.updateTask(task.id, { due }))}
        />
        <TaskList
          tasks={visibleTasks}
          onOpen={(task) => setEditing({ task })}
          onQuickAdd={(title) => guard(() => api.createTask({ title, project: project || null }))}
          onSetStatus={(task: Task, status: Status) => guard(() => api.updateTask(task.id, { status }))}
        />
        <NotesPanel notes={notes} project={project} notify={notify} />
      </main>

      {editing && <TaskModal task={editing.task} defaults={editing.defaults} projects={projects} onClose={closeEditor} notify={notify} />}
      {showReport && <ReportModal onClose={() => setShowReport(false)} notify={notify} />}
      {toast && (
        <div className="toast" role="status">
          {toast}
        </div>
      )}
    </div>
  );
}
