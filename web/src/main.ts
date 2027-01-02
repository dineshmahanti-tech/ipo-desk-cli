/** Mount the Svelte application and register the production service worker after page load. */
import { mount } from 'svelte';
import './app.css';
import App from './App.svelte';
import { debugLog, safeErrorSummary } from './utils/debugLog';

/** Root mount for the browser-only single-page application. */
const app = mount(App, {
  target: document.getElementById('app')!,
});

export default app;

if ('serviceWorker' in navigator && import.meta.env.PROD) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js')
      .then(() => debugLog.debug('pwa.service_worker_registered'))
      .catch((error: unknown) => {
        debugLog.warn('pwa.service_worker_registration_failed', { summary: safeErrorSummary(error) });
      });
  });
}
