/**
 * PRISM Central API Client
 * Provides unified, typed fetch requests with error handling to live endpoints.
 */

const BASE_URL = import.meta.env.VITE_API_URL || '';

async function fetchJson(endpoint, options = {}) {
  const url = `${BASE_URL}${endpoint}`;
  try {
    const res = await fetch(url, {
      ...options,
      headers: {
        'Content-Type': 'application/json',
        ...options.headers,
      },
    });

    if (!res.ok) {
      let detail = `HTTP ${res.status}: ${res.statusText}`;
      try {
        const errorData = await res.json();
        if (errorData.detail) detail = errorData.detail;
      } catch (_) {}
      throw new Error(detail);
    }

    return await res.json();
  } catch (err) {
    console.error(`API Error on ${endpoint}:`, err);
    throw err;
  }
}

export const api = {
  // System
  getHealth: () => fetchJson('/health'),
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
};
