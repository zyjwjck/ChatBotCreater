window.Views = window.Views || {};
window.Views.editor = {
  state: { botId: null, bot: null, scenes: [], models: [], kbs: [], templates: [], presets: {}, tools: [], trialMessages: [] },

  async render(botId) {
    const s = this.state;
    s.botId = botId;
    s.trialMessages = [];
    renderShell('配置编辑', '<div class="card">加载中...</div>', 'apps');
    try {
      const [bot, scenes, models, kbs, templates, presets, tools] = await Promise.all([
        api(`/api/chatbots/${botId}`),
        api(`/api/chatbots/${botId}/scenes`),
        api('/api/models'),
        api('/api/knowledge-bases'),
        api('/api/config-templates'),
        api('/api/rag-presets'),
        api('/api/tools'),
      ]);
      Object.assign(s, {
        bot, scenes, models, kbs,
        templates: templates.templates || [],
        presets, tools,
      });
      this.paint();
    } catch (e) { showToast(e.message || '编辑器加载失败', 'error'); }
  },

  paint() {
    const s = this.state;
    const cfg = s.bot.draft_config || s.bot.config || {};
    const legacyMulti = cfg.allow_multi_intent || cfg.allow_multi_scene || cfg.allow_multi_task;
    const intentMode = cfg.intent_recognition_mode || (legacyMulti ? 'multi' : 'single');
    const preset = cfg.rag_preset || 'standard';
    const presetValues = s.presets[preset] || {};
    const switchRow = (id, label, checked, hint) => `
      <label class="switch mb-8"><input type="checkbox" id="${id}" ${checked ? 'checked' : ''}> <span><b>${label}</b><br><span class="muted small">${hint}</span></span></label>`;
    const body = `
      <div class="mb-16"><button class="btn btn-outline btn-sm" onclick="navigate('/apps')">&larr; 返回列表</button></div>
      <div class="editor-layout">
        <div class="editor-nav">
          <div class="editor-nav-item active" onclick="Views.editor.scrollTo('basic')">基础信息</div>
          <div class="editor-nav-item" onclick="Views.editor.scrollTo('scenes')">场景与意图</div>
          <div class="editor-nav-item" onclick="Views.editor.scrollTo('capabilities')">能力开关</div>
          <div class="editor-nav-item" onclick="Views.editor.scrollTo('model')">模型与 RAG</div>
          <div class="editor-nav-item" onclick="Views.editor.scrollTo('guard')">安全与护栏</div>
          <div class="editor-nav-item" onclick="Views.editor.scrollTo('tools')">工具绑定</div>
        </div>
        <div class="editor-main">
          <div class="card mb-16" id="basic">
            <div class="card-title">基础信息</div>
            <div class="form-item"><label class="form-label">名称</label><input class="input" id="botName" value="${esc(s.bot.name)}"></div>
            <div class="form-item"><label class="form-label">描述</label><textarea class="textarea" id="botDesc">${esc(s.bot.description)}</textarea></div>
            <div class="between">
              <div class="muted small">草稿版本 v${esc(s.bot.config_version || 1)} · ${esc(s.bot.publish_status)}</div>
              <button class="btn btn-primary" onclick="Views.editor.save()">保存草稿</button>
            </div>
          </div>

          <div class="card mb-16" id="scenes">
            <div class="between"><div class="card-title">场景与意图</div><button class="btn btn-primary btn-sm" onclick="Views.editor.addScene()">+ 添加场景</button></div>
            ${s.scenes.length ? s.scenes.map(scene => `
              <div class="card mb-8" style="box-shadow:none">
                <div class="between">
                  <div><b>${esc(scene.name)}</b> ${scene.is_fallback ? '<span class="badge badge-draft">兜底</span>' : ''}</div>
                  <button class="btn btn-danger btn-sm" onclick="Views.editor.deleteScene('${scene.id}')">删除</button>
                </div>
                <div class="muted small mt-8">${esc(scene.description || '无描述')}</div>
                <div class="muted small mt-8">关键词：${esc((scene.keywords || []).join('、') || '无')}</div>
                <div class="muted small mt-8">提示词：${esc((scene.system_prompt || '').slice(0, 120))}</div>
              </div>`).join('') : '<div class="empty small">暂无场景，添加一个场景后再试运行。</div>'}
          </div>

          <div class="card mb-16" id="capabilities">
            <div class="card-title">能力开关</div>
            <div class="form-item"><label class="form-label">意图识别模式</label>
              <label class="switch mb-8"><input type="radio" name="intentMode" id="intentModeSingle" value="single" ${intentMode !== 'multi' ? 'checked' : ''}> <span><b>单选互斥</b><br><span class="muted small">N 种意图模板中只识别一种，只执行最匹配的场景</span></span></label>
              <label class="switch mb-8"><input type="radio" name="intentMode" id="intentModeMulti" value="multi" ${intentMode === 'multi' ? 'checked' : ''}> <span><b>多选多命中</b><br><span class="muted small">同时识别 N 种中的多种意图，执行后聚合回答</span></span></label>
            </div>
            ${switchRow('agentRagEnabled', '启用 Agent-RAG', cfg.agent_rag_enabled, '复杂多轮检索，成本更高')}
            ${switchRow('suggestionEnabled', '问答联想', cfg.suggestion_enabled, '回答后生成推荐问题')}
            <div class="form-item mt-16"><label class="form-label">多命中聚合方式（多选模式生效）</label>
              <select class="select" id="aggregationMode">
                <option value="primary_with_supplement" ${cfg.aggregation_mode === 'primary_with_supplement' ? 'selected' : ''}>主场景 + 补充</option>
                <option value="concatenate" ${cfg.aggregation_mode === 'concatenate' ? 'selected' : ''}>直接拼接</option>
                <option value="summarize" ${cfg.aggregation_mode === 'summarize' ? 'selected' : ''}>模型汇总</option>
              </select>
            </div>
          </div>

          <div class="card mb-16" id="model">
            <div class="card-title">模型与 RAG</div>
            <div class="form-row">
              <div class="form-item"><label class="form-label">默认模型</label><select class="select" id="defaultModel"><option value="">自动选择</option>${s.models.map(m => `<option value="${m.id}" ${cfg.default_llm_model_id === m.id ? 'selected' : ''}>${esc(m.name)}</option>`).join('')}</select></div>
              <div class="form-item"><label class="form-label">默认知识库</label><select class="select" id="defaultKb"><option value="">不启用</option>${s.kbs.map(k => `<option value="${k.id}" ${cfg.default_kb_id === k.id ? 'selected' : ''}>${esc(k.name)}</option>`).join('')}</select></div>
            </div>
            <div class="form-item"><label class="form-label">混合检索预设</label><select class="select" id="ragPreset" onchange="Views.editor.applyRagPreset()">${Object.keys(s.presets).map(k => `<option value="${k}" ${preset === k ? 'selected' : ''}>${esc(s.presets[k].label)}</option>`).join('')}</select></div>
            <div id="presetSummary" class="preset-card">${esc(presetValues.description || '')}<div class="preset-values">chunk ${esc(presetValues.chunk_size)} · top_k ${esc(presetValues.top_k)} · threshold ${esc(presetValues.similarity_threshold)} · rerank ${esc(presetValues.rerank)}</div></div>
          </div>

          <div class="card mb-16" id="guard">
            <div class="card-title">安全与护栏</div>
            <div class="form-row">
              <div class="form-item"><label class="form-label">输入敏感词策略</label><select class="select" id="sensitiveInputPolicy">${['pass','mask','block'].map(v => `<option value="${v}" ${cfg.sensitive_input_policy === v ? 'selected' : ''}>${v}</option>`).join('')}</select></div>
              <div class="form-item"><label class="form-label">输出敏感词策略</label><select class="select" id="sensitiveOutputPolicy">${['pass','mask','block'].map(v => `<option value="${v}" ${cfg.sensitive_output_policy === v ? 'selected' : ''}>${v}</option>`).join('')}</select></div>
            </div>
            <div class="form-item"><label class="form-label">敏感词（逗号分隔）</label><input class="input" id="sensitiveWords" value="${esc((cfg.sensitive_words || []).join(','))}"></div>
            ${switchRow('handoffEnabled', '启用人工介入', cfg.handoff_enabled, '满足条件时转人工')}
            <div class="form-row">
              <div class="form-item"><label class="form-label">转人工关键词</label><input class="input" id="handoffKeywords" value="${esc((cfg.handoff_keywords || []).join(','))}" placeholder="人工,客服"></div>
              <div class="form-item"><label class="form-label">预计等待秒数</label><input class="input" id="handoffWait" type="number" value="${esc(cfg.handoff_wait_time || 60)}"></div>
            </div>
          </div>

          <div class="card mb-16" id="tools">
            <div class="between"><div class="card-title">工具绑定（不含 MCP）</div><div><button class="btn btn-outline btn-sm" onclick="Views.editor.createTool()">新建工具</button> <button class="btn btn-primary btn-sm" onclick="Views.editor.bindTool()">绑定工具</button></div></div>
            <div class="muted small">工具按场景绑定，支持权限范围和失败策略。当前工具数：${s.tools.length}</div>
          </div>
        </div>

        <div class="editor-preview">
          <div class="card" style="height:100%">
            <div class="card-title">试运行</div>
            <div class="chat-shell" style="height:480px">
              <div class="chat-header">${esc(s.bot.name)} · 草稿配置</div>
              <div class="chat-messages" id="trialChat"><div class="muted small center">发送消息测试当前草稿配置</div></div>
              <div class="chat-input"><input id="trialInput" placeholder="输入消息..." onkeypress="if(event.key==='Enter')Views.editor.sendTrial()"><button class="btn btn-primary" onclick="Views.editor.sendTrial()">发送</button></div>
            </div>
            <div class="debug-box mt-16" id="trialDebug">调试信息会显示在这里</div>
          </div>
        </div>
      </div>`;
    renderShell('配置编辑', body, 'apps');
  },

  scrollTo(id) {
    const el = document.getElementById(id);
    if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
  },

  collectConfig() {
    const get = id => document.getElementById(id);
    return {
      rag_preset: get('ragPreset').value,
      intent_recognition_mode: get('intentModeMulti').checked ? 'multi' : 'single',
      agent_rag_enabled: get('agentRagEnabled').checked,
      suggestion_enabled: get('suggestionEnabled').checked,
      aggregation_mode: get('aggregationMode').value,
      default_llm_model_id: get('defaultModel').value || null,
      default_kb_id: get('defaultKb').value || null,
      sensitive_input_policy: get('sensitiveInputPolicy').value,
      sensitive_output_policy: get('sensitiveOutputPolicy').value,
      sensitive_words: get('sensitiveWords').value.split(',').map(x => x.trim()).filter(Boolean),
      handoff_enabled: get('handoffEnabled').checked,
      handoff_keywords: get('handoffKeywords').value.split(',').map(x => x.trim()).filter(Boolean),
      handoff_wait_time: Number(get('handoffWait').value || 60),
    };
  },

  async save() {
    try {
      await api(`/api/chatbots/${this.state.botId}`, {
        method: 'PUT',
        body: {
          name: document.getElementById('botName').value,
          description: document.getElementById('botDesc').value,
          config: this.collectConfig(),
        },
      });
      showToast('草稿已保存', 'success');
    } catch (e) { showToast(e.message || '保存失败', 'error'); }
  },

  applyRagPreset() {
    const key = document.getElementById('ragPreset').value;
    const p = this.state.presets[key] || {};
    document.getElementById('presetSummary').innerHTML = `
      ${esc(p.description || '')}<div class="preset-values">chunk ${esc(p.chunk_size)} · top_k ${esc(p.top_k)} · threshold ${esc(p.similarity_threshold)} · rerank ${esc(p.rerank)}</div>`;
  },

  addScene() {
    const templates = this.state.templates;
    showModal({
      title: '添加场景',
      body: `
        <div class="form-item"><label class="form-label">从模板创建</label><select class="select" id="sceneTemplate" onchange="Views.editor.applyTemplate()"><option value="">空白场景</option>${templates.map(t => `<option value="${t.id}">${esc(t.name)}</option>`).join('')}</select></div>
        <div class="form-item"><label class="form-label">名称</label><input class="input" id="sceneName"></div>
        <div class="form-item"><label class="form-label">描述</label><input class="input" id="sceneDesc"></div>
        <div class="form-item"><label class="form-label">系统提示词</label><textarea class="textarea" id="scenePrompt"></textarea></div>
        <div class="form-item"><label class="form-label">关键词（逗号分隔）</label><input class="input" id="sceneKeywords"></div>
        <label class="switch"><input type="checkbox" id="sceneFallback"> 设为兜底场景</label>`,
      confirmText: '添加',
      onConfirm: async () => {
        const name = document.getElementById('sceneName').value.trim();
        if (!name) throw new Error('请输入场景名称');
        await api(`/api/chatbots/${this.state.botId}/scenes`, {
          method: 'POST',
          body: {
            name,
            description: document.getElementById('sceneDesc').value,
            system_prompt: document.getElementById('scenePrompt').value,
            keywords: document.getElementById('sceneKeywords').value.split(',').map(x => x.trim()).filter(Boolean),
            is_fallback: document.getElementById('sceneFallback').checked,
          },
        });
        showToast('场景已添加', 'success');
        this.render(this.state.botId);
      },
    });
  },

  applyTemplate() {
    const id = document.getElementById('sceneTemplate').value;
    const t = this.state.templates.find(x => x.id === id);
    if (!t) return;
    document.getElementById('sceneName').value = t.name;
    document.getElementById('sceneDesc').value = t.description;
    document.getElementById('scenePrompt').value = t.system_prompt;
    document.getElementById('sceneKeywords').value = t.keywords.join(',');
  },

  deleteScene(sceneId) {
    showModal({
      title: '删除场景', body: '<div>确认删除该场景？</div>', confirmText: '删除', danger: true,
      onConfirm: async () => {
        await api(`/api/scenes/${sceneId}`, { method: 'DELETE' });
        showToast('已删除', 'success');
        this.render(this.state.botId);
      },
    });
  },

  createTool() {
    showModal({
      title: '新建普通工具',
      body: `
        <div class="form-item"><label class="form-label">名称</label><input class="input" id="toolName"></div>
        <div class="form-item"><label class="form-label">类型</label><select class="select" id="toolType"><option value="http">HTTP</option><option value="builtin">内置</option><option value="custom">自定义</option></select></div>
        <div class="form-item"><label class="form-label">Endpoint</label><input class="input" id="toolEndpoint" placeholder="https://api.example.com/query"></div>
        <div class="form-item"><label class="form-label">方法</label><select class="select" id="toolMethod"><option>GET</option><option>POST</option></select></div>`,
      confirmText: '创建',
      onConfirm: async () => {
        const name = document.getElementById('toolName').value.trim();
        if (!name) throw new Error('请输入工具名称');
        await api('/api/tools', { method: 'POST', body: {
          name,
          tool_type: document.getElementById('toolType').value,
          endpoint: document.getElementById('toolEndpoint').value || null,
          method: document.getElementById('toolMethod').value,
        }});
        showToast('工具已创建', 'success');
        this.render(this.state.botId);
      },
    });
  },

  bindTool() {
    if (!this.state.scenes.length || !this.state.tools.length) {
      showToast('请先创建场景和工具', 'error'); return;
    }
    showModal({
      title: '绑定工具到场景',
      body: `
        <div class="form-item"><label class="form-label">场景</label><select class="select" id="bindScene">${this.state.scenes.map(s => `<option value="${s.id}">${esc(s.name)}</option>`).join('')}</select></div>
        <div class="form-item"><label class="form-label">工具</label><select class="select" id="bindTool">${this.state.tools.map(t => `<option value="${t.id}">${esc(t.name)}</option>`).join('')}</select></div>
        <div class="form-item"><label class="form-label">权限范围</label><select class="select" id="bindScope"><option value="all">所有用户</option><option value="roles">按角色</option><option value="user_ids">按用户ID</option></select></div>
        <div class="form-item"><label class="form-label">范围值（逗号分隔）</label><input class="input" id="bindScopeValues"></div>`,
      confirmText: '绑定',
      onConfirm: async () => {
        const scopeType = document.getElementById('bindScope').value;
        const values = document.getElementById('bindScopeValues').value.split(',').map(x => x.trim()).filter(Boolean);
        await api(`/api/scenes/${document.getElementById('bindScene').value}/tools`, {
          method: 'POST',
          body: {
            tool_id: document.getElementById('bindTool').value,
            permission_scope: { type: scopeType, values },
            failure_policy: { model: { action: 'retry_then_fallback', retries: 1, fallback_msg: '工具暂时不可用' } },
          },
        });
        showToast('工具已绑定', 'success');
      },
    });
  },

  appendTrial(role, content) {
    const box = document.getElementById('trialChat');
    if (!box) return;
    if (box.querySelector('.muted')) box.innerHTML = '';
    const div = document.createElement('div');
    div.className = `chat-bubble ${role}`;
    div.textContent = content;
    box.appendChild(div);
    box.scrollTop = box.scrollHeight;
  },

  async sendTrial() {
    const input = document.getElementById('trialInput');
    const msg = input.value.trim();
    if (!msg) return;
    input.value = '';
    this.appendTrial('user', msg);
    try {
      const result = await api(`/api/trial/${this.state.botId}`, {
        method: 'POST',
        body: { message: msg, draft_config: this.collectConfig(), draft_scenes: this.state.scenes },
      });
      this.appendTrial('assistant', result.response || '无响应');
      document.getElementById('trialDebug').textContent = JSON.stringify({
        matched_scenes: result.matched_scenes,
        scores: result.scores,
        selected_model: result.selected_model,
        aggregation_mode: result.aggregation_mode,
        rag_trace: result.rag_trace,
        tool_calls: result.tool_calls,
        events: result.events,
      }, null, 2);
    } catch (e) {
      this.appendTrial('assistant', `出错了：${e.message}`);
      document.getElementById('trialDebug').textContent = e.message;
    }
  },
};
