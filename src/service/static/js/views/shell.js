window.renderShell = function (title, bodyHtml, active = '') {
  const user = Store.user || {};
  const nav = [
    ['dashboard', '仪表盘', '/dashboard'],
    ['apps', '我的 ChatBot', '/apps'],
    ['knowledge', '知识库', '/knowledge'],
    ['models', '模型管理', '/models'],
    ['analytics', '统计分析', '/analytics'],
    ['workspace', '成员与权限', '/workspace'],
  ];
  const navHtml = nav.map(([key, label, path]) =>
    `<div class="nav-item ${active === key ? 'active' : ''}" onclick="navigate('${path}')">${label}</div>`
  ).join('');
  document.getElementById('appRoot').innerHTML = `
    <div class="shell">
      <aside class="sidebar">
        <div class="sidebar-logo">ChatBotCreater</div>
        <nav class="sidebar-nav">${navHtml}</nav>
        <div class="sidebar-user">
          <div>${esc(user.email || '已登录')}</div>
          <div class="muted small">${esc(user.role || 'owner')}</div>
          <button class="btn btn-outline btn-sm full mt-8" onclick="Auth.logout()">退出登录</button>
        </div>
      </aside>
      <main class="main">
        <header class="topbar">
          <div class="topbar-title">${esc(title)}</div>
          <div class="small muted">ChatBotCreater Console</div>
        </header>
        <div class="content"><div class="content narrow">${bodyHtml}</div></div>
      </main>
    </div>`;
};
