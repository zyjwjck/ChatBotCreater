window.Router = {
  parse() {
    const raw = location.hash.replace(/^#\/?/, '');
    const parts = raw.split('/').filter(Boolean);
    if (!parts.length) return { name: 'dashboard' };
    if (parts[0] === 'apps' && parts[2] === 'config') return { name: 'editor', id: parts[1] };
    if (parts[0] === 'apps' && parts[2] === 'publish') return { name: 'publish', id: parts[1] };
    if (parts[0] === 'apps' && parts[2] === 'analytics') return { name: 'appAnalytics', id: parts[1] };
    return { name: parts[0], id: parts[1] || null };
  },
  go(path) {
    location.hash = path.startsWith('#') ? path : `#${path}`;
  },
  async dispatch() {
    const route = window.Router.parse();
    const views = window.Views || {};
    if (route.name === 'dashboard') return views.dashboard && views.dashboard.render();
    if (route.name === 'apps') return views.apps && views.apps.render();
    if (route.name === 'editor') return views.editor && views.editor.render(route.id);
    if (route.name === 'publish') return views.publish && views.publish.render(route.id);
    if (route.name === 'appAnalytics') return views.analytics && views.analytics.render(route.id);
    if (route.name === 'analytics') return views.analytics && views.analytics.render();
    if (route.name === 'knowledge') return views.knowledge && views.knowledge.render();
    if (route.name === 'models') return views.models && views.models.render();
    if (route.name === 'workspace') return views.workspace && views.workspace.render();
    return views.dashboard && views.dashboard.render();
  },
};

window.navigate = function (path) { window.Router.go(path); };

window.addEventListener('hashchange', () => {
  if (!window.Store.token) return;
  window.Router.dispatch().catch(e => showToast(e.message || '页面加载失败', 'error'));
});
