import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import App from './App.jsx';
import './styles.css';

// Light by default; dark only when chosen in Settings (kept in this browser).
try { document.documentElement.classList.toggle('dark', localStorage.getItem('quorum-theme') === 'dark'); } catch { /* storage off: stay light */ }

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
