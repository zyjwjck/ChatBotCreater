<script setup lang="ts">
import { onMounted, ref } from 'vue';
import { useRouter } from 'vue-router';
import { api } from '@/api/client';
import type { AppTemplate } from '@/api/types';
import { showToast } from '@/composables/useToast';

const router = useRouter();
const templates = ref<AppTemplate[]>([]);
const loading = ref(true);
const applying = ref<string | null>(null);
const customName = ref<Record<string, string>>({});

async function load(): Promise<void> {
  loading.value = true;
  try {
    templates.value = await api<AppTemplate[]>('/api/app-templates');
  } catch (error) {
    showToast(error instanceof Error ? error.message : '加载模板失败', 'error');
  } finally {
    loading.value = false;
  }
}

async function apply(template: AppTemplate): Promise<void> {
  applying.value = template.id;
  try {
    const name = customName.value[template.id]?.trim();
    const body = new URLSearchParams();
    if (name) body.append('name', name);
    const bot = await api<{ id: string }>(`/api/app-templates/${template.id}/apply`, {
      method: 'POST',
      body: Object.fromEntries(body),
    });
    showToast('已从模板创建应用', 'success');
    router.push(`/apps/${bot.id}/config`);
  } catch (error) {
    showToast(error instanceof Error ? error.message : '创建失败', 'error');
  } finally {
    applying.value = null;
  }
}

onMounted(load);
</script>

<template>
  <div>
    <div class="page-header">
      <h1>应用模板</h1>
      <p>从一个完整应用模板开始，快速创建包含意图与任务逻辑的 ChatBot</p>
    </div>

    <div v-if="loading" class="card">加载中...</div>
    <div v-else class="app-grid">
      <div v-for="template in templates" :key="template.id" class="app-card">
        <div class="between">
          <div class="app-icon">{{ template.icon || template.name.slice(0, 1) }}</div>
          <span class="badge badge-draft">应用模板</span>
        </div>
        <div class="app-name">{{ template.name }}</div>
        <div class="app-desc">{{ template.description }}</div>
        <div class="small muted mb-16">
          预置 {{ template.scenes?.length || 0 }} 个意图 ·
          {{ template.config?.intent_recognition_mode === 'multi' ? '多选多命中' : '单选互斥' }}
        </div>
        <div class="mb-16">
          <div v-for="(scene, i) in template.scenes" :key="i" class="small muted" style="padding: 2px 0">
            · {{ scene.name }} <span class="muted">({{ scene.task_type === 'rag' ? 'RAG' : '对话' }})</span>
          </div>
        </div>
        <div class="form-item">
          <input v-model="customName[template.id]" class="input" :placeholder="`应用名称（默认：${template.name}）`" />
        </div>
        <button class="btn btn-primary btn-sm" :disabled="applying === template.id" @click="apply(template)">
          {{ applying === template.id ? '创建中...' : '使用此模板创建' }}
        </button>
      </div>
    </div>
  </div>
</template>
