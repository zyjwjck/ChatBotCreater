<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue';
import { api } from '@/api/client';
import type { LLMModel, ModelType } from '@/api/types';
import { showToast } from '@/composables/useToast';
import { askConfirm } from '@/composables/useConfirm';
import BaseModal from '@/components/BaseModal.vue';

const tabs: { key: ModelType; label: string; hint: string }[] = [
  { key: 'llm', label: 'LLM 大模型', hint: '对话生成、意图识别、Agent 推理' },
  { key: 'embedding', label: 'Embedding 嵌入模型', hint: '文本向量化，用于知识库检索' },
  { key: 'rerank', label: 'Rerank 重排模型', hint: '对检索结果二次排序，提升精度' },
];

const activeType = ref<ModelType>('llm');
const models = ref<LLMModel[]>([]);
const loading = ref(false);
const showCreate = ref(false);

const form = ref({
  name: '',
  base_url: '',
  model_name: '',
  api_key: '',
  model_type: 'llm' as ModelType,
  supports_vision: false,
});

const currentHint = computed(() => tabs.find((t) => t.key === activeType.value)?.hint ?? '');
const isLLM = computed(() => form.value.model_type === 'llm');

async function load(): Promise<void> {
  loading.value = true;
  try {
    const all = await api<LLMModel[]>('/api/models');
    models.value = all.sort((a, b) => (a.model_type.localeCompare(b.model_type)));
  } catch (error) {
    showToast(error instanceof Error ? error.message : '加载失败', 'error');
  } finally {
    loading.value = false;
  }
}

const filteredModels = computed(() =>
  models.value.filter((m) => m.model_type === activeType.value),
);

function switchTab(type: ModelType): void {
  activeType.value = type;
}

function openCreate(): void {
  form.value = {
    name: '',
    base_url: '',
    model_name: '',
    api_key: '',
    model_type: activeType.value,
    supports_vision: false,
  };
  showCreate.value = true;
}

watch(() => form.value.model_type, (t) => {
  if (t !== 'llm') form.value.supports_vision = false;
});

async function createModel(): Promise<void> {
  if (!form.value.name || !form.value.base_url || !form.value.model_name || !form.value.api_key) {
    showToast('请填写全部字段', 'error');
    return;
  }
  try {
    await api('/api/models', {
      method: 'POST',
      body: { ...form.value },
    });
    showCreate.value = false;
    await load();
    showToast('模型已添加', 'success');
  } catch (error) {
    showToast(error instanceof Error ? error.message : '添加失败', 'error');
  }
}

async function removeModel(model: LLMModel): Promise<void> {
  if (!await askConfirm(`确认删除模型「${model.name}」？`, '删除模型')) return;
  try {
    await api(`/api/models/${model.id}`, { method: 'DELETE' });
    await load();
    showToast('已删除', 'success');
  } catch (error) {
    showToast(error instanceof Error ? error.message : '删除失败', 'error');
  }
}

onMounted(load);
</script>

<template>
  <div>
    <div class="page-header between">
      <div>
        <h1>模型管理</h1>
        <p>接入兼容 OpenAI 协议的模型服务，按场景绑定使用</p>
      </div>
      <button class="btn btn-primary" @click="openCreate">+ 添加模型</button>
    </div>

    <!-- Tabs -->
    <div class="tabs">
      <button
        v-for="tab in tabs"
        :key="tab.key"
        class="tab"
        :class="{ active: activeType === tab.key }"
        @click="switchTab(tab.key)"
      >
        {{ tab.label }}
      </button>
    </div>

    <!-- Content -->
    <div v-if="loading" class="card">加载中...</div>
    <div v-else-if="filteredModels.length === 0" class="card empty">
      <div class="empty-title">尚未配置{{ tabs.find((t) => t.key === activeType)!.label }}</div>
      <div class="mb-16">{{ currentHint }}</div>
      <button class="btn btn-primary" @click="openCreate">添加模型</button>
    </div>
    <div v-else class="card">
      <table class="table">
        <thead>
          <tr>
            <th>名称</th>
            <th>Base URL</th>
            <th>模型标识</th>
            <th v-if="activeType === 'llm'">特性</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="model in filteredModels" :key="model.id">
            <td style="font-weight: 600">{{ model.name }}</td>
            <td class="small muted">{{ model.base_url }}</td>
            <td><span class="badge">{{ model.model_name }}</span></td>
            <td v-if="activeType === 'llm'">
              <span v-if="model.supports_vision" class="badge" style="background:#ecfdf5;color:#047857">Vision</span>
              <span v-else class="muted small">—</span>
            </td>
            <td>
              <button class="btn btn-ghost btn-sm" @click="removeModel(model)">删除</button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- Create Modal -->
    <BaseModal
      v-if="showCreate"
      title="添加模型"
      confirm-text="添加"
      @close="showCreate = false"
      @confirm="createModel"
    >
      <div class="form-item">
        <label class="form-label">模型类型</label>
        <select v-model="form.model_type" class="select">
          <option value="llm">LLM 大模型（对话/推理）</option>
          <option value="embedding">Embedding 嵌入模型</option>
          <option value="rerank">Rerank 重排模型</option>
        </select>
      </div>
      <div class="form-item">
        <label class="form-label">显示名称</label>
        <input v-model="form.name" class="input" placeholder="例如：GPT-4o" />
      </div>
      <div class="form-item">
        <label class="form-label">Base URL</label>
        <input v-model="form.base_url" class="input" placeholder="https://api.openai.com/v1" />
      </div>
      <div class="form-item">
        <label class="form-label">模型标识</label>
        <input v-model="form.model_name" class="input" placeholder="gpt-4o" />
      </div>
      <div class="form-item">
        <label class="form-label">API Key</label>
        <input v-model="form.api_key" class="input" type="password" />
        <div class="form-hint">密钥仅用于服务端调用，不会展示在前端。</div>
      </div>
      <div v-if="isLLM" class="form-item">
        <label class="switch">
          <input v-model="form.supports_vision" type="checkbox" />
          支持视觉输入（多模态）
        </label>
        <div class="form-hint">勾选后表示该模型可以处理图片输入。</div>
      </div>
    </BaseModal>
  </div>
</template>

<style scoped>
.tabs {
  display: flex;
  gap: 4px;
  margin-bottom: 16px;
  border-bottom: 1px solid #e5e7eb;
}
.tab {
  padding: 10px 18px;
  font-size: 14px;
  font-weight: 500;
  color: #6b7280;
  background: none;
  border: none;
  border-bottom: 2px solid transparent;
  cursor: pointer;
  transition: color 0.15s, border-color 0.15s;
}
.tab:hover {
  color: #111827;
}
.tab.active {
  color: #2563eb;
  border-bottom-color: #2563eb;
}
</style>
