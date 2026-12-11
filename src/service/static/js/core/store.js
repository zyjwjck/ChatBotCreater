window.Store = {
  get token() { return localStorage.getItem('token') || ''; },
  setToken(token) { localStorage.setItem('token', token); },
  clearToken() { localStorage.removeItem('token'); },
  get user() {
    try { return JSON.parse(localStorage.getItem('user') || 'null'); }
    catch (e) { return null; }
  },
  setUser(user) { localStorage.setItem('user', JSON.stringify(user || {})); },
  clearUser() { localStorage.removeItem('user'); },
};
