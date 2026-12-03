import { useCallback, useEffect, useRef, useState } from 'react';
import { api } from '../api';
import type { Note, Task } from '../types';

type Kind = 'tasks' | 'notes';

/**
 * Carga tareas y notas y se mantiene sincronizado con la carpeta data/ mediante
 * Server-Sent Events: cualquier cambio en los archivos refresca la vista.
 */
export function useWorkspace() {
  const [tasks, setTasks] = useState<Task[]>([]);
  const [notes, setNotes] = useState<Note[]>([]);
  const [live, setLive] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const timers = useRef<Partial<Record<Kind, number>>>({});

  const reload = useCallback(async (kind: Kind) => {
    try {
      if (kind === 'tasks') setTasks(await api.listTasks());
      else setNotes(await api.listNotes());
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Error de conexión con la API');
    }
  }, []);

  const reloadSoon = useCallback(
    (kind: Kind) => {
      window.clearTimeout(timers.current[kind]);
      timers.current[kind] = window.setTimeout(() => void reload(kind), 150);
    },
    [reload],
  );

  useEffect(() => {
    const source = new EventSource('/api/events');
    source.addEventListener('ready', () => {
      setLive(true);
      // Al (re)conectar recargamos todo por si se perdió algún evento.
      reloadSoon('tasks');
      reloadSoon('notes');
    });
    source.addEventListener('change', (e) => {
      const { kinds } = JSON.parse((e as MessageEvent).data) as { kinds: string[] };
      kinds.forEach((k) => (k === 'tasks' || k === 'notes') && reloadSoon(k));
    });
    source.onerror = () => setLive(false);
    void reload('tasks');
    void reload('notes');
    return () => source.close();
  }, [reload, reloadSoon]);

  return { tasks, notes, live, error, reload };
}
