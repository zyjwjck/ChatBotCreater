<script setup lang="ts">
import { onMounted, ref } from 'vue';
import { useRouter } from 'vue-router';
import { api } from '@/api/client';
import type { Bot, DashboardData } from '@/api/types';
import { showToast } from '@/composables/useToast';
import BaseModal from '@/components/BaseModal.vue';

const router = useRouter();
const dashboard = ref<DashboardData>({});
const bots = ref<Bot[]>([]);
const loading = ref(true);
const showCreate = ref(false);
const newName = ref('');
const newDesc = ref('');

async function load(): Promise<void> {
  loading.value = true;
  try {
    const [stats, list] = await Promise.all([
      api<DashboardData>('/api/analytics/dashboard?time_range=7d'),
      api<Bot[]>('/api/chatbots'),
    ]);
    dashboard.value = stats;
    bots.value = list;
  } catch (error) {
    showToast(error instanceof Error ? error.message : '加载失败', 'error');
  } finally {
    loading.value = false;
  }
}

async function createBot(): Promise<void> {
  if (!newName.value.trim()) {
    showToast('请输入名称', 'error');
    return;
  }
  try {
    const bot = await api<{ id: string }>('/api/chatbots', {
      method: 'POST',
      body: { name: newName.value.trim(), description: newDesc.value, config: { rag_preset: 'standard' } },
    });
    showCreate.value = false;
    showToast('创建成功', 'success');
    router.push(`/apps/${bot.id}/config`);
  } catch (error) {
    showToast(error instanceof Error ? error.message : '创建失败', 'error');
  }
}

const statCards = [
  { key: 'total_messages', label: '消息总数', icon: '✉' },
  { key: 'unique_users', label: '活跃用户', icon: '◎' },
  { key: 'success_rate', label: '成功率', icon: '↗' },
];

onMounted(load);
</script>

<template>
  <div>
    <div class="page-header between">
      <div>
        <h1>工作台</h1>
        <p>近 7 天平台运行情况与应用概览</p>
      </div>
      <button class="btn btn-primary" @click="showCreate = true">+ 新建 ChatBot</button>
    </div>

    <div v-if="loading" class="card">加载中...</div>
    <template v-else>
      <div class="grid-3 mb-16">
        <div v-for="card in statCards" :key="card.key" class="card stat-card">
          <div class="between">
            <span class="stat-label">{{ card.label }}</span>
            <span class="muted">{{ card.icon }}</span>
          </div>
          <div class="stat-value">
            {{ card.key === 'success_rate'
              ? (Number(dashboard[card.key] ?? 0) * 100).toFixed(1) + '%'
              : (dashboard[card.key] ?? 0) }}
          </div>
          <div class="stat-delta">近 7 天</div>
        </div>
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="card-title between">
            <span>我的应用</span>
            <RouterLink to="/apps" class="small">查看全部 →</RouterLink>
          </div>
          <div v-if="bots.length === 0" class="empty">
            <div class="empty-title">还没有应用</div>
            <button class="btn btn-primary" @click="showCreate = true">创建第一个 ChatBot</button>
          </div>
          <div v-else v-for="bot in bots.slice(0, 5)" :key="bot.id" class="kv-row">
            <span>{{ bot.name }}</span>
            <span class="badge" :class="'badge-' + bot.publish_status">{{ bot.publish_status }}</span>
          </div>
        </div>
        <div class="card">
          <div class="card-title">快速开始</div>
          <div class="col">
            <RouterLink to="/apps" class="nav-item"><span class="nav-icon">◈</span> 创建并配置 ChatBot</RouterLink>
            <RouterLink to="/knowledge" class="nav-item"><span class="nav-icon">▤</span> 导入知识库文档</RouterLink>
            <RouterLink to="/models" class="nav-item"><span class="nav-icon">⚙</span> 接入模型供应商</RouterLink>
            <RouterLink to="/workspace" class="nav-item"><span class="nav-icon">♙</span> 邀请团队成员</RouterLink>
          </div>
        </div>
      </div>
    </template>

    <BaseModal
      v-if="showCreate"
      title="创建 ChatBot"
      confirm-text="创建"
      @close="showCreate = false"
      @confirm="createBot"
    >
      <div class="form-item">
        <label class="form-label">名称</label>
        <input v-model="newName" class="input" placeholder="例如：客服助手" />
      </div>
      <div class="form-item">
        <label class="form-label">描述</label>
        <textarea v-model="newDesc" class="textarea" placeholder="这个机器人用来做什么？"></textarea>
      </div>
    </BaseModal>
  </div>
</template>
