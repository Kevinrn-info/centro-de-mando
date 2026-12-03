import type { Note, Report, Task, TaskInput } from './types';

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`/api${path}`, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...(init?.headers ?? {}) },
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail);
    } catch {
      /* respuesta sin JSON */
    }
    throw new ApiError(res.status, detail);
  }
  return res.status === 204 ? (undefined as T) : ((await res.json()) as T);
}

const json = (method: string, body: unknown): RequestInit => ({ method, body: JSON.stringify(body) });

export const api = {
  listTasks: () => request<Task[]>('/tasks'),
  createTask: (data: Partial<TaskInput>) => request<Task>('/tasks', json('POST', data)),
  updateTask: (id: string, data: Partial<TaskInput>) =>
    request<Task>(`/tasks/${encodeURIComponent(id)}`, json('PATCH', data)),
  deleteTask: (id: string) => request<void>(`/tasks/${encodeURIComponent(id)}`, { method: 'DELETE' }),

  listNotes: () => request<Note[]>('/notes'),
  createNote: (data: Partial<Note>) => request<Note>('/notes', json('POST', data)),
  updateNote: (id: string, data: Partial<Note>) =>
    request<Note>(`/notes/${encodeURIComponent(id)}`, json('PATCH', data)),
  deleteNote: (id: string) => request<void>(`/notes/${encodeURIComponent(id)}`, { method: 'DELETE' }),

  dailyReport: () => request<Report>('/reports/daily', { method: 'POST' }),
};
