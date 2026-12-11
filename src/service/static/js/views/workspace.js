window.Views = window.Views || {};
window.Views.workspace = {
  async render() {
    renderShell('成员与权限', '<div class="card">加载中...</div>', 'workspace');
    try {
      const [members, audits, queue] = await Promise.all([
        api('/api/workspace/members'), api('/api/audit-logs'), api('/api/handoff/queue'),
      ]);
      const body = `
        <div class="card mb-16">
          <div class="between"><div class="card-title">成员</div><button class="btn btn-primary" onclick="Views.workspace.invite()">+ 邀请成员</button></div>
          <table class="table"><thead><tr><th>邮箱</th><th>角色</th><th></th></tr></thead><tbody>
          ${members.map(m => `<tr><td>${esc(m.email)}</td><td>${esc(m.role)}</td><td><select class="select" style="width:120px" onchange="Views.workspace.changeRole('${m.id}', this.value)"><option value="owner" ${m.role === 'owner' ? 'selected' : ''}>Owner</option><option value="admin" ${m.role === 'admin' ? 'selected' : ''}>Admin</option><option value="member" ${m.role === 'member' ? 'selected' : ''}>Member</option></select></td></tr>`).join('')}
          </tbody></table>
        </div>
        <div class="card mb-16">
          <div class="card-title">人工介入队列</div>
          ${queue.length ? `<table class="table"><thead><tr><th>会话</th><th>状态</th><th>等待</th><th></th></tr></thead><tbody>
          ${queue.map(q => `<tr><td>${esc(q.user_id)} / ${esc(q.session_id)}</td><td>${esc(q.status)}</td><td>${q.estimated_wait_seconds}s</td><td><button class="btn btn-outline btn-sm" onclick="Views.workspace.take('${q.id}')">接管</button> <button class="btn btn-ghost btn-sm" onclick="Views.workspace.resolve('${q.id}')">完成</button></td></tr>`).join('')}
          </tbody></table>` : '<div class="muted small">暂无排队会话</div>'}
        </div>
        <div class="card">
          <div class="card-title">操作审计</div>
          <table class="table"><thead><tr><th>时间</th><th>操作</th><th>资源</th><th>详情</th></tr></thead><tbody>
          ${audits.map(a => `<tr><td>${esc(a.created_at)}</td><td>${esc(a.action)}</td><td>${esc(a.resource_type)}</td><td>${esc(JSON.stringify(a.detail || {}))}</td></tr>`).join('')}
          </tbody></table>
        </div>`;
      renderShell('成员与权限', body, 'workspace');
    } catch (e) { showToast(e.message || '加载失败', 'error'); }
  },

  invite() {
    showModal({
      title: '邀请成员',
      body: `<div class="form-item"><label class="form-label">邮箱</label><input class="input" id="inviteEmail"></div>
             <div class="form-item"><label class="form-label">角色</label><select class="select" id="inviteRole"><option value="member">Member</option><option value="admin">Admin</option><option value="owner">Owner</option></select></div>`,
      confirmText: '生成邀请码',
      onConfirm: async (mask) => {
        const result = await api('/api/workspace/invite', { method: 'POST', body: {
          email: document.getElementById('inviteEmail').value,
          role: document.getElementById('inviteRole').value,
        }});
        mask.querySelector('.modal-body').innerHTML = `<div class="preset-card code">${esc(result.invite_token)}</div><div class="muted small mt-8">把邀请码发给成员，注册时填入即可加入当前工作空间。</div>`;
        mask.querySelector('#modalConfirm').textContent = '复制并关闭';
        mask.querySelector('#modalConfirm').onclick = () => {
          navigator.clipboard.writeText(result.invite_token);
          closeModal();
        };
      },
    });
  },

  async take(id) {
    try {
      await api(`/api/handoff/${id}/take`, { method: 'POST' });
      showToast('已接管会话', 'success');
      this.render();
    } catch (e) { showToast(e.message || '接管失败', 'error'); }
  },

  async resolve(id) {
    try {
      await api(`/api/handoff/${id}/resolve`, { method: 'POST' });
      showToast('会话已完成', 'success');
      this.render();
    } catch (e) { showToast(e.message || '完成失败', 'error'); }
  },

  async changeRole(userId, role) {
    try {
      await api(`/api/workspace/members/${userId}/role`, { method: 'PUT', body: { role } });
      showToast('角色已更新', 'success');
    } catch (e) {
      showToast(e.message || '更新失败', 'error');
      this.render();
    }
  },
};
