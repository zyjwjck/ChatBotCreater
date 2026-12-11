<script setup lang="ts">
import { onMounted, ref } from 'vue';
import { api, apiDownload } from '@/api/client';
import { showToast } from '@/composables/useToast';
import BaseModal from '@/components/BaseModal.vue';

const bots = ref<Array<{ id: string; name: string }>>([]);
const botId = ref('');
const timeRange = ref('7d');
const dashboard = ref<Record<string, unknown>>({});
const trend = ref<Array<{ date: string; value: number }>>([]);
const distribution = ref<Array<{ scene_id: string; count: number; percentage: number }>>([]);
const details = ref<Array<Record<string, unknown>>>([]);
const loading = ref(true);
const replayData = ref<Record<string, unknown> | null>(null);

const maxTrend = () => Math.max(1, ...trend.value.map((p) => Number(p.value) || 0));

function filters(extra: Record<string, string> = {}): string {
  const params = new URLSearchParams({ time_range: timeRange.value });
  if (botId.value) params.set('bot_id', botId.value);
  Object.entries(extra).forEach(([key, value]) => { if (value) params.set(key, value); });
  return params.toString();
}

async function load(): Promise<void> {
  loading.value = true;
  try {
    const [dashboardData, trendData, distData, detailsData] = await Promise.all([
      api<Record<string, unknown>>(`/api/analytics/dashboard?${filters()}`),
      api<Array<{ date: string; value: number }>>(`/api/analytics/trend?metric=messages&${filters()}`),
      api<Array<{ scene_id: string; count: number; percentage: number }>>(`/api/analytics/scene-distribution?${filters()}`),
      api<Array<Record<string, unknown>>>(`/api/analytics/details?limit=50&${filters()}`),
    ]);
    dashboard.value = dashboardData;
    trend.value = trendData;
    distribution.value = distData;
    details.value = detailsData;
  } catch (error) {
    showToast(error instanceof Error ? error.message : '加载失败', 'error');
  } finally {
    loading.value = false;
  }
}

async function showReplay(requestId: string): Promise<void> {
  try {
    replayData.value = await api<Record<string, unknown>>(`/api/analytics/replay/${requestId}`);
  } catch (error) {
    showToast(error instanceof Error ? error.message : '回放失败', 'error');
  }
}

async function exportCsv(): Promise<void> {
  try {
    await apiDownload(`/api/analytics/export?${filters()}`, `analytics-${Date.now()}.csv`);
    showToast('导出成功', 'success');
  } catch (error) {
    showToast(error instanceof Error ? error.message : '导出失败', 'error');
  }
}

const statCards = [
  { key: 'total_messages', label: '消息总数' },
  { key: 'unique_users', label: '活跃用户' },
  { key: 'avg_latency_ms', label: '平均延迟 (ms)' },
  { key: 'failure_count', label: '失败次数' },
];

onMounted(async () => {
  try {
    bots.value = await api('/api/analytics/bots');
  } catch { /* ignore */ }
  await load();
});
</script>

<template>
  <div>
    <div class="page-header between">
      <div>
        <h1>数据统计</h1>
        <p>多维筛选、趋势、明细回放与导出</p>
      </div>
      <button class="btn btn-outline" @click="exportCsv">导出 CSV</button>
    </div>

    <div class="card mb-16">
      <div class="row" style="flex-wrap: wrap">
        <div>
          <label class="form-label small">时间范围</label>
          <select v-model="timeRange" class="select" style="width: 140px" @change="load">
            <option value="24h">近 24 小时</option>
            <option value="7d">近 7 天</option>
            <option value="30d">近 30 天</option>
            <option value="90d">近 90 天</option>
          </select>
        </div>
        <div>
          <label class="form-label small">应用</label>
          <select v-model="botId" class="select" style="width: 200px" @change="load">
            <option value="">全部应用</option>
            <option v-for="bot in bots" :key="bot.id" :value="bot.id">{{ bot.name }}</option>
          </select>
        </div>
        <button class="btn btn-outline" @click="load">刷新</button>
      </div>
    </div>

    <div v-if="loading" class="card">加载中...</div>
    <template v-else>
      <div class="grid-4 mb-16">
        <div v-for="card in statCards" :key="card.key" class="card stat-card">
          <div class="stat-label">{{ card.label }}</div>
          <div class="stat-value">{{ dashboard[card.key] ?? 0 }}</div>
        </div>
      </div>

      <div class="grid-2 mb-16">
        <div class="card">
          <div class="card-title">消息趋势</div>
          <div v-if="trend.length === 0" class="empty small">暂无数据</div>
          <div v-else class="row" style="align-items: flex-end; height: 180px; gap: 8px">
            <div v-for="point in trend" :key="point.date" class="center" style="flex: 1">
              <div
                style="background: var(--primary); border-radius: 4px 4px 0 0; margin: 0 auto"
                :style="{ height: `${Math.max(4, (Number(point.value) / maxTrend()) * 140)}px`, width: '70%' }"
                :title="`${point.date}: ${point.value}`"
              ></div>
              <div class="small muted" style="margin-top: 6px; font-size: 10px">{{ point.date.slice(5) }}</div>
            </div>
          </div>
        </div>
        <div class="card">
          <div class="card-title">场景分布</div>
          <div v-if="distribution.length === 0" class="empty small">暂无数据</div>
          <div v-for="item in distribution" :key="item.scene_id" class="mb-16">
            <div class="between small mb-8">
              <span>{{ item.scene_id }}</span>
              <span class="muted">{{ item.count }} ({{ (Number(item.percentage) * 100).toFixed(1) }}%)</span>
            </div>
            <div style="background: #f3f4f6; border-radius: 999px; height: 6px">
              <div style="background: var(--primary); height: 6px; border-radius: 999px" :style="{ width: `${Number(item.percentage) * 100}%` }"></div>
            </div>
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-title">请求明细</div>
        <table class="table">
          <thead>
            <tr><th>时间</th><th>应用</th><th>用户</th><th>场景</th><th>状态</th><th>延迟</th><th></th></tr>
          </thead>
          <tbody>
            <tr v-for="(row, index) in details" :key="index">
              <td class="small">{{ row.created_at }}</td>
              <td>{{ row.chatbot_name || row.chatbot_id || '-' }}</td>
              <td>{{ row.user_id || '-' }}</td>
              <td>{{ row.matched_scene_id || '-' }}</td>
              <td><span class="badge" :class="row.status === 'ok' ? 'badge-published' : 'badge-draft'">{{ row.status }}</span></td>
              <td>{{ row.latency_ms }}ms</td>
              <td><button class="btn btn-outline btn-sm" @click="showReplay(String(row.id))">回放</button></td>
            </tr>
          </tbody>
        </table>
        <div v-if="details.length === 0" class="empty small">暂无明细</div>
      </div>
    </template>

    <BaseModal v-if="replayData" title="请求回放" wide hide-footer @close="replayData = null">
      <pre style="white-space: pre-wrap; font-size: 12px; max-height: 60vh; overflow: auto">{{ JSON.stringify(replayData, null, 2) }}</pre>
    </BaseModal>
  </div>
</template>
