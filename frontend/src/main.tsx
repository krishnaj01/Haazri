import '@/index.css';

import React from 'react';
import ReactDOM from 'react-dom/client';

import App from '@/App';
import { loadRuntimeConfig } from '@/config/runtime';
import { LoadingProvider, ToastProvider } from '@/store';

// Thresholds and window lengths come from the backend's config file (GET /api/v1/config).
await loadRuntimeConfig();

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <LoadingProvider>
      <ToastProvider>
        <App />
      </ToastProvider>
    </LoadingProvider>
  </React.StrictMode>,
);
