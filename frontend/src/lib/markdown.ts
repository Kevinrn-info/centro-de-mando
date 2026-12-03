import DOMPurify from 'dompurify';
import { marked } from 'marked';

marked.setOptions({ gfm: true, breaks: true });

/** Etiquetas/atributos que nunca deben salir de una nota: permitirían superponer UI falsa (CSS) o formularios. */
const FORBID_TAGS = ['style', 'form', 'input', 'button', 'textarea', 'select', 'option', 'link', 'meta', 'iframe', 'object', 'embed', 'video', 'audio', 'source', 'track'];
const FORBID_ATTR = ['style', 'formaction', 'srcset', 'poster', 'background'];
const EXTERNAL_SRC = /^\s*(?:[a-z][a-z0-9+.-]*:)?\/\//i;

DOMPurify.addHook('afterSanitizeAttributes', (node) => {
  if (node.tagName === 'A') {
    node.setAttribute('rel', 'noopener noreferrer');
    if (node.hasAttribute('href')) node.setAttribute('target', '_blank');
  }
  if (node.tagName === 'IMG') {
    const src = node.getAttribute('src') ?? '';
    // Sin imágenes remotas (rastreo y fugas); la CSP ya las bloquea, aquí se eliminan también del DOM.
    if (EXTERNAL_SRC.test(src) || /^\s*https?:/i.test(src)) node.remove();
  }
});

/** Markdown -> HTML siempre sanitizado (las notas pueden venir de archivos editados fuera de la app). */
export function renderMarkdown(source: string): string {
  const html = marked.parse(source, { async: false }) as string;
  return DOMPurify.sanitize(html, { USE_PROFILES: { html: true }, FORBID_TAGS, FORBID_ATTR });
}
