/** Centralized frontend configuration for WeLoveIPO (zero scattered URLs or topics). */
import publicUrls from '../../../config/public_urls.json';

export const APP_NAME = 'WeLoveIPO';
export const APP_TAGLINE = 'Choose smarter. Invest better.';

export const APP_ORIGIN = publicUrls.app_origin;
export const RAW_GITHUB_BASE =
  `https://raw.githubusercontent.com/${publicUrls.github_owner}/${publicUrls.github_repo}/${publicUrls.github_ref}/docs`;
export const PAGES_FALLBACK_BASE = `https://${publicUrls.github_owner}.github.io/${publicUrls.github_repo}`;

export const TELEGRAM_CHANNEL = publicUrls.telegram_channel;
export const TELEGRAM_URL = publicUrls.telegram_url;
export const DEFAULT_WORKER_URL = publicUrls.worker_url;

export const SUPPORTED_SCHEMA_MAJOR = '2';

export const DP_CHARGES_RS = 40;
export const STCG_TAX_RATE = 0.2;

export function getCustomDataBaseUrl(): string {
  return String(import.meta.env.VITE_DATA_BASE_URL || '').replace(/\/+$/, '');
}

export function getRefreshWorkerUrl(): string {
  return String(import.meta.env.VITE_REFRESH_WORKER_URL || DEFAULT_WORKER_URL).replace(/\/+$/, '');
}

export function getAskWorkerUrl(): string {
  return String(import.meta.env.VITE_ASK_WORKER_URL || import.meta.env.VITE_REFRESH_WORKER_URL || '').trim().replace(/\/+$/, '');
}

export const REGISTRARS = publicUrls.registrars;
