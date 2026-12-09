const BASE = import.meta.env.VITE_API_BASE_URL || '';

function readableError(payload, status) {
  const detail = payload?.detail ?? payload?.message;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) return detail.map(item => `${item.loc?.join('.') || 'Field'}: ${item.msg}`).join('; ');
  return `Request failed (HTTP ${status})`;
}

export async function api(path, { token, method = 'GET', json, form, signal } = {}) {
  const headers = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  if (json !== undefined) headers['Content-Type'] = 'application/json';
  let response;
  try {
    response = await fetch(`${BASE}${path}`, {
      method, headers, signal,
      body: form ?? (json !== undefined ? JSON.stringify(json) : undefined),
    });
  } catch (error) {
    if (error.name === 'AbortError') throw error;
    throw new Error('Could not reach the API gateway. Check that the backend is running.');
  }
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(readableError(payload, response.status));
    error.status = response.status;
    throw error;
  }
  return payload;
}

function downloadBlob(blob, filename) {
  const href = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = href;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  setTimeout(() => URL.revokeObjectURL(href), 1000);
}

export function downloadJSON(payload, filename) {
  downloadBlob(new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' }), filename);
}

export async function downloadResearchRecording(id, filename, token) {
  const response = await fetch(`${BASE}/api/v1/research/recordings/${encodeURIComponent(id)}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!response.ok) throw new Error(readableError(await response.json().catch(() => ({})), response.status));
  downloadBlob(await response.blob(), filename);
}

export async function fetchRecording(id, token, signal) {
  const response = await fetch(`${BASE}/api/v1/reports/${encodeURIComponent(id)}/recording`, {
    headers: { Authorization: `Bearer ${token}` },
    signal,
  });
  if (!response.ok) throw new Error(readableError(await response.json().catch(() => ({})), response.status));
  return response.blob();
}

export const fmtDate = value => value ? new Date(value).toLocaleString(undefined, { year: 'numeric', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' }) : '—';
export const fmtScore = value => typeof value === 'number' && Number.isFinite(value) ? Math.round(value).toString() : '—';
export const fmtDetailScore = value => typeof value === 'number' && Number.isFinite(value) ? value.toFixed(1) : '—';
