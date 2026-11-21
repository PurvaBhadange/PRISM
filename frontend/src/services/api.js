/**
 * PRISM Central API Client
 * Provides unified, typed fetch requests with error handling, session cookies, CSRF protection, and 401 handling.
 */

const BASE_URL = import.meta.env.VITE_API_URL || '';

let inMemoryCsrfToken = '';

export function setCsrfToken(token) {
  inMemoryCsrfToken = token || '';
}

export function getCsrfToken() {
  return inMemoryCsrfToken;
}

async function fetchJson(endpoint, options = {}) {
  const url = `${BASE_URL}${endpoint}`;
  const method = (options.method || 'GET').toUpperCase();
  const headers = {
    'Content-Type': 'application/json',
    ...options.headers,
  };

  // Attach in-memory CSRF token to state-mutating requests
  if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(method) && inMemoryCsrfToken) {
    headers['X-CSRF-Token'] = inMemoryCsrfToken;
  }

  try {
    const res = await fetch(url, {
      ...options,
      credentials: 'same-origin',
      headers,
    });

    if (res.status === 401 && !endpoint.startsWith('/api/auth/login')) {
      // Session expired or unauthenticated
      if (typeof window !== 'undefined' && !window.location.pathname.startsWith('/login')) {
        window.location.href = '/login?expired=1';
      }
    }

    if (!res.ok) {
      let detail = `HTTP ${res.status}: ${res.statusText}`;
      try {
        const errorData = await res.json();
        if (errorData.detail) detail = errorData.detail;
      } catch (_) {}
      const error = new Error(detail);
      error.status = res.status;
      throw error;
    }

    return await res.json();
  } catch (err) {
    console.error(`API Error on ${endpoint}:`, err);
    throw err;
  }
}

export const api = {
  // Auth & Admin
  login: (credentials) => fetchJson('/api/auth/login', {
    method: 'POST',
    body: JSON.stringify(credentials),
  }),
  logout: () => fetchJson('/api/auth/logout', { method: 'POST' }),
  getMe: () => fetchJson('/api/auth/me'),
  changePassword: (data) => fetchJson('/api/auth/change-password', {
    method: 'POST',
    body: JSON.stringify(data),
  }),
  getUsers: () => fetchJson('/api/admin/users'),
  createUser: (data) => fetchJson('/api/admin/users', {
    method: 'POST',
    body: JSON.stringify(data),
  }),
  updateUser: (id, data) => fetchJson(`/api/admin/users/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(data),
  }),

  // System
  getHealth: () => fetchJson('/health'),
  getApiHealth: () => fetchJson('/api/health'),
  getSummary: () => fetchJson('/api/summary'),
  getModelCard: () => fetchJson('/api/model-card'),

  // Alerts
  getAlerts: (params = {}) => {
    const qs = new URLSearchParams();
    if (params.tier) qs.set('tier', params.tier);
    if (params.recurrence) qs.set('recurrence', params.recurrence);
    if (params.partition) qs.set('partition', params.partition);
    if (params.min_score) qs.set('min_score', params.min_score);
    if (params.severity) qs.set('severity', params.severity);
    if (params.page) qs.set('page', params.page);
    if (params.page_size) qs.set('page_size', params.page_size);
    return fetchJson(`/api/alerts?${qs.toString()}`);
  },
  getAlert: (id) => fetchJson(`/api/alerts/${id}`),
  getAlertExplanation: (id) => fetchJson(`/api/alerts/${id}/explanation`),
  getAlertNarrative: (id) => fetchJson(`/api/alerts/${id}/narrative`),
  postAlertDecision: (id, data) => fetchJson(`/api/alerts/${id}/decision`, {
    method: 'POST',
    body: JSON.stringify(data),
  }),

  // Incidents
  getIncidents: (params = {}) => {
    const qs = new URLSearchParams();
    if (params.severity) qs.set('severity', params.severity);
    if (params.pattern) qs.set('pattern', params.pattern);
    if (params.partition) qs.set('partition', params.partition);
    if (params.out_of_sample_only !== undefined) qs.set('out_of_sample_only', params.out_of_sample_only);
    if (params.page) qs.set('page', params.page);
    if (params.page_size) qs.set('page_size', params.page_size);
    return fetchJson(`/api/incidents?${qs.toString()}`);
  },
  getIncident: (id) => fetchJson(`/api/incidents/${id}`),
  getIncidentNarrative: (id) => fetchJson(`/api/incidents/${id}/narrative`),
  postIncidentDecision: (id, data) => fetchJson(`/api/incidents/${id}/decision`, {
    method: 'POST',
    body: JSON.stringify(data),
  }),

  // Accounts & Graph
  getAccount: (id) => fetchJson(`/api/accounts/${id}`),
  getAccountGraph: (id, hops = 1, maxNodes = 100) =>
    fetchJson(`/api/accounts/${id}/graph?hops=${hops}&max_nodes=${maxNodes}`),

  // Audit
  getAuditLogs: (params = {}) => {
    const qs = new URLSearchParams();
    if (params.alert_id) qs.set('alert_id', params.alert_id);
    if (params.incident_id) qs.set('incident_id', params.incident_id);
    return fetchJson(`/api/audit/logs?${qs.toString()}`);
  },
  verifyAuditChain: () => fetchJson('/api/audit/verify'),

  // Stage 4: Grounded Investigation Assistant
  getAlertEvidencePack: (id) => fetchJson(`/api/alerts/${id}/evidence-pack`),
  getIncidentEvidencePack: (id) => fetchJson(`/api/incidents/${id}/evidence-pack`),
  askAssistantAlert: (id, question) => fetchJson(`/api/alerts/${id}/assistant/explain`, {
    method: 'POST',
    body: JSON.stringify({ mode: 'template', user_notes: question || '' }),
  }),
  askAssistantSAR: (id, question) => fetchJson(`/api/incidents/${id}/assistant/sar-draft`, {
    method: 'POST',
    body: JSON.stringify({ mode: 'template', user_notes: question || '' }),
  }),
  explainAlert: (id, data = {}) => fetchJson(`/api/alerts/${id}/assistant/explain`, {
    method: 'POST',
    body: JSON.stringify(data),
  }),
  draftIncidentSAR: (id, data = {}) => fetchJson(`/api/incidents/${id}/assistant/sar-draft`, {
    method: 'POST',
    body: JSON.stringify(data),
  }),
  markAlertReviewed: (id, data = {}) => fetchJson(`/api/alerts/${id}/assistant/mark-reviewed`, {
    method: 'POST',
    body: JSON.stringify(data),
  }),
  markIncidentReviewed: (id, data = {}) => fetchJson(`/api/incidents/${id}/assistant/mark-reviewed`, {
    method: 'POST',
    body: JSON.stringify(data),
  }),
};
