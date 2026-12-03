export type Status = 'todo' | 'doing' | 'done';
export type Priority = 'low' | 'medium' | 'high';

export interface Task {
  id: string;
  title: string;
  status: Status;
  priority: Priority;
  project?: string | null;
  due?: string | null; // AAAA-MM-DD
  time?: string | null; // HH:MM
  duration?: number | null; // minutos
  tags: string[];
  body: string;
  created?: string | null;
  updated?: string | null;
  google_task_id?: string | null;
  google_event_id?: string | null;
}

export type TaskInput = Omit<Task, 'id' | 'created' | 'updated' | 'google_task_id' | 'google_event_id'>;

export interface Note {
  id: string;
  title: string;
  project?: string | null;
  tags: string[];
  pinned: boolean;
  body: string;
  created?: string | null;
  updated?: string | null;
}

export interface Report {
  date: string;
  path: string;
  content: string;
}

export const STATUS_LABEL: Record<Status, string> = {
  todo: 'Pendiente',
  doing: 'En curso',
  done: 'Hecha',
};

export const PRIORITY_LABEL: Record<Priority, string> = {
  high: 'Alta',
  medium: 'Media',
  low: 'Baja',
};
