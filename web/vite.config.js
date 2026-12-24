import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// `npm run dev` proxies the API to `quorum serve` on 8001, so the app stays same-origin (no CORS).
// `npm run build` writes into the Python package, which serves it.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': { target: 'http://127.0.0.1:8001', changeOrigin: true },
      '/unlock': { target: 'http://127.0.0.1:8001', changeOrigin: true },
    },
  },
  build: { outDir: '../quorum/static', emptyOutDir: true },
});
