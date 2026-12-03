import { useRef, useState, type FormEvent } from 'react';
import { api } from '../api';
import { SHARE_MESSAGE, downloadBlob, nodeToPng, safeFilename, shareBlob } from '../lib/exportImage';
import type { Priority, Status, Task, TaskInput } from '../types';
import { Modal } from './Modal';
import { ShareCard } from './ShareCard';

interface Props {
  task: Task | null; // null = nueva
  defaults?: Partial<TaskInput>;
  projects: string[];
  onClose: () => void;
  notify: (msg: string) => void;
}

const EMPTY: TaskInput = { title: '', status: 'todo', priority: 'medium', project: '', due: '', time: '', duration: null, tags: [], body: '' };

export function TaskModal({ task, defaults, projects, onClose, notify }: Props) {
  const [form, setForm] = useState<TaskInput>(() => ({ ...EMPTY, ...defaults, ...(task ? editable(task) : {}) }));
  const [tagsText, setTagsText] = useState(form.tags.join(', '));
  const initial = useRef(JSON.stringify([form, tagsText]));
  const dirty = JSON.stringify([form, tagsText]) !== initial.current;
  const [saving, setSaving] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const cardRef = useRef<HTMLDivElement>(null);

  const set = <K extends keyof TaskInput>(key: K, value: TaskInput[K]) => setForm((f) => ({ ...f, [key]: value }));
  const preview: TaskInput = { ...form, tags: splitTags(tagsText) };

  const save = async (e: FormEvent) => {
    e.preventDefault();
    setSaving(true);
    // Solo los campos editables (sin id/created/updated/google_*).
    const payload: Partial<TaskInput> = {
      ...editable(preview),
      project: form.project?.trim() || null,
      due: form.due || null,
      time: form.time || null,
      duration: form.duration || null,
    };
    try {
      if (task) await api.updateTask(task.id, payload);
      else await api.createTask(payload);
      notify(task ? 'Tarea guardada' : 'Tarea creada');
      onClose();
    } catch (err) {
      notify(`Error: ${(err as Error).message}`);
    } finally {
      setSaving(false);
    }
  };

  const remove = async () => {
    if (!task || !window.confirm(`¿Eliminar "${task.title}"? Se moverá a data/.trash/`)) return;
    setDeleting(true);
    try {
      await api.deleteTask(task.id);
      notify('Tarea eliminada');
      onClose();
    } catch (err) {
      notify(`Error: ${(err as Error).message}`);
    } finally {
      setDeleting(false);
    }
  };

  const exportImage = async (mode: 'save' | 'share') => {
    if (!cardRef.current) return;
    setExporting(true);
    try {
      const blob = await nodeToPng(cardRef.current);
      const filename = `${form.due || 'tarea'}-${safeFilename(form.title)}.png`;
      if (mode === 'save') {
        downloadBlob(blob, filename);
        notify('Imagen guardada');
      } else {
        notify(SHARE_MESSAGE[await shareBlob(blob, filename, form.title)]);
      }
    } catch (err) {
      notify(`No se pudo exportar: ${(err as Error).message}`);
    } finally {
      setExporting(false);
    }
  };

  return (
    <Modal title={task ? 'Editar tarea' : 'Nueva tarea'} onClose={onClose} dirty={dirty && !saving}>
      <div className="task-modal">
        <form className="task-form" onSubmit={save}>
          <label className="field">
            <span>Título</span>
            <input className="input" autoFocus required maxLength={200} value={form.title} onChange={(e) => set('title', e.target.value)} />
          </label>
          <div className="row">
            <label className="field">
              <span>Estado</span>
              <select className="select" value={form.status} onChange={(e) => set('status', e.target.value as Status)}>
                <option value="todo">Pendiente</option>
                <option value="doing">En curso</option>
                <option value="done">Hecha</option>
              </select>
            </label>
            <label className="field">
              <span>Prioridad</span>
              <select className="select" value={form.priority} onChange={(e) => set('priority', e.target.value as Priority)}>
                <option value="high">Alta</option>
                <option value="medium">Media</option>
                <option value="low">Baja</option>
              </select>
            </label>
          </div>
          <div className="row">
            <label className="field">
              <span>Fecha</span>
              <input className="input" type="date" value={form.due ?? ''} onChange={(e) => set('due', e.target.value)} />
            </label>
            <label className="field">
              <span>Hora</span>
              <input className="input" type="time" value={form.time ?? ''} onChange={(e) => set('time', e.target.value)} />
            </label>
            <label className="field">
              <span>Duración (min)</span>
              <input className="input" type="number" min={5} max={1440} step={5} value={form.duration ?? ''} onChange={(e) => set('duration', e.target.value ? Number(e.target.value) : null)} />
            </label>
          </div>
          <div className="row">
            <label className="field">
              <span>Proyecto</span>
              <input className="input" list="cdm-projects" maxLength={80} value={form.project ?? ''} onChange={(e) => set('project', e.target.value)} />
              <datalist id="cdm-projects">
                {projects.map((p) => (
                  <option key={p} value={p} />
                ))}
              </datalist>
            </label>
            <label className="field">
              <span>Etiquetas (separadas por coma)</span>
              <input className="input" value={tagsText} onChange={(e) => setTagsText(e.target.value)} />
            </label>
          </div>
          <label className="field">
            <span>Descripción (Markdown)</span>
            <textarea className="textarea" rows={7} value={form.body} onChange={(e) => set('body', e.target.value)} />
          </label>
          <div className="form-actions">
            <button className="btn btn-primary" type="submit" disabled={saving}>
              {saving ? 'Guardando…' : 'Guardar'}
            </button>
            <button className="btn btn-ghost" type="button" onClick={onClose}>
              Cancelar
            </button>
            {task && (
              <button className="btn btn-danger" type="button" style={{ marginLeft: 'auto' }} onClick={remove} disabled={deleting || saving}>
                Eliminar
              </button>
            )}
          </div>
          {task && <small style={{ color: 'var(--faint)', fontFamily: 'var(--mono)' }}>data/tasks/{task.id}.md</small>}
        </form>

        <aside className="share-side">
          <ShareCard ref={cardRef} task={preview} />
          <div className="actions">
            <button className="btn" onClick={() => exportImage('save')} disabled={exporting}>
              ⤓ Guardar imagen
            </button>
            <button className="btn" onClick={() => exportImage('share')} disabled={exporting}>
              ↗ Compartir
            </button>
          </div>
        </aside>
      </div>
    </Modal>
  );
}

function editable(t: TaskInput): TaskInput {
  const { title, status, priority, project, due, time, duration, tags, body } = t;
  return { title, status, priority, project, due, time, duration, tags, body };
}

function splitTags(text: string): string[] {
  return text
    .split(',')
    .map((t) => t.trim())
    .filter(Boolean)
    .slice(0, 20);
}
