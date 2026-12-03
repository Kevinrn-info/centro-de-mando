import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// CSP de desarrollo: más laxa que la de nginx (HMR necesita script inline y WebSocket), pero ya restringe
// imágenes, formularios, objetos y <base>. La CSP de producción vive en nginx.conf.
const DEV_CSP = [
  "img-src 'self' data: blob:",
  "media-src 'self' blob:",
  "object-src 'none'",
  "base-uri 'none'",
  "form-action 'self'",
  "connect-src 'self' ws: wss:",
].join('; ');

// En desarrollo el frontend (5173) reenvía /api al backend local (8000).
// Ambos escuchan SOLO en 127.0.0.1: no quedan expuestos a tu red.
export default defineConfig({
  plugins: [react()],
  server: {
    host: '127.0.0.1',
    port: 5173,
    strictPort: true,
    headers: { 'Content-Security-Policy': DEV_CSP },
    proxy: {
      '/api': { target: 'http://127.0.0.1:8000', changeOrigin: false },
    },
  },
  preview: { host: '127.0.0.1', port: 4173 },
  build: { sourcemap: false, target: 'es2022' },
});
