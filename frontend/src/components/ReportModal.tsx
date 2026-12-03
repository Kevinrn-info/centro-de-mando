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

  useEffect(() => {
    api.dailyReport().then(setReport, (e: Error) => setError(e.message));
  }, []);

  const saveImage = async () => {
    if (!ref.current || !report) return;
    downloadBlob(await nodeToPng(ref.current), `reporte-${report.date}.png`);
    notify('Imagen del reporte guardada');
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
