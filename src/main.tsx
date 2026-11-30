import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import App from './App';
import CvPage from './Cv';
import './styles.css';

const isCv = window.location.pathname.replace(/\/+$/, '') === '/cv';

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    {isCv ? <CvPage /> : <App />}
  </StrictMode>,
);
