window.Views = window.Views || {};
window.Views.knowledge = {
  state: { kbs: [], bots: [], docs: {}, presets: {} },

  async render() {
    renderShell('知识库', '<div class="card">加载中...</div>', 'knowledge');
    try {
      const [kbs, bots, presets] = await Promise.all([
        api('/api/knowledge-bases'), api('/api/chatbots'), api('/api/rag-presets'),
      ]);
      Object.assign(this.state, { kbs, bots, presets });
      this.paint();
    } catch (e) { showToast(e.message || '加载失败', 'error'); }
  },

  paint() {
    const s = this.state;
    const body = `
      <div class="between mb-16"><div class="muted small">共 ${s.kbs.length} 个知识库</div><button class="btn btn-primary" onclick="Views.knowledge.create()">+ 创建知识库</button></div>
      ${s.kbs.length ? s.kbs.map(kb => `
        <div class="card mb-16">
          <div class="between"><div><div class="card-title">${esc(kb.name)}</div><div class="muted small">${esc(kb.description || '暂无描述')} · 范围 ${esc((kb.access_scope || {}).type || 'all')}</div></div>
            <div><button class="btn btn-outline btn-sm" onclick="Views.knowledge.viewDocs('${kb.id}')">文档</button> <button class="btn btn-outline btn-sm" onclick="Views.knowledge.debug('${kb.id}')">召回调试</button></div>
          </div>
          <div class="split-line"></div>
          <div class="flex gap-8">
            <input type="file" class="input" id="file_${kb.id}">
            <select class="select" id="preset_${kb.id}" style="width:160px">${Object.keys(s.presets).map(k => `<option value="${k}">${esc(s.presets[k].label)}</option>`).join('')}</select>
            <button class="btn btn-primary" onclick="Views.knowledge.importDoc('${kb.id}')">导入</button>
          </div>
          <div id="docs_${kb.id}" class="mt-16"></div>
        </div>`).join('') : '<div class="card empty">暂无知识库</div>'}`;
    renderShell('知识库', body, 'knowledge');
  },

  create() {
    showModal({
      title: '创建知识库',
      body: `<div class="form-item"><label class="form-label">名称</label><input class="input" id="kbName"></div>
             <div class="form-item"><label class="form-label">描述</label><textarea class="textarea" id="kbDesc"></textarea></div>
             <div class="form-item"><label class="form-label">访问范围</label><select class="select" id="kbScope"><option value="all">所有用户</option><option value="roles">按角色</option><option value="user_ids">按用户 ID</option></select></div>
             <div class="form-item"><label class="form-label">范围值（逗号分隔）</label><input class="input" id="kbScopeValues"></div>`,
      confirmText: '创建',
      onConfirm: async () => {
        const name = document.getElementById('kbName').value.trim();
        if (!name) throw new Error('请输入名称');
        const type = document.getElementById('kbScope').value;
        const values = document.getElementById('kbScopeValues').value.split(',').map(x => x.trim()).filter(Boolean);
        await api('/api/knowledge-bases', { method: 'POST', body: {
          name, description: document.getElementById('kbDesc').value,
          access_scope: { type, values },
        }});
        showToast('创建成功', 'success');
        this.render();
      },
    });
  },

  async importDoc(kbId) {
    const input = document.getElementById(`file_${kbId}`);
    if (!input.files || !input.files[0]) return showToast('请选择文件', 'error');
    const preset = document.getElementById(`preset_${kbId}`).value;
    const form = new FormData();
    form.append('file', input.files[0]);
    try {
      const response = await fetch(`/api/knowledge-bases/${kbId}/import?preset=${preset}`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${Store.token}` },
        body: form,
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || '导入失败');
      showToast(`导入完成：${data.chunks} 个分块`, 'success');
      this.viewDocs(kbId);
    } catch (e) { showToast(e.message || '导入失败', 'error'); }
  },

  async viewDocs(kbId) {
    try {
      const data = await api(`/api/rag-documents/${kbId}`);
      const box = document.getElementById(`docs_${kbId}`);
      if (!box) return;
      box.innerHTML = data.documents.length ? `
        <table class="table"><thead><tr><th>文档</th><th>状态</th><th>分块</th><th>预设</th><th></th></tr></thead><tbody>
        ${data.documents.map(d => `<tr><td>${esc(d.name)}</td><td>${esc(d.status)}</td><td>${d.chunk_count}</td><td>${esc(d.preset)}</td><td><button class="btn btn-outline btn-sm" onclick="Views.knowledge.reindex('${d.id}')">重建索引</button></td></tr>`).join('')}
        </tbody></table>` : '<div class="muted small">暂无文档</div>';
    } catch (e) { showToast(e.message || '加载文档失败', 'error'); }
  },

  reindex(docId) {
    showModal({
      title: '重建索引',
      body: `<div class="form-item"><label class="form-label">RAG 预设</label><select class="select" id="reindexPreset">${Object.keys(this.state.presets).map(k => `<option value="${k}">${esc(this.state.presets[k].label)}</option>`).join('')}</select></div>`,
      confirmText: '开始重建',
      onConfirm: async () => {
        await api(`/api/rag-documents/${docId}/reindex?preset=${document.getElementById('reindexPreset').value}`, { method: 'POST' });
        showToast('重建完成', 'success');
        this.render();
      },
    });
  },

  debug(kbId) {
    if (!this.state.bots.length) return showToast('请先创建 ChatBot', 'error');
    showModal({
      title: '召回调试',
      body: `<div class="form-item"><label class="form-label">ChatBot</label><select class="select" id="debugBot">${this.state.bots.map(b => `<option value="${b.id}">${esc(b.name)}</option>`).join('')}</select></div>
             <div class="form-item"><label class="form-label">测试问题</label><textarea class="textarea" id="debugMessage"></textarea></div>`,
      confirmText: '调试',
      onConfirm: async (mask) => {
        const result = await api('/api/rag/debug', { method: 'POST', body: {
          bot_id: document.getElementById('debugBot').value,
          message: document.getElementById('debugMessage').value,
          kb_id: kbId,
        }});
        mask.querySelector('.modal-body').innerHTML = `<div class="debug-box">${esc(JSON.stringify(result, null, 2))}</div>`;
        mask.querySelector('#modalConfirm').textContent = '关闭';
        mask.querySelector('#modalConfirm').onclick = () => closeModal();
      },
    });
  },
};
