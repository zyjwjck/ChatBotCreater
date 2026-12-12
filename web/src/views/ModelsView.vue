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
const saving = ref(false);
const showForm = ref(false);
const editingId = ref<string | null>(null);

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
const modalTitle = computed(() => editingId.value ? '修改模型' : '添加模型');
const modalConfirmText = computed(() => editingId.value ? '保存' : '添加');

async function load(): Promise<void> {
  loading.value = true;
  try {
    const all = await api<(LLMModel & { enabled?: boolean })[]>('/api/models');
    models.value = all
      .map((m) => ({ ...m, enabled: m.enabled ?? true }))
      .sort((a, b) => (a.model_type.localeCompare(b.model_type)));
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
  editingId.value = null;
  form.value = {
    name: '',
    base_url: '',
    model_name: '',
    api_key: '',
    model_type: activeType.value,
    supports_vision: false,
  };
  showForm.value = true;
}

function openEdit(model: LLMModel): void {
  editingId.value = model.id;
  form.value = {
    name: model.name,
    base_url: model.base_url,
    model_name: model.model_name,
    api_key: '',
    model_type: model.model_type as ModelType,
    supports_vision: !!model.supports_vision,
  };
  showForm.value = true;
}

watch(() => form.value.model_type, (t) => {
  if (t !== 'llm') form.value.supports_vision = false;
});

async function submitForm(): Promise<void> {
  if (!form.value.name || !form.value.base_url || !form.value.model_name) {
    showToast('请填写名称、Base URL、模型标识', 'error');
    return;
  }
  if (!editingId.value && !form.value.api_key) {
    showToast('请填写 API Key', 'error');
    return;
  }
  saving.value = true;
  try {
    const body: Record<string, unknown> = {
      name: form.value.name.trim(),
      base_url: form.value.base_url.trim(),
      model_name: form.value.model_name.trim(),
      model_type: form.value.model_type,
      supports_vision: form.value.supports_vision,
    };
    if (form.value.api_key) body.api_key = form.value.api_key;
    if (editingId.value) {
      await api(`/api/models/${editingId.value}`, { method: 'PUT', body });
      showToast('已保存', 'success');
    } else {
      await api('/api/models', { method: 'POST', body });
      showToast('模型已添加', 'success');
    }
    showForm.value = false;
    await load();
  } catch (error) {
    showToast(error instanceof Error ? error.message : '保存失败', 'error');
  } finally {
    saving.value = false;
  }
}

async function toggleEnabled(model: LLMModel): Promise<void> {
  try {
    await api(`/api/models/${model.id}`, {
      method: 'PUT',
      body: { enabled: !(model as LLMModel & { enabled?: boolean }).enabled },
    });
    showToast((model as LLMModel & { enabled?: boolean }).enabled ? '已停用' : '已启用', 'success');
    await load();
  } catch (error) {
    showToast(error instanceof Error ? error.message : '操作失败', 'error');
  }
}

async function testModel(model: LLMModel & { enabled?: boolean }): Promise<void> {
  showToast('测试中，请稍候...', 'info');
  try {
    const result = await api<{ ok: boolean; latency_ms?: number; error?: string }>(`/api/models/${model.id}/test`, {
      method: 'POST',
      body: {},
    });
    if (result.ok) {
      showToast(`连通正常（${result.latency_ms ?? '?'}ms）`, 'success');
    } else {
      showToast(`测试失败：${result.error || '未知原因'}`, 'error');
    }
  } catch (error) {
    showToast(error instanceof Error ? error.message : '测试请求失败', 'error');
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
            <th>状态</th>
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
              <span
                class="badge"
                :style="{ background: (model as any).enabled !== false ? '#ecfdf5' : '#f3f4f6', color: (model as any).enabled !== false ? '#047857' : '#6b7280' }"
              >
                {{ (model as any).enabled !== false ? '启用' : '停用' }}
              </span>
            </td>
            <td>
              <button
                class="btn btn-ghost btn-sm"
                :style="(model as any).enabled !== false ? 'color:#b45309' : 'color:#047857'"
                @click="toggleEnabled(model)"
              >
                {{ (model as any).enabled !== false ? '停用' : '启用' }}
              </button>
              <button class="btn btn-ghost btn-sm" @click="testModel(model)">测试</button>
              <button class="btn btn-ghost btn-sm" @click="openEdit(model)">修改</button>
              <button class="btn btn-ghost btn-sm" @click="removeModel(model)">删除</button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- Create / Edit Modal -->
    <BaseModal
      v-if="showForm"
      :title="modalTitle"
      :confirm-text="modalConfirmText"
      :confirm-disabled="saving"
      @close="showForm = false"
      @confirm="submitForm"
    >
      <div class="form-item">
        <label class="form-label">模型类型</label>
        <select v-model="form.model_type" class="select" :disabled="!!editingId">
          <option value="llm">LLM 大模型（对话/推理）</option>
          <option value="embedding">Embedding 嵌入模型</option>
          <option value="rerank">Rerank 重排模型</option>
        </select>
        <div v-if="editingId" class="form-hint">修改模型后如需更换类型，请删除后重新添加。</div>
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
        <label class="form-label">API Key {{ editingId ? '（留空则保持不变）' : '' }}</label>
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
