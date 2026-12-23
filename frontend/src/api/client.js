const API_BASE = '/api';

async function fetchJson(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    credentials: 'same-origin',
    ...options,
  });
  if (!res.ok) {
    if (res.status === 401 && !path.startsWith('/auth/')) {
      window.dispatchEvent(new Event('gpi:unauthorized'));
    }
    const body = await res.json().catch(() => null);
    throw new Error(body?.detail || `API request failed (${res.status}).`);
  }
  if (res.status === 204) return null;
  return res.json();
}

export const api = {
  getAuthSession: () => fetchJson('/auth/session'),
  login: (email, password) =>
    fetchJson('/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password }),
    }),
  logout: () => fetchJson('/auth/logout', { method: 'POST' }),
  getHealth: () => fetchJson('/health'),
  getOverview: () => fetchJson('/overview'),
  getCoefficients: () => fetchJson('/coefficients'),
  getSites: (region = 'ALL') =>
    fetchJson(`/sites?region=${encodeURIComponent(region)}`),
  getRanking: (budget = 40, region = 'ALL') =>
    fetchJson(`/ranking?budget=${encodeURIComponent(budget)}&region=${encodeURIComponent(region)}`),
  getSiteDetail: (siteId) => fetchJson(`/sites/${encodeURIComponent(siteId)}`),
  getTrajectories: ({ region = 'ALL', status = 'ALL', limit = 120 } = {}) =>
    fetchJson(
      `/trajectories?region=${encodeURIComponent(region)}&status=${encodeURIComponent(status)}&limit=${limit}`
    ),
};
