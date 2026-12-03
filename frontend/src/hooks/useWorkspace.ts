import { useCallback, useEffect, useRef, useState } from 'react';
import { api } from '../api';
import type { Note, Task } from '../types';

type Kind = 'tasks' | 'notes';

const RETRY_BASE_MS = 3_000;
const RETRY_MAX_MS = 30_000;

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
    let source: EventSource | null = null;
    let retryTimer: number | undefined;
    let attempt = 0;
    let everConnected = false;
    let disposed = false;

    const connect = () => {
      const es = new EventSource('/api/events');
      source = es;
      es.addEventListener('ready', () => {
        attempt = 0;
        setLive(true);
        // La primera carga ya se hizo abajo; al RE-conectar recargamos por si se perdió algún evento.
        if (everConnected) {
          reloadSoon('tasks');
          reloadSoon('notes');
        }
        everConnected = true;
      });
      es.addEventListener('change', (e) => {
        try {
          const { kinds } = JSON.parse((e as MessageEvent).data) as { kinds: string[] };
          kinds.forEach((k) => (k === 'tasks' || k === 'notes') && reloadSoon(k));
        } catch {
          /* evento mal formado: se ignora */
        }
      });
      es.onerror = () => {
        setLive(false);
        // Con 401/502 el navegador cierra la conexión y NO reintenta: lo hacemos nosotros con backoff.
        if (es.readyState === EventSource.CLOSED && !disposed) {
          es.close();
          const delay = Math.min(RETRY_MAX_MS, RETRY_BASE_MS * 2 ** attempt++);
          retryTimer = window.setTimeout(connect, delay);
          // Una petición normal detecta la sesión caducada (401) y devuelve al login.
          void reload('tasks');
        }
      };
    };

    connect();
    void reload('tasks');
    void reload('notes');

    const pending = timers.current;
    return () => {
      disposed = true;
      source?.close();
      window.clearTimeout(retryTimer);
      window.clearTimeout(pending.tasks);
      window.clearTimeout(pending.notes);
    };
  }, [reload, reloadSoon]);

  return { tasks, notes, live, error, reload };
}
