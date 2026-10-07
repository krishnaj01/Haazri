import { fileURLToPath, URL } from 'node:url';

import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import { defineConfig, loadEnv } from 'vite';

export default defineConfig(({ mode }) => {
  // Where `npm run dev` proxies /api when not behind nginx (e.g. a local gateway).
  const proxyTarget = loadEnv(mode, process.cwd(), '').VITE_PROXY_TARGET ?? 'http://localhost:8000';
  return {
    plugins: [react(), tailwindcss()],
    resolve: {
      alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
    },
    server: {
      port: 5174,
      allowedHosts: true,
      hmr: { clientPort: 8443 },
      proxy: { '/api': { target: proxyTarget, changeOrigin: false, ws: true } },
    },
    build: {
      target: 'es2022',
      sourcemap: true,
      rollupOptions: {
        output: {
          manualChunks(id: string) {
            if (!id.includes('node_modules')) return undefined;
            if (/[\\/](react|react-dom|react-router|react-router-dom|scheduler)[\\/]/.test(id)) return 'react';
            if (/[\\/](zustand|axios)[\\/]/.test(id)) return 'data';
            return undefined;
          },
        },
      },
    },
  };
});
