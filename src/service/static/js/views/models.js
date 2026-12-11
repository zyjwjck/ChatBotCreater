window.Views = window.Views || {};
window.Views.models = {
  async render() {
    renderShell('模型管理', '<div class="card">加载中...</div>', 'models');
    try {
      const models = await api('/api/models');
      const body = `
        <div class="between mb-16"><div class="muted small">共 ${models.length} 个模型</div><button class="btn btn-primary" onclick="Views.models.create()">+ 添加模型</button></div>
        <div class="card" style="padding:0"><table class="table"><thead><tr><th>名称</th><th>模型</th><th>Base URL</th><th></th></tr></thead><tbody>
        ${models.map(m => `<tr><td>${esc(m.name)}</td><td>${esc(m.model_name)}</td><td>${esc(m.base_url)}</td><td><button class="btn btn-danger btn-sm" onclick="Views.models.remove('${m.id}')">删除</button></td></tr>`).join('')}
        </tbody></table></div>`;
      renderShell('模型管理', body, 'models');
    } catch (e) { showToast(e.message || '加载失败', 'error'); }
  },

  create() {
    showModal({
      title: '添加大模型',
      body: `<div class="form-item"><label class="form-label">名称</label><input class="input" id="modelName"></div>
             <div class="form-item"><label class="form-label">Base URL</label><input class="input" id="modelBase" placeholder="https://api.example.com/v1"></div>
             <div class="form-item"><label class="form-label">模型名</label><input class="input" id="modelNameValue" placeholder="qwen-plus"></div>
             <div class="form-item"><label class="form-label">API Key</label><input class="input" type="password" id="modelKey"></div>`,
      confirmText: '添加',
      onConfirm: async () => {
        await api('/api/models', { method: 'POST', body: {
          name: document.getElementById('modelName').value,
          base_url: document.getElementById('modelBase').value,
          model_name: document.getElementById('modelNameValue').value,
          api_key: document.getElementById('modelKey').value,
        }});
        showToast('模型已添加', 'success');
        this.render();
      },
    });
  },

  remove(id) {
    showModal({
      title: '删除模型', body: '<div>确认删除该模型？</div>', danger: true, confirmText: '删除',
      onConfirm: async () => {
        await api(`/api/models/${id}`, { method: 'DELETE' });
        showToast('已删除', 'success');
        this.render();
      },
    });
  },
};
