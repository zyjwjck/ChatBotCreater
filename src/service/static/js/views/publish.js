window.Views = window.Views || {};
window.Views.publish = {
  state: { botId: null, info: null, versions: [], trialMessages: [] },

  async render(botId) {
    const s = this.state;
    s.botId = botId;
    s.trialMessages = [];
    renderShell('发布管理', '<div class="card">加载中...</div>', 'apps');
    try {
      const [info, versions, bots] = await Promise.all([
        api(`/api/publish/${botId}/info`),
        api(`/api/chatbots/${botId}/versions`),
        api('/api/chatbots'),
      ]);
      const bot = bots.find(b => b.id === botId) || {};
      s.info = info;
      s.versions = versions;
      this.paint(bot);
    } catch (e) { showToast(e.message || '发布页加载失败', 'error'); }
  },

  paint(bot) {
    const s = this.state;
    const info = s.info || {};
    const published = info.status === 'published';
    const ab = info.ab_test;
    const body = `
      <div class="mb-16"><button class="btn btn-outline btn-sm" onclick="navigate('/apps')">&larr; 返回列表</button></div>
      <div class="publish-layout">
        <div>
          <div class="card mb-16">
            <div class="between">
              <div><div class="card-title">${esc(bot.name || 'ChatBot')}</div><div class="muted small">当前版本 ${info.version_no ? 'v' + info.version_no : '未发布'} · 状态 ${esc(info.status || 'draft')}</div></div>
              <div>
                ${published ? `<button class="btn btn-outline" onclick="Views.publish.unpublish()">下架</button>` : `<button class="btn btn-primary" onclick="Views.publish.publishNow()">发布</button>`}
                <button class="btn btn-outline" onclick="Views.publish.runTests()">发布前测试</button>
              </div>
            </div>
          </div>

          <div class="card mb-16">
            <div class="card-title">发布渠道</div>
            <div class="channel-row"><div><b>Web URL</b><div class="channel-value">${esc(info.chat_url || '发布后生成')}</div></div><button class="btn btn-outline btn-sm" onclick="Views.publish.copy('${esc(info.chat_url || '')}')">复制</button></div>
            <div class="channel-row"><div><b>嵌入代码</b><div class="channel-value">${esc(info.embed_code || '发布后生成')}</div></div><button class="btn btn-outline btn-sm" onclick="Views.publish.copy(document.querySelector('.channel-value:last-of-type')?.textContent || '')">复制</button></div>
            <div class="channel-row"><div><b>API Key</b><div class="muted small">当前 ${(info.api_keys || []).length} 个</div></div><button class="btn btn-primary btn-sm" onclick="Views.publish.genKey()">生成 Key</button></div>
            <div class="mt-16">${(info.api_keys || []).map(k => `<div class="kv-row"><span>${esc(k.name)}</span><span class="muted small">${esc(k.last_used_at || '未使用')}</span></div>`).join('')}</div>
          </div>

          <div class="card mb-16">
            <div class="card-title">版本与回滚</div>
            <table class="table"><thead><tr><th>版本</th><th>说明</th><th>创建时间</th><th></th></tr></thead><tbody>
              ${s.versions.map(v => `<tr><td>v${v.version_no}</td><td>${esc(v.change_note)}</td><td>${esc(v.created_at)}</td><td><button class="btn btn-outline btn-sm" onclick="Views.publish.rollback('${v.id}')">回滚</button></td></tr>`).join('')}
            </tbody></table>
          </div>

          <div class="card">
            <div class="card-title">AB Test</div>
            ${ab ? `<div class="kv-list"><div class="kv-row"><span class="kv-key">实验 ID</span><span>${esc(ab.id)}</span></div><div class="kv-row"><span class="kv-key">流量 A</span><span>${ab.traffic_a}% / ${100 - ab.traffic_a}%</span></div><div class="kv-row"><span class="kv-key">分流键</span><span>${esc(ab.split_by)}</span></div></div>
              <button class="btn btn-danger btn-sm mt-16" onclick="Views.publish.stopAb()">停止实验</button>`
              : `<div class="muted small mb-16">尚无运行中的 AB 实验。</div><button class="btn btn-primary btn-sm" onclick="Views.publish.createAb()">创建 AB 实验</button>`}
          </div>
        </div>

        <div class="card" style="height:640px">
          <div class="card-title">发布页体验</div>
          <div class="chat-shell" style="height:520px">
            <div class="chat-header">${esc(bot.name || 'ChatBot')} · 已发布版本</div>
            <div class="chat-messages" id="publishChat"><div class="muted small center">这里使用发布版本对话</div></div>
            <div class="chat-input"><input id="publishInput" placeholder="发送消息..." onkeypress="if(event.key==='Enter')Views.publish.sendTrial()"><button class="btn btn-primary" onclick="Views.publish.sendTrial()">发送</button></div>
          </div>
          <div class="muted small mt-16">${published ? '可同时通过 Web URL 与 iframe 嵌入访问。' : '发布后可体验线上版本。'}</div>
          ${published ? `<iframe src="/embed/${s.botId}" style="width:100%;height:220px;border:1px solid var(--border);border-radius:8px;margin-top:12px" title="embed preview"></iframe>` : ''}
        </div>
      </div>`;
    renderShell('发布管理', body, 'apps');
  },

  async publishNow() {
    try {
      await api(`/api/publish/${this.state.botId}`, { method: 'POST' });
      showToast('发布成功', 'success');
      this.render(this.state.botId);
    } catch (e) { showToast(e.message || '发布失败', 'error'); }
  },

  async unpublish() {
    showModal({
      title: '下架 ChatBot', body: '<div>下架后公开链接和 API Key 将不可用，确认吗？</div>',
      danger: true, confirmText: '确认下架',
      onConfirm: async () => {
        await api(`/api/unpublish/${this.state.botId}`, { method: 'POST' });
        showToast('已下架', 'success');
        this.render(this.state.botId);
      },
    });
  },

  copy(text) {
    if (!text) return showToast('无可复制内容', 'error');
    navigator.clipboard.writeText(text).then(() => showToast('已复制', 'success'));
  },

  genKey() {
    showModal({
      title: '生成 API Key', body: '<div class="form-item"><label class="form-label">名称</label><input class="input" id="keyName" value="default"></div>',
      confirmText: '生成',
      onConfirm: async (mask) => {
        const result = await api(`/api/chatbots/${this.state.botId}/api-keys`, {
          method: 'POST', body: { name: document.getElementById('keyName').value },
        });
        mask.querySelector('.modal-body').innerHTML = `<div class="preset-card code">${esc(result.key)}</div><div class="muted small mt-8">请立即保存，此 Key 不会再次显示。</div>`;
        mask.querySelector('#modalConfirm').textContent = '我已保存';
        mask.querySelector('#modalConfirm').onclick = () => closeModal();
      },
    });
  },

  rollback(versionId) {
    showModal({
      title: '回滚版本', body: '<div>回滚会创建的新版本并发布，确认吗？</div>', confirmText: '确认回滚',
      onConfirm: async () => {
        await api(`/api/chatbots/${this.state.botId}/rollback?version_id=${versionId}`, { method: 'POST' });
        showToast('回滚完成', 'success');
        this.render(this.state.botId);
      },
    });
  },

  createAb() {
    if (this.state.versions.length < 2) return showToast('至少保存两个版本', 'error');
    showModal({
      title: '创建 AB 实验',
      body: `<div class="form-item"><label class="form-label">版本 A</label><select class="select" id="abA">${this.state.versions.map(v => `<option value="${v.id}">v${v.version_no}</option>`).join('')}</select></div>
             <div class="form-item"><label class="form-label">版本 B</label><select class="select" id="abB">${this.state.versions.map(v => `<option value="${v.id}">v${v.version_no}</option>`).join('')}</select></div>
             <div class="form-item"><label class="form-label">A 流量比例</label><input class="input" id="abTraffic" type="number" value="90"></div>
             <div class="form-item"><label class="form-label">分流键</label><select class="select" id="abSplit"><option>user_id</option><option>session_id</option><option>api_key</option></select></div>`,
      confirmText: '创建并开始',
      onConfirm: async () => {
        const exp = await api(`/api/chatbots/${this.state.botId}/ab-tests`, { method: 'POST', body: {
          version_a_id: document.getElementById('abA').value,
          version_b_id: document.getElementById('abB').value,
          traffic_a: Number(document.getElementById('abTraffic').value),
          split_by: document.getElementById('abSplit').value,
        }});
        await api(`/api/ab-tests/${exp.id}/start`, { method: 'POST' });
        showToast('AB 实验已启动', 'success');
        this.render(this.state.botId);
      },
    });
  },

  stopAb() {
    if (!this.state.info.ab_test) return;
    showModal({
      title: '停止 AB 实验', body: '<div class="form-item"><label class="form-label">胜出版本</label><select class="select" id="abWinner">' + this.state.versions.map(v => `<option value="${v.id}">v${v.version_no}</option>`).join('') + '</select></div>',
      confirmText: '停止并全量发布',
      onConfirm: async () => {
        await api(`/api/ab-tests/${this.state.info.ab_test.id}/stop?winner_version_id=${document.getElementById('abWinner').value}`, { method: 'POST' });
        showToast('实验已停止', 'success');
        this.render(this.state.botId);
      },
    });
  },

  async runTests() {
    try {
      const result = await api(`/api/chatbots/${this.state.botId}/test-cases/run`, { method: 'POST' });
      showToast(result.passed ? '测试全部通过' : '存在失败用例', result.passed ? 'success' : 'error');
    } catch (e) { showToast(e.message || '测试失败', 'error'); }
  },

  append(role, text) {
    const box = document.getElementById('publishChat');
    if (!box) return;
    if (box.querySelector('.muted')) box.innerHTML = '';
    const div = document.createElement('div');
    div.className = `chat-bubble ${role}`;
    div.textContent = text;
    box.appendChild(div);
    box.scrollTop = box.scrollHeight;
  },

  async sendTrial() {
    const input = document.getElementById('publishInput');
    const msg = input.value.trim();
    if (!msg) return;
    input.value = '';
    this.append('user', msg);
    try {
      const slug = this.state.info.slug;
      const result = await api(slug ? `/api/public/chat/${slug}` : `/api/chat`, {
        method: 'POST',
        body: slug ? { message: msg, user_id: 'publish_preview' } : { chatbot_id: this.state.botId, user_id: 'publish_preview', message: msg },
      });
      this.append('assistant', result.response || '无响应');
    } catch (e) { this.append('assistant', `出错了：${e.message}`); }
  },
};
