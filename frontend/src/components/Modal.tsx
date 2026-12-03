import { useEffect, useId, useRef, type KeyboardEvent as ReactKeyboardEvent, type ReactNode } from 'react';

interface Props {
  title: string;
  onClose: () => void;
  children: ReactNode;
  width?: number;
  /** Hay cambios sin guardar: Escape y clic en el fondo piden confirmación antes de cerrar. */
  dirty?: boolean;
}

const FOCUSABLE =
  'a[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

export function Modal({ title, onClose, children, width, dirty = false }: Props) {
  const titleId = useId();
  const overlayRef = useRef<HTMLDivElement>(null);
  const dialogRef = useRef<HTMLDivElement>(null);
  // Refs para registrar el listener de Escape una sola vez y leer siempre los valores actuales.
  const closeRef = useRef(onClose);
  const dirtyRef = useRef(dirty);
  closeRef.current = onClose;
  dirtyRef.current = dirty;

  const requestClose = () => {
    if (dirtyRef.current && !window.confirm('Hay cambios sin guardar. ¿Descartarlos?')) return;
    closeRef.current();
  };

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        requestClose();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  // Foco: entra al abrir, el fondo queda inerte y el foco vuelve al elemento que abrió el modal.
  useEffect(() => {
    const opener = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const dialog = dialogRef.current;
    if (dialog && !dialog.contains(document.activeElement)) {
      (dialog.querySelector<HTMLElement>('.modal-body ' + FOCUSABLE) ?? dialog).focus();
    }
    const overlay = overlayRef.current;
    // El aviso (.toast) sigue accesible para lectores de pantalla.
    const background = overlay?.parentElement
      ? [...overlay.parentElement.children].filter(
          (el): el is HTMLElement => el instanceof HTMLElement && el !== overlay && !el.classList.contains('toast'),
        )
      : [];
    background.forEach((el) => (el.inert = true));
    return () => {
      background.forEach((el) => (el.inert = false));
      if (opener && document.contains(opener)) opener.focus();
    };
  }, []);

  const trapTab = (e: ReactKeyboardEvent<HTMLDivElement>) => {
    if (e.key !== 'Tab' || !dialogRef.current) return;
    const items = [...dialogRef.current.querySelectorAll<HTMLElement>(FOCUSABLE)].filter((el) => el.offsetParent !== null);
    if (!items.length) {
      e.preventDefault();
      return;
    }
    const first = items[0];
    const last = items[items.length - 1];
    const active = document.activeElement;
    if (e.shiftKey && (active === first || !dialogRef.current.contains(active))) {
      e.preventDefault();
      last.focus();
    } else if (!e.shiftKey && (active === last || !dialogRef.current.contains(active))) {
      e.preventDefault();
      first.focus();
    }
  };

  return (
    <div ref={overlayRef} className="overlay" onMouseDown={(e) => e.target === e.currentTarget && requestClose()}>
      <div
        ref={dialogRef}
        className="modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        tabIndex={-1}
        onKeyDown={trapTab}
        style={width ? { width: `min(${width}px, 100%)` } : undefined}
      >
        <div className="modal-head">
          <h2 id={titleId}>{title}</h2>
          <button className="btn btn-ghost btn-icon" style={{ marginLeft: 'auto' }} onClick={requestClose} aria-label="Cerrar">
            ✕
          </button>
        </div>
        <div className="modal-body">{children}</div>
      </div>
    </div>
  );
}
