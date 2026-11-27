/**
 * API client for SentimentPulse backend.
 * Reads VITE_API_BASE_URL in production; defaults to relative /api (proxied in Vite dev).
 */

const RAW_BASE = (import.meta.env.VITE_API_BASE_URL || '').trim().replace(/\/+$/, '');
const API_BASE = RAW_BASE ? `${RAW_BASE}/api` : '/api';
const SESSION_STORAGE_KEY = 'sp_session_id';

function getSessionId() {
  try {
    return window.sessionStorage.getItem(SESSION_STORAGE_KEY) || '';
  } catch {
    return '';
  }
}

function setSessionId(sid) {
  try {
    if (sid) window.sessionStorage.setItem(SESSION_STORAGE_KEY, sid);
    else window.sessionStorage.removeItem(SESSION_STORAGE_KEY);
  } catch {
    // Ignore storage errors in restricted contexts
  }
}

export class ApiError extends Error {
  constructor(message, status, details = null) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.details = details;
  }
}

async function request(path, options = {}) {
  const controller = new AbortController();
  const timeoutMs = options.timeoutMs ?? 60000;
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  const headers = { ...(options.headers || {}) };
  if (!(options.body instanceof FormData) && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json';
  }
  const sid = getSessionId();
  if (sid) {
    headers['X-Session-Id'] = sid;
  }

  try {
    const res = await fetch(`${API_BASE}${path}`, {
      ...options,
      headers,
      credentials: 'include',
      signal: options.signal || controller.signal,
    });

    let payload = null;
    const contentType = res.headers.get('content-type') || '';
    if (contentType.includes('application/json')) {
      payload = await res.json();
    } else {
      payload = await res.text();
    }

    if (!res.ok) {
      const msg =
        (payload && typeof payload === 'object' && (payload.detail || payload.message)) ||
        (typeof payload === 'string' && payload) ||
        `Request failed with status ${res.status}`;
      throw new ApiError(msg, res.status, payload);
    }

    if (payload && typeof payload === 'object' && payload.session_id) {
      setSessionId(payload.session_id);
    }

    return payload;
  } catch (err) {
    if (err instanceof ApiError) throw err;
    if (err.name === 'AbortError') {
      throw new ApiError('Request timed out waiting for the backend server.', 504);
    }
    throw new ApiError('Unable to reach the backend server. Check that the API is running.', 0);
  } finally {
    clearTimeout(timer);
  }
}

function buildQuery(params = {}) {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '' && value !== 'All') {
      qs.set(key, String(value));
    }
  });
  const encoded = qs.toString();
  return encoded ? `?${encoded}` : '';
}

export const api = {
  getHealth: () => request('/health', { timeoutMs: 8000 }),
  getStatus: () => request('/status', { timeoutMs: 8000 }),
  getConfig: () => request('/config', { timeoutMs: 8000 }),
  updateCredentials: (payload) =>
    request('/config/credentials', {
      method: 'POST',
      body: JSON.stringify(payload),
      timeoutMs: 10000,
    }),
  clearCredentials: (provider) =>
    request(`/config/credentials${provider ? `?provider=${encodeURIComponent(provider)}` : ''}`, {
      method: 'DELETE',
      timeoutMs: 10000,
    }),
  fetchModels: (payload) =>
    request('/config/models', {
      method: 'POST',
      body: JSON.stringify(payload),
      timeoutMs: 25000,
    }),

  analyzeSingle: (payload) =>
    request('/analyze/single', {
      method: 'POST',
      body: JSON.stringify(payload),
      timeoutMs: 90000,
    }),

  analyzeBatch: (payload) =>
    request('/analyze/batch', {
      method: 'POST',
      body: JSON.stringify(payload),
      timeoutMs: 120000,
    }),

  previewCsv: (formData) =>
    request('/analyze/csv/preview', {
      method: 'POST',
      body: formData,
      timeoutMs: 30000,
    }),

  analyzeCsv: (formData) =>
    request('/analyze/csv', {
      method: 'POST',
      body: formData,
      timeoutMs: 180000,
    }),

  retryReview: (reviewId) =>
    request(`/analyze/retry/${encodeURIComponent(reviewId)}`, {
      method: 'POST',
      timeoutMs: 60000,
    }),

  listReviews: (params) => request(`/reviews${buildQuery(params)}`),
  getReview: (reviewId) => request(`/reviews/${encodeURIComponent(reviewId)}`),
  deleteReview: (reviewId) =>
    request(`/reviews/${encodeURIComponent(reviewId)}`, { method: 'DELETE' }),
  listProducts: () => request('/products'),
  listBatches: (params) => request(`/batches${buildQuery(params)}`),

  getAnalyticsSummary: (params) => request(`/analytics/summary${buildQuery(params)}`),
  getAnalyticsTrends: (params) => request(`/analytics/trends${buildQuery(params)}`),
  getAnalyticsProducts: (params) => request(`/analytics/products${buildQuery(params)}`),
  getAnalyticsAspects: (params) => request(`/analytics/aspects${buildQuery(params)}`),
};
