/** Centralized frontend configuration for WeLoveIPO (zero scattered URLs or topics). */

export const APP_NAME = 'WeLoveIPO';
export const APP_TAGLINE = 'Choose smarter. Invest better.';

export const RAW_GITHUB_BASE =
  'https://raw.githubusercontent.com/dineshmahanti-tech/ipo-desk-cli/main/docs';
export const PAGES_FALLBACK_BASE = 'https://dineshmahanti-tech.github.io/ipo-desk-cli';

export const NTFY_TOPIC = 'weloveipo-alerts';
export const NTFY_URL = `https://ntfy.sh/${NTFY_TOPIC}`;
export const DEFAULT_WORKER_URL = 'https://ipo-desk-cron-dispatcher.dineshmahantiworks.workers.dev';

export const SUPPORTED_SCHEMA_MAJOR = '2';

export const DP_CHARGES_RS = 40;
export const STCG_TAX_RATE = 0.2;

export function getCustomDataBaseUrl(): string {
  return String(import.meta.env.VITE_DATA_BASE_URL || '').replace(/\/+$/, '');
}

export function getRefreshWorkerUrl(): string {
  return String(import.meta.env.VITE_REFRESH_WORKER_URL || DEFAULT_WORKER_URL).replace(/\/+$/, '');
}

export const REGISTRARS = [
  { label: 'KFinTech', url: 'https://kosmic.kfintech.com/ipostatus/' },
  { label: 'MUFG / Link Intime', url: 'https://in.mpms.mufg.com/Initial_Offer/public-issues.html' },
  { label: 'Bigshare', url: 'https://www.bigshareonline.com/ipo_allotment.html' },
  { label: 'Skyline', url: 'https://www.skylinerta.com/ipo.php' },
  { label: 'Maashitla', url: 'https://maashitla.com/allotment-status/public-issues' }
] as const;
