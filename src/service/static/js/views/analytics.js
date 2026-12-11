window.Views = window.Views || {};
window.Views.analytics = {
  state: { botId: null, bots: [], metrics: null, trend: [], details: [] },

  async render(botId = null) {
    this.state.botId = botId || null;
    renderShell('统计分析', '<div class="card">加载中...</div>', 'analytics');
    try {
      const bots = await api('/api/analytics/bots');
      this.state.bots = bots;
      this.paint();
      await this.refresh();
    } catch (e) { showToast(e.message || '加载失败', 'error'); }
  },

  paint() {
    const bots = this.state.bots;
    const selected = this.state.botId || '';
    const body = `
      <div class="card mb-16">
        <div class="filter-bar">
          <div class="form-item"><label class="form-label">时间范围</label><select class="select" id="filterRange"><option value="today">今天</option><option value="7d" selected>近 7 天</option><option value="30d">近 30 天</option><option value="custom">自定义</option></select></div>
          <div class="form-item"><label class="form-label">开始</label><input class="input" id="filterStart" type="datetime-local"></div>
          <div class="form-item"><label class="form-label">结束</label><input class="input" id="filterEnd" type="datetime-local"></div>
          <div class="form-item"><label class="form-label">ChatBot</label><select class="select" id="filterBot"><option value="">全部</option>${bots.map(b => `<option value="${b.id}" ${selected === b.id ? 'selected' : ''}>${esc(b.name)}</option>`).join('')}</select></div>
          <div class="form-item"><label class="form-label">状态</label><select class="select" id="filterStatus"><option value="">全部</option><option value="ok">成功</option><option value="failure">失败</option><option value="blocked">拦截</option><option value="handoff">转人工</option></select></div>
          <div class="form-item"><label class="form-label">趋势指标</label><select class="select" id="trendMetric"><option value="messages">消息量</option><option value="success_rate">成功率</option><option value="latency">平均延迟</option><option value="failures">失败数</option></select></div>
          <div class="form-item"><label class="form-label">事件</label><input class="input" id="filterEvent" placeholder="sensitive_input"></div>
          <button class="btn btn-primary" onclick="Views.analytics.refresh()">筛选</button>
          <button class="btn btn-outline" onclick="Views.analytics.exportCsv()">导出 CSV</button>
        </div>
      </div>
      <div class="metric-grid mb-16" id="analyticsMetrics"></div>
      <div class="card mb-16"><div class="card-title">消息趋势</div><div class="chart-placeholder" id="analyticsTrend"></div></div>
      <div class="card"><div class="card-title">请求明细</div><div id="analyticsDetails"></div></div>`;
    renderShell('统计分析', body, selected ? 'apps' : 'analytics');
  },

  params() {
    const get = id => document.getElementById(id);
    return {
      time_range: get('filterRange').value,
      start_date: get('filterStart').value || null,
      end_date: get('filterEnd').value || null,
      bot_id: get('filterBot').value || null,
      status: get('filterStatus').value || null,
      event_type: get('filterEvent').value.trim() || null,
    };
  },

  query(params) {
    return Object.entries(params).filter(([, v]) => v).map(([k, v]) => `${k}=${encodeURIComponent(v)}`).join('&');
  },

  async refresh() {
    try {
      const p = this.params();
      const q = this.query(p);
      const [metrics, trend, details] = await Promise.all([
        api(`/api/analytics/dashboard?${q}`),
        api(`/api/analytics/trend?metric=${encodeURIComponent(document.getElementById('trendMetric').value)}&${q}`),
        api(`/api/analytics/details?${q}`),
      ]);
      this.state.metrics = metrics;
      this.state.trend = trend;
      this.state.details = details;
      document.getElementById('analyticsMetrics').innerHTML = `
        <div class="card metric"><div class="metric-value">${metrics.total_messages}</div><div class="metric-label">消息数</div></div>
        <div class="card metric"><div class="metric-value">${metrics.unique_users}</div><div class="metric-label">用户数</div></div>
        <div class="card metric"><div class="metric-value">${metrics.avg_latency_ms}</div><div class="metric-label">平均延迟</div></div>
        <div class="card metric"><div class="metric-value">${(metrics.success_rate * 100).toFixed(1)}%</div><div class="metric-label">成功率</div></div>
        <div class="card metric"><div class="metric-value">${metrics.failure_count}</div><div class="metric-label">失败数</div></div>`;
      const max = Math.max(1, ...trend.map(t => t.value));
      document.getElementById('analyticsTrend').innerHTML = trend.length
        ? trend.map(t => `<div class="chart-bar" style="height:${Math.max(4, t.value / max * 100)}%" title="${esc(t.date)}: ${t.value}"></div>`).join('')
        : '<div class="muted">暂无数据</div>';
      document.getElementById('analyticsDetails').innerHTML = details.length ? `
        <table class="table"><thead><tr><th>时间</th><th>Bot</th><th>用户</th><th>场景</th><th>状态</th><th>延迟</th><th></th></tr></thead><tbody>
        ${details.map(d => `<tr><td>${esc(d.created_at)}</td><td>${esc(d.chatbot_id)}</td><td>${esc(d.user_id)}</td><td>${esc(d.matched_scene_id || '-')}</td><td>${esc(d.status)}</td><td>${d.latency_ms}ms</td><td><button class="btn btn-outline btn-sm" onclick="Views.analytics.replay('${d.request_id}')">回放</button></td></tr>`).join('')}
        </tbody></table>` : '<div class="empty small">暂无请求</div>';
    } catch (e) { showToast(e.message || '筛选失败', 'error'); }
  },

  async replay(requestId) {
    try {
      const data = await api(`/api/analytics/replay/${requestId}`);
      showModal({
        title: '会话回放',
        body: `<div class="debug-box">${esc(JSON.stringify(data, null, 2))}</div>`,
        confirmText: '关闭',
        onConfirm: () => {},
      });
    } catch (e) { showToast(e.message || '回放失败', 'error'); }
  },

  async exportCsv() {
    try {
      const q = this.query(this.params());
      await apiDownload(`/api/analytics/export?${q}`, 'analytics.csv');
      showToast('导出成功', 'success');
    } catch (e) { showToast(e.message || '导出失败', 'error'); }
  },
};
