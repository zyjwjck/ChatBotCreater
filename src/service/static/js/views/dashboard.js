window.Views = window.Views || {};
window.Views.dashboard = {
  async render() {
    renderShell('仪表盘', '<div class="card">加载中...</div>', 'dashboard');
    try {
      const [metrics, scenes, events, trend, bots] = await Promise.all([
        api('/api/analytics/dashboard?time_range=7d'),
        api('/api/analytics/scene-distribution?time_range=7d'),
        api('/api/analytics/events?time_range=7d'),
        api('/api/analytics/trend?metric=messages&time_range=7d'),
        api('/api/chatbots'),
      ]);
      const max = Math.max(1, ...trend.map(t => t.value));
      const bars = trend.map(t => `<div class="chart-bar" style="height:${Math.max(4, t.value / max * 100)}%" title="${esc(t.date)}: ${t.value}"></div>`).join('');
      renderShell('仪表盘', `
        <div class="metric-grid mb-16">
          <div class="card metric"><div class="metric-value">${bots.length}</div><div class="metric-label">ChatBot 数</div></div>
          <div class="card metric"><div class="metric-value">${metrics.total_messages}</div><div class="metric-label">消息数</div></div>
          <div class="card metric"><div class="metric-value">${metrics.unique_users}</div><div class="metric-label">活跃用户</div></div>
          <div class="card metric"><div class="metric-value">${metrics.avg_latency_ms}</div><div class="metric-label">平均延迟 ms</div></div>
          <div class="card metric"><div class="metric-value">${(metrics.success_rate * 100).toFixed(1)}%</div><div class="metric-label">成功率</div></div>
        </div>
        <div class="card mb-16">
          <div class="card-title">消息趋势</div>
          <div class="chart-placeholder">${bars || '<div class="muted">暂无数据</div>'}</div>
        </div>
        <div class="form-row">
          <div class="card"><div class="card-title">场景分布</div>${scenes.length ? scenes.map(s => `<div class="kv-row"><span>${esc(s.scene_id)}</span><span>${s.count} (${(s.percentage * 100).toFixed(1)}%)</span></div>`).join('') : '<div class="muted small">暂无数据</div>'}</div>
          <div class="card"><div class="card-title">事件统计</div>${events.length ? events.map(e => `<div class="kv-row"><span>${esc(e.event_type)}</span><span>${e.count}</span></div>`).join('') : '<div class="muted small">暂无数据</div>'}</div>
        </div>
      `, 'dashboard');
    } catch (e) { showToast(e.message || '仪表盘加载失败', 'error'); }
  },
};
