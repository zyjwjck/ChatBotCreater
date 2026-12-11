window.esc = function (value) {
  return String(value == null ? '' : value)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
};

window.api = async function (path, options = {}) {
  const headers = { 'Content-Type': 'application/json', ...(options.headers || {}) };
  if (window.Store && window.Store.token) headers.Authorization = `Bearer ${window.Store.token}`;
  const response = await fetch(path, {
    ...options,
    headers,
    body: options.body && typeof options.body !== 'string' ? JSON.stringify(options.body) : options.body,
  });
  if (response.status === 401 && !path.startsWith('/api/auth/')) {
    window.Store.clearToken();
    window.Store.clearUser();
    if (window.Auth) window.Auth.showLogin();
    throw new Error('Unauthorized');
  }
  const text = await response.text();
  let data = null;
  try { data = text ? JSON.parse(text) : null; } catch (e) { data = text; }
  if (!response.ok) {
    const detail = data && data.detail ? data.detail : (typeof data === 'string' ? data : response.statusText);
    const error = new Error(detail);
    error.status = response.status;
    throw error;
  }
  return data;
};

window.apiDownload = async function (path, filename) {
  const response = await fetch(path, {
    headers: { Authorization: `Bearer ${window.Store.token}` },
  });
  if (!response.ok) throw new Error('Export failed');
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename || 'export.csv';
  a.click();
  URL.revokeObjectURL(url);
};
