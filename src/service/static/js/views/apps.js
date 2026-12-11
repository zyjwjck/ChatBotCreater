window.Views = window.Views || {};
window.Views.apps = {
  async render() {
    renderShell('我的 ChatBot', '<div class="card">加载中...</div>', 'apps');
    try {
      const bots = await api('/api/chatbots');
      const body = `
        <div class="between mb-16">
          <div class="muted small">共 ${bots.length} 个 ChatBot</div>
          <div><button class="btn btn-outline" onclick="Views.apps.wizard()">创建向导</button> <button class="btn btn-primary" onclick="Views.apps.create()">+ 快速创建</button></div>
        </div>
        ${bots.length ? `<div class="app-grid">${bots.map(b => `
          <div class="app-card">
            <div class="between"><div class="app-icon">${esc((b.name || 'C')[0])}</div><span class="badge badge-${esc(b.publish_status || 'draft')}">${esc(b.publish_status || 'draft')}</span></div>
            <div class="app-name">${esc(b.name)}</div>
            <div class="app-desc">${esc(b.description || '暂无描述')}</div>
            <div class="small muted">场景版本 v${esc(b.config_version || 1)} ${b.slug ? '· /chat/' + esc(b.slug) : ''}</div>
            <div class="app-actions">
              <button class="btn btn-primary btn-sm" onclick="navigate('/apps/${b.id}/config')">编辑</button>
              <button class="btn btn-outline btn-sm" onclick="navigate('/apps/${b.id}/publish')">发布</button>
              <button class="btn btn-outline btn-sm" onclick="navigate('/apps/${b.id}/analytics')">统计</button>
              <button class="btn btn-ghost btn-sm" onclick="Views.apps.remove('${b.id}')">删除</button>
            </div>
          </div>`).join('')}</div>` : `
          <div class="card empty"><div class="empty-title">还没有 ChatBot</div><div class="mb-16">创建第一个机器人，几分钟内即可上线。</div><button class="btn btn-primary" onclick="Views.apps.create()">创建 ChatBot</button></div>`}
      `;
      renderShell('我的 ChatBot', body, 'apps');
    } catch (e) { showToast(e.message || '加载失败', 'error'); }
  },

  create() {
    showModal({
      title: '创建 ChatBot',
      body: `
        <div class="form-item"><label class="form-label">名称</label><input class="input" id="newBotName" placeholder="例如：客服助手"></div>
        <div class="form-item"><label class="form-label">描述</label><textarea class="textarea" id="newBotDesc" placeholder="这个机器人用来做什么？"></textarea></div>
        <div class="form-item"><label class="form-label">RAG 预设</label><select class="select" id="newBotPreset"><option value="standard">标准检索（推荐）</option><option value="deep">深度检索</option><option value="fast">快速检索</option></select></div>`,
      confirmText: '创建',
      onConfirm: async () => {
        const name = document.getElementById('newBotName').value.trim();
        if (!name) throw new Error('请输入名称');
        const bot = await api('/api/chatbots', {
          method: 'POST',
          body: {
            name,
            description: document.getElementById('newBotDesc').value,
            config: { rag_preset: document.getElementById('newBotPreset').value },
          },
        });
        showToast('创建成功', 'success');
        navigate(`/apps/${bot.id}/config`);
      },
    });
  },

  wizard() {
    let step = 1;
    const steps = ['基础信息', '场景意图', '模型提示词', '知识库与策略', '检查并创建'];
    showModal({
      title: 'ChatBot 创建向导',
      body: `
        <div class="tabs mb-16">${steps.map((s, i) => `<div class="tab ${i === 0 ? 'active' : ''}" id="wizTab${i + 1}">${i + 1}. ${s}</div>`).join('')}</div>
        <div class="wiz-step" id="wizStep1">
          <div class="form-item"><label class="form-label">名称</label><input class="input" id="wizName"></div>
          <div class="form-item"><label class="form-label">描述</label><textarea class="textarea" id="wizDesc"></textarea></div>
        </div>
        <div class="wiz-step hidden" id="wizStep2">
          <div class="form-item"><label class="form-label">场景名称</label><input class="input" id="wizSceneName" value="默认场景"></div>
          <div class="form-item"><label class="form-label">系统提示词</label><textarea class="textarea" id="wizPrompt" placeholder="你是一个专业的业务助手..."></textarea></div>
          <div class="form-item"><label class="form-label">关键词</label><input class="input" id="wizKeywords" placeholder="你好,价格,咨询"></div>
        </div>
        <div class="wiz-step hidden" id="wizStep3">
          <div class="form-item"><label class="form-label">RAG 预设</label><select class="select" id="wizPreset"><option value="standard">标准检索</option><option value="deep">深度检索</option><option value="fast">快速检索</option></select></div>
          <label class="switch"><input type="checkbox" id="wizMultiScene"> 允许多场景命中</label>
        </div>
        <div class="wiz-step hidden" id="wizStep4">
          <label class="switch mb-8"><input type="checkbox" id="wizHandoff"> 启用人工介入</label>
          <label class="switch mb-8"><input type="checkbox" id="wizSuggestion"> 启用问答联想</label>
          <div class="form-item"><label class="form-label">敏感词</label><input class="input" id="wizSensitive" placeholder="逗号分隔"></div>
        </div>
        <div class="wiz-step hidden" id="wizStep5"><div class="card">配置将在完成后保存为草稿，你可以继续进入编辑器试运行和发布。</div></div>
        <div class="between mt-16"><button class="btn btn-outline" id="wizPrev" onclick="Views.apps.wizardStep(-1)">上一步</button><button class="btn btn-outline" id="wizNext" onclick="Views.apps.wizardStep(1)">下一步</button></div>`,
      confirmText: '完成创建',
      onConfirm: async () => {
        const name = document.getElementById('wizName').value.trim();
        if (!name) throw new Error('请输入名称');
        const config = {
          rag_preset: document.getElementById('wizPreset').value,
          allow_multi_scene: document.getElementById('wizMultiScene').checked,
          handoff_enabled: document.getElementById('wizHandoff').checked,
          suggestion_enabled: document.getElementById('wizSuggestion').checked,
          sensitive_words: document.getElementById('wizSensitive').value.split(',').map(x => x.trim()).filter(Boolean),
          sensitive_input_policy: 'block',
          sensitive_output_policy: 'pass',
          handoff_wait_time: 60,
        };
        const bot = await api('/api/chatbots', { method: 'POST', body: { name, description: document.getElementById('wizDesc').value, config } });
        await api(`/api/chatbots/${bot.id}/scenes`, { method: 'POST', body: {
          name: document.getElementById('wizSceneName').value || '默认场景',
          system_prompt: document.getElementById('wizPrompt').value,
          keywords: document.getElementById('wizKeywords').value.split(',').map(x => x.trim()).filter(Boolean),
          is_fallback: true,
        }});
        showToast('向导创建完成', 'success');
        navigate(`/apps/${bot.id}/config`);
      },
    });
    this.wizardStepValue = 1;
    this.wizardStep(0);
  },

  wizardStep(delta) {
    const next = Math.min(5, Math.max(1, (this.wizardStepValue || 1) + delta));
    this.wizardStepValue = next;
    for (let i = 1; i <= 5; i++) {
      const el = document.getElementById(`wizStep${i}`);
      const tab = document.getElementById(`wizTab${i}`);
      if (el) el.classList.toggle('hidden', i !== next);
      if (tab) tab.classList.toggle('active', i === next);
    }
    const prev = document.getElementById('wizPrev');
    const nextBtn = document.getElementById('wizNext');
    if (prev) prev.disabled = next === 1;
    if (nextBtn) nextBtn.disabled = next === 5;
  },

  remove(botId) {
    showModal({
      title: '删除 ChatBot',
      body: '<div>删除后无法恢复，确认继续吗？</div>',
      confirmText: '确认删除',
      danger: true,
      onConfirm: async () => {
        await api(`/api/chatbots/${botId}`, { method: 'DELETE' });
        showToast('已删除', 'success');
        this.render();
      },
    });
  },
};
