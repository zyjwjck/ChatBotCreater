window.Views = window.Views || {};

function boot() {
  if (!window.Store.token) {
    window.Auth.showLogin();
    return;
  }
  window.Auth.showApp();
}

document.addEventListener('DOMContentLoaded', boot);
