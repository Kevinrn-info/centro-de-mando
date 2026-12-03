import { toBlob } from 'html-to-image';

export type ShareOutcome = 'shared' | 'copied' | 'downloaded' | 'cancelled';

export async function nodeToPng(node: HTMLElement): Promise<Blob> {
  // Sin esperar a las fuentes, la imagen puede salir con la tipografía de respaldo.
  await document.fonts?.ready;
  const blob = await toBlob(node, { pixelRatio: 2, cacheBust: true });
  if (!blob) throw new Error('No se pudo generar la imagen');
  return blob;
}

export function downloadBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/**
 * Compartir con la hoja nativa del sistema (Windows/Android/iOS) si el navegador lo permite.
 * Si no, copia la imagen al portapapeles; como último recurso, la descarga.
 */
export async function shareBlob(blob: Blob, filename: string, title: string): Promise<ShareOutcome> {
  const file = new File([blob], filename, { type: 'image/png' });
  if (navigator.canShare?.({ files: [file] })) {
    try {
      await navigator.share({ files: [file], title });
      return 'shared';
    } catch (err) {
      if ((err as DOMException).name === 'AbortError') return 'cancelled';
    }
  }
  if (navigator.clipboard && 'ClipboardItem' in window) {
    try {
      await navigator.clipboard.write([new ClipboardItem({ 'image/png': blob })]);
      return 'copied';
    } catch {
      /* sin permiso de portapapeles */
    }
  }
  downloadBlob(blob, filename);
  return 'downloaded';
}

export const SHARE_MESSAGE: Record<ShareOutcome, string> = {
  shared: 'Compartida',
  copied: 'Imagen copiada al portapapeles',
  downloaded: 'Imagen descargada',
  cancelled: 'Cancelado',
};

export function safeFilename(text: string): string {
  return (
    text
      .normalize('NFKD')
      .replace(/[̀-ͯ]/g, '')
      .replace(/[^a-zA-Z0-9]+/g, '-')
      .replace(/^-+|-+$/g, '')
      .toLowerCase()
      .slice(0, 60) || 'tarea'
  );
}
