import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// En desarrollo el frontend (5173) reenvía /api al backend local (8000).
// Ambos escuchan SOLO en 127.0.0.1: no quedan expuestos a tu red.
export default defineConfig({
  plugins: [react()],
  server: {
    host: '127.0.0.1',
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': { target: 'http://127.0.0.1:8000', changeOrigin: false },
    },
  },
  preview: { host: '127.0.0.1', port: 4173 },
  build: { sourcemap: false, target: 'es2022' },
});
