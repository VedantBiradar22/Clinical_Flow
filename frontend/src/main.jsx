import React from 'react';
import { createRoot } from 'react-dom/client';
import App from './app/App.jsx';
import AppErrorBoundary from './components/layout/AppErrorBoundary.jsx';
import './styles/tokens.css';
import './styles/global.css';
import './styles/components.css';
import './styles/landing.css';
import './styles/dashboard.css';
import './styles/auth.css';
import './styles/patient.css';
import './styles/doctor.css';
import './styles/admin.css';
import './styles/receptionist.css';
import './styles/multiclinic.css';

createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <AppErrorBoundary><App /></AppErrorBoundary>
  </React.StrictMode>,
);
