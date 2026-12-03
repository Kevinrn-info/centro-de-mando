import { useEffect, useRef, useState } from 'react';
import { api } from '../api';
import { downloadBlob, nodeToPng } from '../lib/exportImage';
import { renderMarkdown } from '../lib/markdown';
import type { Report } from '../types';
import { Modal } from './Modal';

export function ReportModal({ onClose, notify }: { onClose: () => void; notify: (m: string) => void }) {
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState<string | null>(null);
  const ref = useRef<HTMLDivElement>(null);

  const started = useRef(false);
  const alive = useRef(true);

  useEffect(() => {
    alive.current = true;
    // POST con efecto (escribe el reporte): una sola vez aunque StrictMode monte dos veces en desarrollo.
    if (!started.current) {
      started.current = true;
      api.dailyReport().then(
        (r) => alive.current && setReport(r),
        (e: Error) => alive.current && setError(e.message),
      );
    }
    return () => {
      alive.current = false;
    };
  }, []);

  const saveImage = async () => {
    if (!ref.current || !report) return;
    try {
      downloadBlob(await nodeToPng(ref.current), `reporte-${report.date}.png`);
      notify('Imagen del reporte guardada');
    } catch (err) {
      notify(`No se pudo exportar: ${(err as Error).message}`);
    }
  };

  return (
    <Modal title="Reporte del día" onClose={onClose} width={760}>
      {error && <div className="banner">{error}</div>}
      {!report && !error && <div className="empty">Generando…</div>}
      {report && (
        <>
          <div ref={ref} className="markdown" style={{ padding: 16, background: 'var(--panel)', borderRadius: 10 }} dangerouslySetInnerHTML={{ __html: renderMarkdown(report.content) }} />
          <div className="form-actions" style={{ marginTop: 12 }}>
            <small style={{ color: 'var(--faint)', fontFamily: 'var(--mono)' }}>Guardado en {report.path}</small>
            <button className="btn" style={{ marginLeft: 'auto' }} onClick={saveImage}>
              ⤓ Guardar como imagen
            </button>
          </div>
        </>
      )}
    </Modal>
  );
}
