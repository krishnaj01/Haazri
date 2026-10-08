import '@/index.css';

import React from 'react';
import ReactDOM from 'react-dom/client';

import App from '@/App';
import { LoadingProvider, ToastProvider } from '@/store';

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <LoadingProvider>
      <ToastProvider>
        <App />
      </ToastProvider>
    </LoadingProvider>
  </React.StrictMode>,
);
