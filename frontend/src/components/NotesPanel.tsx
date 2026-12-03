import { useEffect, useMemo, useState } from 'react';
import { api } from '../api';
import { renderMarkdown } from '../lib/markdown';
import type { Note } from '../types';
import { Window } from './Window';

interface Props {
  notes: Note[];
  project: string;
  notify: (msg: string) => void;
}

const sortNotes = (a: Note, b: Note) =>
  Number(b.pinned) - Number(a.pinned) || (b.updated ?? '').localeCompare(a.updated ?? '');

export function NotesPanel({ notes, project, notify }: Props) {
  const visible = useMemo(
    () => notes.filter((n) => !project || n.project === project).sort(sortNotes),
    [notes, project],
  );
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [draft, setDraft] = useState({ title: '', body: '' });
  const [dirty, setDirty] = useState(false);
  const [preview, setPreview] = useState(true);

  const selected = notes.find((n) => n.id === selectedId) ?? null;

  // Selecciona la primera nota si no hay ninguna activa.
  useEffect(() => {
    if (!selected && visible.length) setSelectedId(visible[0].id);
  }, [selected, visible]);

  // Si el archivo cambia fuera de la app y no hay cambios locales, refleja la versión del disco.
  // (No depende de `dirty`: al guardar, `selected` aún es la versión vieja y pisaría el borrador.)
  useEffect(() => {
    if (selected && !dirty) setDraft({ title: selected.title, body: selected.body });
  }, [selected]); // eslint-disable-line react-hooks/exhaustive-deps

  const select = (id: string) => {
    if (dirty && !window.confirm('Hay cambios sin guardar. ¿Descartarlos?')) return;
    setDirty(false);
    setSelectedId(id);
  };

  const edit = (patch: Partial<typeof draft>) => {
    setDraft((d) => ({ ...d, ...patch }));
    setDirty(true);
  };

  const save = async () => {
    if (!selected || !draft.title.trim()) return;
    try {
      const saved = await api.updateNote(selected.id, { title: draft.title.trim(), body: draft.body });
      setDraft({ title: saved.title, body: saved.body });
      setDirty(false);
      notify('Nota guardada');
    } catch (err) {
      notify(`Error: ${(err as Error).message}`);
    }
  };

  const create = async () => {
    if (dirty && !window.confirm('Hay cambios sin guardar. ¿Descartarlos?')) return;
    try {
      const note = await api.createNote({ title: 'Nueva nota', project: project || undefined, body: '' });
      setDirty(false);
      setDraft({ title: note.title, body: note.body });
      setSelectedId(note.id);
      setPreview(false);
    } catch (err) {
      notify(`Error: ${(err as Error).message}`);
    }
  };

  const remove = async () => {
    if (!selected || !window.confirm(`¿Eliminar "${selected.title}"? Se moverá a data/.trash/`)) return;
    try {
      await api.deleteNote(selected.id);
      setSelectedId(null);
      setDirty(false);
    } catch (err) {
      notify(`Error: ${(err as Error).message}`);
    }
  };

  const togglePin = async () => {
    if (!selected) return;
    try {
      await api.updateNote(selected.id, { pinned: !selected.pinned });
    } catch (err) {
      notify(`Error: ${(err as Error).message}`);
    }
  };

  return (
    <Window
      title="notas"
      count={visible.length}
      className="area-notes"
      actions={
        <button className="btn" onClick={create}>
          + Nota
        </button>
      }
    >
      <div className="notes">
        <div className="notes-list">
          {visible.length === 0 && <div className="empty">Sin notas todavía.</div>}
          {visible.map((n) => (
            <button key={n.id} className={`note-item ${n.id === selectedId ? 'active' : ''}`} onClick={() => select(n.id)}>
              <div className="note-item-title">
                {n.pinned ? '📌 ' : ''}
                {n.id === selectedId && dirty ? '● ' : ''}
                {n.title}
              </div>
              <div className="note-item-sub">{n.project || n.updated?.slice(0, 10)}</div>
            </button>
          ))}
        </div>
        {selected ? (
          <div
            className="note-editor"
            onKeyDown={(e) => {
              if ((e.ctrlKey || e.metaKey) && e.key === 's') {
                e.preventDefault();
                void save();
              }
            }}
          >
            <input className="input note-title-input" value={draft.title} maxLength={200} onChange={(e) => edit({ title: e.target.value })} aria-label="Título de la nota" />
            <div className="note-toolbar">
              <div className="segmented">
                <button className={!preview ? 'active' : ''} onClick={() => setPreview(false)}>
                  Editar
                </button>
                <button className={preview ? 'active' : ''} onClick={() => setPreview(true)}>
                  Vista
                </button>
              </div>
              <button className="btn btn-ghost btn-icon" onClick={togglePin} title={selected.pinned ? 'Desfijar' : 'Fijar arriba'}>
                📌
              </button>
              <button className="btn btn-ghost btn-icon btn-danger" onClick={remove} title="Eliminar">
                🗑
              </button>
              <span className="hint">Ctrl+S</span>
              <button className="btn btn-primary" onClick={save} disabled={!dirty}>
                Guardar
              </button>
            </div>
            {preview ? (
              // El HTML pasa por DOMPurify en renderMarkdown().
              <div className="markdown" dangerouslySetInnerHTML={{ __html: renderMarkdown(draft.body || '_Nota vacía_') }} onDoubleClick={() => setPreview(false)} />
            ) : (
              <textarea className="textarea" value={draft.body} onChange={(e) => edit({ body: e.target.value })} placeholder="Escribe en Markdown…" />
            )}
          </div>
        ) : (
          <div className="empty">Selecciona o crea una nota.</div>
        )}
      </div>
    </Window>
  );
}
