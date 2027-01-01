export function finiteMetric(value: unknown): number | null {
  if (value === null || value === undefined || (typeof value === 'string' && value.trim() === '')) return null;
  const parsed = typeof value === 'number' ? value : Number(String(value).replace(/,/g, ''));
  return Number.isFinite(parsed) ? parsed : null;
}

export function formatMetric(value: unknown, suffix = ''): string {
  const metric = finiteMetric(value);
  return metric === null ? 'Unavailable' : `${metric}${suffix}`;
}

export function formatCurrencyMetric(value: unknown): string {
  const metric = finiteMetric(value);
  return metric === null ? 'Unavailable' : `₹${metric.toLocaleString('en-IN')}`;
}
