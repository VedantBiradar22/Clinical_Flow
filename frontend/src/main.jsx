import React from 'react';
import { createRoot } from 'react-dom/client';
import App from './app/App.jsx';
import AppErrorBoundary from './components/layout/AppErrorBoundary.jsx';
import './styles/tokens.css';
import './styles/global.css';
import './styles/components.css';

createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <AppErrorBoundary><App /></AppErrorBoundary>
  </React.StrictMode>,
);
