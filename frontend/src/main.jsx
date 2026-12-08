import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import './index.css';
import App from './App.jsx';

// Conditionally polyfill Popover API only when native support is missing
if (!Object.hasOwn(HTMLElement.prototype, 'popover')) {
  // Graceful CSS fallback already defined in index.css
}

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <App />
  </StrictMode>
);
