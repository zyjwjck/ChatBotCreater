window.Auth = {
  showLogin() {
    document.getElementById('appRoot').innerHTML = `
      <div class="login-page">
        <div class="login-card">
          <div class="login-logo">C</div>
          <div class="login-title">ChatBotCreater</div>
          <div class="login-subtitle">无需编程，创建属于你的智能对话机器人</div>
          <div id="loginForm">
            <div class="form-item"><input class="input" id="loginEmail" placeholder="邮箱"></div>
            <div class="form-item"><input class="input" type="password" id="loginPassword" placeholder="密码"></div>
            <button class="btn btn-primary btn-lg full" onclick="Auth.login()">登录</button>
          </div>
          <div id="registerForm" class="hidden">
            <div class="form-item"><input class="input" id="regEmail" placeholder="邮箱"></div>
            <div class="form-item"><input class="input" type="password" id="regPassword" placeholder="密码"></div>
            <div class="form-item"><input class="input" id="regInvite" placeholder="邀请码（可选）"></div>
            <button class="btn btn-primary btn-lg full" onclick="Auth.register()">注册</button>
          </div>
          <div class="center mt-16 small muted" id="authSwitch" style="cursor:pointer" onclick="Auth.toggle()">没有账号？注册</div>
        </div>
      </div>`;
  },

  toggle() {
    const l = document.getElementById('loginForm');
    const r = document.getElementById('registerForm');
    const s = document.getElementById('authSwitch');
    if (l.classList.contains('hidden')) {
      l.classList.remove('hidden'); r.classList.add('hidden'); s.textContent = '没有账号？注册';
    } else {
      l.classList.add('hidden'); r.classList.remove('hidden'); s.textContent = '已有账号？登录';
    }
  },

  async login() {
    try {
      const data = await api('/api/auth/login', {
        method: 'POST',
        body: { email: document.getElementById('loginEmail').value, password: document.getElementById('loginPassword').value },
      });
      Store.setToken(data.token); Store.setUser(data);
      this.showApp();
    } catch (e) { showToast(e.message || '登录失败', 'error'); }
  },

  async register() {
    try {
      const payload = {
        email: document.getElementById('regEmail').value,
        password: document.getElementById('regPassword').value,
      };
      const invite = document.getElementById('regInvite').value.trim();
      if (invite) payload.invite_token = invite;
      const data = await api('/api/auth/register', { method: 'POST', body: payload });
      Store.setToken(data.token); Store.setUser(data);
      this.showApp();
      showToast('注册成功', 'success');
    } catch (e) { showToast(e.message || '注册失败', 'error'); }
  },

  showApp() {
    Router.go('/dashboard');
    Router.dispatch();
  },

  logout() {
    Store.clearToken(); Store.clearUser();
    this.showLogin();
  },
};
