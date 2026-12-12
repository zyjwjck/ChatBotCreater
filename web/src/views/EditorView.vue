<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { api } from '@/api/client';
import type {
  Bot, Scene, LLMModel, KnowledgeBase, Tool, ChatMessage,
  TaskType, IntentRecognitionMode, AggregationMode,
} from '@/api/types';
import { showToast } from '@/composables/useToast';
import { askConfirm } from '@/composables/useConfirm';
import BaseModal from '@/components/BaseModal.vue';

const MAX_INTENTS = 10;
const wizardSteps = ['基本信息', '设置意图/场景', '任务处理逻辑', '其他设置'];

interface SceneToolBinding {
  id: string;
  tool_id: string;
  name?: string;
  enabled?: boolean;
}

interface EditorIntent {
  key: string;
  id: string | null;
  name: string;
  description: string;
  taskType: TaskType;
  systemPrompt: string;
  kbId: string;
  llmModelId: string;
  isFallback: boolean;
  toolIds: string[];
  bindings: SceneToolBinding[];
}

const route = useRoute();
const router = useRouter();
const botId = computed(() => String(route.params.botId));

const loading = ref(true);
const saving = ref(false);
const bot = ref<Bot | null>(null);
const models = ref<LLMModel[]>([]);
const knowledgeBases = ref<KnowledgeBase[]>([]);
const tools = ref<Tool[]>([]);
const intents = ref<EditorIntent[]>([]);
const removedSceneIds = ref<string[]>([]);
const extraConfig = ref<Record<string, unknown>>({});

const editStep = ref(1);
const activeStep3Intent = ref(0);
const editingIntentIndex = ref<number | null>(null);
const editingIntentDraft = ref<EditorIntent | null>(null);
let intentKeySeed = 0;

const form = ref({
  name: '',
  description: '',
  intentMode: 'single' as IntentRecognitionMode,
  intentInstructions: '',
  aggregationMode: 'concatenate' as AggregationMode,
  ragPreset: 'standard',
  agentRagEnabled: false,
  suggestionEnabled: false,
  handoffEnabled: false,
  handoffWaitTime: 60,
  sensitiveWords: '',
  sensitiveInputPolicy: 'pass',
  sensitiveOutputPolicy: 'pass',
});

const trialMessages = ref<ChatMessage[]>([]);
const trialInput = ref('');
const trialLoading = ref(false);
const trialDebug = ref('');
const trialExpanded = ref(true);

const stepHint = computed(() => {
  switch (editStep.value) {
    case 1: return '第一步：修改机器人名称、用途与意图识别模式';
    case 2: return '第二步：维护意图分类名称、描述与兜底场景';
    case 3: return '第三步：为每个意图配置任务逻辑、模型、知识库与工具';
    default: return '第四步：配置敏感词策略及其他高级选项，统一保存修改';
  }
});

function newIntent(): EditorIntent {
  intentKeySeed += 1;
  return {
    key: `new-${Date.now()}-${intentKeySeed}`,
    id: null,
    name: '',
    description: '',
    taskType: 'chat',
    systemPrompt: '',
    kbId: '',
    llmModelId: '',
    isFallback: false,
    toolIds: [],
    bindings: [],
  };
}

async function load(showLoading = true): Promise<void> {
  if (showLoading) loading.value = true;
  try {
    const [botData, sceneData, modelData, kbData, toolData] = await Promise.all([
      api<Bot>(`/api/chatbots/${botId.value}`),
      api<Scene[]>(`/api/chatbots/${botId.value}/scenes`),
      api<LLMModel[]>('/api/models?type=llm'),
      api<KnowledgeBase[]>('/api/knowledge-bases'),
      api<Tool[]>('/api/tools'),
    ]);

    const loadedIntents = await Promise.all(sceneData.map(async (scene) => {
      let bindings: SceneToolBinding[] = [];
      try {
        bindings = await api<SceneToolBinding[]>(`/api/scenes/${scene.id}/tools`);
      } catch {
        bindings = [];
      }
      return {
        key: scene.id,
        id: scene.id,
        name: scene.name || '',
        description: scene.description || '',
        taskType: (scene.task_type || 'chat') as TaskType,
        systemPrompt: scene.system_prompt || '',
        kbId: scene.kb_id || '',
        llmModelId: scene.llm_model_id || '',
        isFallback: !!scene.is_fallback,
        toolIds: bindings.filter((b) => b.enabled !== false).map((b) => b.tool_id),
        bindings,
      } satisfies EditorIntent;
    }));

    bot.value = botData;
    models.value = modelData;
    knowledgeBases.value = kbData;
    tools.value = toolData;
    intents.value = loadedIntents;
    removedSceneIds.value = [];

    const rawConfig = botData.draft_config || botData.config || {};
    const legacyMulti = Boolean(
      rawConfig.allow_multi_intent || rawConfig.allow_multi_scene || rawConfig.allow_multi_task
    );
    extraConfig.value = { ...rawConfig };
    form.value = {
      name: botData.name || '',
      description: botData.description || '',
      intentMode: rawConfig.intent_recognition_mode || (legacyMulti ? 'multi' : 'single'),
      intentInstructions: String(rawConfig.intent_instructions || ''),
      aggregationMode: (rawConfig.aggregation_mode as AggregationMode) || 'concatenate',
      ragPreset: String(rawConfig.rag_preset || 'standard'),
      agentRagEnabled: !!rawConfig.agent_rag_enabled,
      suggestionEnabled: !!rawConfig.suggestion_enabled,
      handoffEnabled: !!rawConfig.handoff_enabled,
      handoffWaitTime: Number(rawConfig.handoff_wait_time ?? 60),
      sensitiveWords: Array.isArray(rawConfig.sensitive_words)
        ? (rawConfig.sensitive_words as string[]).join(',')
        : '',
      sensitiveInputPolicy: String(rawConfig.sensitive_input_policy || 'pass'),
      sensitiveOutputPolicy: String(rawConfig.sensitive_output_policy || 'pass'),
    };

    const preferred = loadedIntents.findIndex((i) => !i.isFallback);
    activeStep3Intent.value = preferred >= 0 ? preferred : 0;
  } catch (error) {
    showToast(error instanceof Error ? error.message : '加载失败', 'error');
  } finally {
    if (showLoading) loading.value = false;
  }
}

function buildConfig(): Record<string, unknown> {
  return {
    ...extraConfig.value,
    intent_recognition_mode: form.value.intentMode,
    intent_instructions: form.value.intentInstructions,
    aggregation_mode: form.value.aggregationMode,
    rag_preset: form.value.ragPreset,
    agent_rag_enabled: form.value.agentRagEnabled,
    suggestion_enabled: form.value.suggestionEnabled,
    handoff_enabled: form.value.handoffEnabled,
    handoff_wait_time: form.value.handoffWaitTime,
    sensitive_words: form.value.sensitiveWords
      .split(',').map((w) => w.trim()).filter(Boolean),
    sensitive_input_policy: form.value.sensitiveInputPolicy,
    sensitive_output_policy: form.value.sensitiveOutputPolicy,
  };
}

function stepError(step: number): string | null {
  if (step === 1 && !form.value.name.trim()) return '请输入机器人名称';
  if (step === 2) {
    if (intents.value.length < 1) return '至少设置一种意图';
    for (const [i, intent] of intents.value.entries()) {
      if (!intent.name.trim()) return `请填写第 ${i + 1} 个意图的分类名称`;
      if (!intent.description.trim()) return `请填写第 ${i + 1} 个意图的描述`;
    }
    const names = intents.value.map((i) => i.name.trim());
    if (new Set(names).size !== names.length) return '意图名称不能重复';
    const fallbackCount = intents.value.filter((i) => i.isFallback).length;
    if (fallbackCount !== 1) return '请设置且只设置一个兜底场景';
  }
  if (step === 3) {
    for (const [i, intent] of intents.value.entries()) {
      if (intent.taskType === 'rag' && !intent.kbId) {
        return `请为第 ${i + 1} 个意图选择知识库`;
      }
    }
  }
  return null;
}

function jumpToStep(target: number): void {
  if (target <= editStep.value) {
    editStep.value = target;
    return;
  }
  for (let step = editStep.value; step < target; step += 1) {
    const error = stepError(step);
    if (error) {
      showToast(`请先完成第 ${step} 步：${error}`, 'error');
      return;
    }
  }
  editStep.value = target;
}

function nextStep(): void {
  const error = stepError(editStep.value);
  if (error) {
    showToast(error, 'error');
    return;
  }
  if (editStep.value < 4) editStep.value += 1;
}

function prevStep(): void {
  if (editStep.value > 1) editStep.value -= 1;
}

function openEditIntent(index: number): void {
  editingIntentIndex.value = index;
  editingIntentDraft.value = {
    ...intents.value[index],
    toolIds: [...intents.value[index].toolIds],
    bindings: [...intents.value[index].bindings],
  };
}

function saveEditIntent(): void {
  if (editingIntentDraft.value && editingIntentIndex.value !== null) {
    const index = editingIntentIndex.value;
    if (editingIntentDraft.value.isFallback) setFallback(index);
    intents.value[index] = {
      ...editingIntentDraft.value,
      toolIds: [...editingIntentDraft.value.toolIds],
      bindings: [...editingIntentDraft.value.bindings],
    };
  }
  editingIntentIndex.value = null;
  editingIntentDraft.value = null;
}

function cancelEditIntent(): void {
  editingIntentIndex.value = null;
  editingIntentDraft.value = null;
}

function addIntent(): void {
  if (intents.value.length >= MAX_INTENTS) {
    showToast(`最多只能设置 ${MAX_INTENTS} 种意图`, 'error');
    return;
  }
  intents.value.push(newIntent());
}

async function removeIntent(index: number): Promise<void> {
  const intent = intents.value[index];
  if (intent.id && !await askConfirm(`确认删除意图「${intent.name}」？点击底部保存后生效。`, '删除意图')) {
    return;
  }
  if (intent.id) removedSceneIds.value.push(intent.id);
  intents.value.splice(index, 1);
  if (activeStep3Intent.value >= intents.value.length) {
    activeStep3Intent.value = Math.max(0, intents.value.length - 1);
  }
}

function setFallback(index: number): void {
  intents.value.forEach((intent, i) => {
    intent.isFallback = i === index;
  });
}

function onToolToggle(index: number, toolId: string, event: Event): void {
  const checked = (event.target as HTMLInputElement).checked;
  const ids = intents.value[index].toolIds;
  const position = ids.indexOf(toolId);
  if (checked && position < 0) ids.push(toolId);
  if (!checked && position >= 0) ids.splice(position, 1);
}

async function saveAll(): Promise<void> {
  for (let step = 1; step <= 3; step += 1) {
    const error = stepError(step);
    if (error) {
      editStep.value = step;
      showToast(error, 'error');
      return;
    }
  }

  saving.value = true;
  try {
    const result = await api<{ config_version: number }>(`/api/chatbots/${botId.value}`, {
      method: 'PUT',
      body: {
        name: form.value.name.trim(),
        description: form.value.description,
        config: buildConfig(),
      },
    });

    for (const sceneId of removedSceneIds.value) {
      await api(`/api/scenes/${sceneId}`, { method: 'DELETE' });
    }
    removedSceneIds.value = [];

    for (const intent of intents.value) {
      const body = {
        name: intent.name.trim(),
        description: intent.description.trim(),
        system_prompt: intent.systemPrompt,
        task_type: intent.taskType,
        llm_model_id: intent.llmModelId || null,
        kb_id: intent.taskType === 'rag' ? (intent.kbId || null) : null,
        is_fallback: intent.isFallback,
      };

      let sceneId = intent.id;
      if (!sceneId) {
        const created = await api<{ id: string }>(`/api/chatbots/${botId.value}/scenes`, {
          method: 'POST',
          body,
        });
        sceneId = created.id;
        intent.id = created.id;
      } else {
        await api(`/api/scenes/${sceneId}`, { method: 'PUT', body });
      }

      const removedBindings = intent.bindings.filter(
        (binding) => !intent.toolIds.includes(binding.tool_id)
      );
      for (const binding of removedBindings) {
        await api(`/api/scene-tools/${binding.id}`, { method: 'DELETE' });
      }
      intent.bindings = intent.bindings.filter(
        (binding) => intent.toolIds.includes(binding.tool_id)
      );

      const boundToolIds = intent.bindings.map((binding) => binding.tool_id);
      for (const toolId of intent.toolIds) {
        if (boundToolIds.includes(toolId)) continue;
        const created = await api<{ id: string }>(`/api/scenes/${sceneId}/tools`, {
          method: 'POST',
          body: { tool_id: toolId, enabled: true },
        });
        intent.bindings.push({ id: created.id, tool_id: toolId, enabled: true });
      }
    }

    if (bot.value) bot.value.config_version = result.config_version;
    showToast('所有修改已保存', 'success');
    await load(false);
  } catch (error) {
    showToast(error instanceof Error ? error.message : '保存失败', 'error');
  } finally {
    saving.value = false;
  }
}

async function sendTrial(): Promise<void> {
  const message = trialInput.value.trim();
  if (!message) return;
  trialInput.value = '';
  trialMessages.value.push({ role: 'user', content: message });
  trialLoading.value = true;
  try {
    const draftScenes = intents.value.map((intent) => ({
      id: intent.id || intent.key,
      name: intent.name,
      description: intent.description,
      system_prompt: intent.systemPrompt,
      task_type: intent.taskType,
      llm_model_id: intent.llmModelId || null,
      kb_id: intent.kbId || null,
      is_fallback: intent.isFallback,
    }));
    const result = await api<Record<string, unknown>>(`/api/trial/${botId.value}`, {
      method: 'POST',
      body: {
        message,
        draft_config: buildConfig(),
        draft_scenes: draftScenes,
      },
    });
    trialMessages.value.push({
      role: 'assistant',
      content: String(result.response || '无响应'),
      debug: result,
    });
    trialDebug.value = JSON.stringify({
      matched_scenes: result.matched_scenes,
      scores: result.scores,
      selected_model: result.selected_model,
      rag_sources: result.rag_sources,
      tool_calls: result.tool_calls,
      events: result.events,
    }, null, 2);
  } catch (error) {
    trialMessages.value.push({
      role: 'assistant',
      content: `出错了：${error instanceof Error ? error.message : '未知错误'}`,
    });
  } finally {
    trialLoading.value = false;
  }
}

onMounted(() => { void load(); });
</script>

<template>
  <div>
    <template v-if="loading">
      <div class="card">加载中...</div>
    </template>
    <template v-else-if="bot">
      <div class="page-header between">
        <div class="row">
          <button class="btn btn-outline btn-sm" @click="router.push('/apps')">← 返回列表</button>
          <div>
            <h1 style="display:inline;margin-left:8px">{{ form.name || bot.name }}</h1>
            <p>{{ stepHint }} · 配置版本 v{{ bot.config_version }}</p>
          </div>
        </div>
        <div class="row">
          <button class="btn btn-outline" @click="trialExpanded = !trialExpanded">
            {{ trialExpanded ? '收起试运行' : '试运行' }}
          </button>
          <button class="btn btn-primary" @click="router.push(`/apps/${botId}/publish`)">去发布</button>
        </div>
      </div>

      <div class="editor-workspace">
        <div class="card editor-main">
          <div class="wizard-steps mb-24">
            <div
              v-for="(step, index) in wizardSteps"
              :key="step"
              class="wizard-step"
              :class="{ active: editStep === index + 1, done: editStep > index + 1 }"
              @click="jumpToStep(index + 1)"
            >{{ index + 1 }}. {{ step }}</div>
          </div>

          <!-- 第一步：基本信息 -->
          <template v-if="editStep === 1">
            <div class="form-item">
              <label class="form-label">机器人名称</label>
              <input v-model="form.name" class="input" placeholder="例如：售后客服助手" />
            </div>
            <div class="form-item">
              <label class="form-label">用途描述</label>
              <textarea v-model="form.description" class="textarea" placeholder="简单描述这个 ChatBot 的用途"></textarea>
            </div>
            <div class="form-item">
              <label class="form-label">意图识别模式</label>
              <label class="switch">
                <input v-model="form.intentMode" type="radio" name="editorIntentMode" value="single" />
                单选互斥 —— 只识别一种意图
              </label>
              <label class="switch">
                <input v-model="form.intentMode" type="radio" name="editorIntentMode" value="multi" />
                多选多命中 —— 可同时识别多种意图
              </label>
            </div>
            <div v-if="form.intentMode === 'multi'" class="form-item">
              <label class="form-label">多命中聚合方式</label>
              <select v-model="form.aggregationMode" class="select">
                <option v-if="form.aggregationMode === 'primary_with_supplement'" value="primary_with_supplement">主意图 + 补充（当前配置）</option>
                <option value="concatenate">直接拼接</option>
                <option value="summarize">模型汇总</option>
              </select>
              <div class="form-hint">多选多命中模式下，多个意图分支的回答如何合并。</div>
            </div>
          </template>

          <!-- 第二步：意图列表 -->
          <template v-else-if="editStep === 2">
            <div class="form-item">
              <label class="form-label">分类指令（可选）</label>
              <textarea v-model="form.intentInstructions" class="textarea" style="min-height:60px" placeholder="补充分类规则，例如：边界模糊时优先归到第一个意图"></textarea>
            </div>

            <div class="between mb-16 mt-16">
              <div class="small muted">已设置 {{ intents.length }} / {{ MAX_INTENTS }} 种意图</div>
              <button class="btn btn-outline btn-sm" :disabled="intents.length >= MAX_INTENTS" @click="addIntent">+ 添加意图</button>
            </div>

            <table class="table">
              <thead>
                <tr>
                  <th style="width:48px">#</th>
                  <th>分类名称</th>
                  <th>描述预览</th>
                  <th style="width:100px">兜底</th>
                  <th style="width:140px">操作</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(intent, index) in intents" :key="intent.key">
                  <td style="color:#9ca3af">{{ index + 1 }}</td>
                  <td style="font-weight:600">{{ intent.name || '未命名' }}</td>
                  <td class="small muted" style="max-width:300px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{{ intent.description || '—' }}</td>
                  <td>
                    <input
                      type="radio"
                      :name="`editor-fallback-${editStep}`"
                      :checked="intent.isFallback"
                      @change="setFallback(index)"
                    />
                  </td>
                  <td>
                    <button class="btn btn-ghost btn-sm" @click="openEditIntent(index)">编辑</button>
                    <button class="btn btn-ghost btn-sm" :disabled="intents.length <= 1" @click="removeIntent(index)">删除</button>
                  </td>
                </tr>
              </tbody>
            </table>

            <BaseModal
              v-if="editingIntentIndex !== null && editingIntentDraft"
              :title="`编辑意图 ${editingIntentIndex + 1}`"
              confirm-text="保存"
              @close="cancelEditIntent()"
              @confirm="saveEditIntent()"
            >
              <div class="form-item">
                <label class="form-label">分类名称</label>
                <input v-model="editingIntentDraft.name" class="input" placeholder="例如：查订单" />
              </div>
              <div class="form-item">
                <label class="form-label">意图描述（分类依据）</label>
                <textarea v-model="editingIntentDraft.description" class="textarea" style="min-height:80px" placeholder="例如：用户咨询订单状态、物流进度或下单结果"></textarea>
                <div class="form-hint">大模型根据这段描述做语义分类，描述越清晰越稳定。</div>
              </div>
            </BaseModal>
          </template>

          <!-- 第三步：任务逻辑 -->
          <template v-else-if="editStep === 3">
            <div class="card" style="box-shadow:none;margin-bottom:20px">
              <b style="font-size:14px;color:#374151">全局设置</b>
              <div class="mt-8">
                <label class="switch">
                  <input v-model="form.agentRagEnabled" type="checkbox" /> 启用 Agent-RAG 多轮召回
                </label>
                <div class="form-hint">检索默认融合向量与中文 BM25 召回；重排取决于 RAG 预设与已配置的 rerank 模型。</div>
              </div>
            </div>

            <div style="display:flex;gap:24px">
              <div style="width:200px;flex-shrink:0">
                <div class="small muted mb-8">选择意图编辑</div>
                <div
                  v-for="(intent, index) in intents"
                  :key="intent.key"
                  class="wizard-side-tab"
                  :class="{ active: activeStep3Intent === index }"
                  @click="activeStep3Intent = index"
                >
                  <div style="font-size:12px;color:#9ca3af">意图 {{ index + 1 }}</div>
                  <div style="font-weight:500;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">
                    {{ intent.name || '未命名' }}
                  </div>
                  <div v-if="intent.isFallback" style="font-size:11px;color:#92400e;margin-top:2px">兜底场景</div>
                </div>
              </div>

              <div style="flex:1;min-width:0">
                <div v-if="intents[activeStep3Intent]" class="card" style="box-shadow:none">
                  <div class="between mb-12">
                    <b style="font-size:15px">
                      意图 {{ activeStep3Intent + 1 }}：{{ intents[activeStep3Intent].name || '未命名' }}
                    </b>
                  </div>

                  <div class="form-item">
                    <label class="form-label">任务逻辑</label>
                    <label class="switch">
                      <input v-model="intents[activeStep3Intent].taskType" type="radio" :name="`editor-task-${activeStep3Intent}`" value="chat" />
                      直接大模型对话 —— 按系统提示词直接生成回答
                    </label>
                    <label class="switch">
                      <input v-model="intents[activeStep3Intent].taskType" type="radio" :name="`editor-task-${activeStep3Intent}`" value="rag" />
                      RAG 知识库检索 —— 先从知识库召回，再生成回答
                    </label>
                  </div>

                  <div v-if="intents[activeStep3Intent].taskType === 'rag'" class="form-item">
                    <label class="form-label">绑定知识库</label>
                    <select v-model="intents[activeStep3Intent].kbId" class="select">
                      <option value="">请选择知识库</option>
                      <option v-for="kb in knowledgeBases" :key="kb.id" :value="kb.id">{{ kb.name }}</option>
                    </select>
                  </div>

                  <div class="form-item">
                    <label class="form-label">系统提示词</label>
                    <textarea v-model="intents[activeStep3Intent].systemPrompt" class="textarea" style="min-height:120px" placeholder="这一意图分支生成回答时使用的提示词"></textarea>
                  </div>

                  <div class="form-item">
                    <label class="form-label">绑定模型（可选）</label>
                    <select v-model="intents[activeStep3Intent].llmModelId" class="select">
                      <option value="">不选即沿用默认模型</option>
                      <option v-for="model in models" :key="model.id" :value="model.id">{{ model.name }}</option>
                    </select>
                  </div>

                  <div class="form-item">
                    <label class="form-label">绑定工具（可选）</label>
                    <div v-if="tools.length === 0" class="small muted">暂无可绑定的工具，请先到「工具与 MCP」页面注册。</div>
                    <div v-else style="display:flex;flex-direction:column;gap:4px">
                      <label v-for="tool in tools" :key="tool.id" class="switch" style="margin-bottom:2px">
                        <input
                          type="checkbox"
                          :checked="intents[activeStep3Intent].toolIds.includes(tool.id)"
                          @change="onToolToggle(activeStep3Intent, tool.id, $event)"
                        />
                        {{ tool.name }} <span class="small muted">（{{ tool.tool_type }}{{ tool.description ? ' · ' + tool.description : '' }}）</span>
                      </label>
                    </div>
                    <div class="form-hint">选择后，此意图分支在需要时会调用这些工具；工具变更在底部保存后生效。</div>
                  </div>
                </div>
              </div>
            </div>
          </template>

          <!-- 第四步：其他设置 -->
          <template v-else>
            <div class="card" style="box-shadow:none;margin-bottom:16px">
              <b style="font-size:14px;color:#374151">敏感词配置</b>
              <div class="form-item mt-8">
                <label class="form-label">敏感词（逗号分隔，可选）</label>
                <input v-model="form.sensitiveWords" class="input" placeholder="例如：退款、投诉" />
                <div class="form-hint">命中以下任意关键词时触发对应策略，不填则不做敏感处理。</div>
              </div>
              <div class="form-item">
                <label class="form-label">敏感输入策略</label>
                <select v-model="form.sensitiveInputPolicy" class="select">
                  <option value="pass">无 — 不做处理，直接放行</option>
                  <option value="block">拦截 — 命中敏感词直接返回拦截提示，不进入大模型</option>
                  <option value="mask">遮挡/脱敏 — 将敏感词替换为 * 后再送入大模型</option>
                </select>
              </div>
              <div class="form-item">
                <label class="form-label">敏感输出策略</label>
                <select v-model="form.sensitiveOutputPolicy" class="select">
                  <option value="pass">无 — 不做处理，直接返回</option>
                  <option value="block">拦截 — 命中敏感词直接返回空，不发送给用户</option>
                  <option value="mask">遮挡/脱敏 — 将敏感词替换为 * 后再发送</option>
                </select>
              </div>
            </div>

            <div class="card" style="box-shadow:none;margin-bottom:16px">
              <b style="font-size:14px;color:#374151">高级设置</b>
              <div class="form-item mt-8">
                <label class="form-label">RAG 检索预设</label>
                <select v-model="form.ragPreset" class="select">
                  <option value="standard">标准检索（推荐）</option>
                  <option value="deep">深度检索 + 重排</option>
                  <option value="fast">快速检索</option>
                </select>
                <div class="form-hint">深度：chunk 300 / top 10 / 重排；标准：chunk 500 / top 5；快速：chunk 800 / top 3</div>
              </div>
              <label class="switch"><input v-model="form.suggestionEnabled" type="checkbox" /> 启用问答联想</label>
              <label class="switch"><input v-model="form.handoffEnabled" type="checkbox" /> 启用人工介入</label>
              <div class="form-item">
                <label class="form-label">人工介入等待秒数</label>
                <input v-model.number="form.handoffWaitTime" class="input" type="number" min="0" />
              </div>
            </div>

            <div class="card" style="box-shadow:none">
              <b style="font-size:14px;color:#374151">配置预览</b>
              <div class="kv-row"><span class="kv-key">机器人名称</span><span>{{ form.name }}</span></div>
              <div class="kv-row"><span class="kv-key">意图数量</span><span>{{ intents.length }} 种</span></div>
              <div class="kv-row"><span class="kv-key">识别模式</span><span>{{ form.intentMode === 'multi' ? '多选多命中' : '单选互斥' }}</span></div>
              <div class="kv-row"><span class="kv-key">Agent-RAG</span><span>{{ form.agentRagEnabled ? '已启用' : '未启用' }}</span></div>
              <div class="kv-row"><span class="kv-key">敏感词</span><span>{{ form.sensitiveWords || '无' }}</span></div>
            </div>
          </template>

          <!-- 底部统一操作栏 -->
          <div class="between mt-24 pt-16" style="border-top:1px solid #e5e7eb">
            <button v-if="editStep > 1" class="btn btn-outline" @click="prevStep">← 上一步</button>
            <div v-else class="small muted">修改尚未保存时，请点击最后一步的「保存修改」</div>
            <div class="row" style="gap:8px">
              <button class="btn btn-ghost" @click="router.push('/apps')">取消</button>
              <button v-if="editStep < 4" class="btn btn-primary" @click="nextStep">下一步 →</button>
              <button v-else class="btn btn-primary" :disabled="saving" @click="saveAll">
                {{ saving ? '保存中...' : '保存修改' }}
              </button>
            </div>
          </div>
        </div>

        <!-- 右侧试运行（折叠时完全隐藏，由顶部按钮触发展开） -->
        <aside v-show="trialExpanded" class="card trial-panel">
          <header class="trial-header" @click="trialExpanded = false">
            <span>试运行</span>
            <span class="small muted">▼ 收起</span>
          </header>
          <div class="trial-body">
            <div class="chat-shell" style="height:420px">
              <div class="chat-header">{{ form.name || bot.name }} · 草稿配置</div>
              <div class="chat-messages">
                <div v-if="trialMessages.length === 0" class="muted small center">发送消息测试当前草稿配置</div>
                <div v-for="(message, index) in trialMessages" :key="index" class="chat-bubble" :class="message.role">
                  {{ message.content }}
                </div>
                <div v-if="trialLoading" class="small muted">思考中...</div>
              </div>
              <div class="chat-input">
                <input v-model="trialInput" placeholder="输入消息..." @keypress.enter="sendTrial" />
                <button class="btn btn-primary" :disabled="trialLoading" @click="sendTrial">发送</button>
              </div>
            </div>
            <div class="card mt-16" style="padding:12px">
              <div class="card-title small">调试信息</div>
              <pre class="small muted" style="white-space:pre-wrap;max-height:160px;overflow:auto;margin:0">{{ trialDebug || '发送一条消息后查看意图、RAG 与工具调用轨迹。' }}</pre>
            </div>
          </div>
        </aside>
      </div>
    </template>
  </div>
</template>

<style scoped>
.editor-workspace {
  display: flex;
  align-items: flex-start;
  gap: 16px;
}
.editor-main {
  flex: 1;
  min-width: 0;
  padding: 28px 36px;
}
.wizard-side-tab {
  padding: 10px 12px;
  margin-bottom: 4px;
  border-radius: 8px;
  cursor: pointer;
  border: 1px solid transparent;
  transition: background 0.15s, border-color 0.15s;
}
.wizard-side-tab:hover { background: #f3f4f6; }
.wizard-side-tab.active { background: #eff6ff; border-color: #2563eb; }

.trial-panel {
  width: 360px;
  flex-shrink: 0;
  padding: 0;
  overflow: hidden;
  position: sticky;
  top: 16px;
}
.trial-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 16px;
  border-bottom: 1px solid var(--border);
  font-weight: 600;
  cursor: pointer;
  user-select: none;
}
.trial-body { padding: 14px; }

@media (max-width: 1280px) {
  .trial-panel { width: 320px; }
  .editor-main { padding: 24px; }
}
</style>
