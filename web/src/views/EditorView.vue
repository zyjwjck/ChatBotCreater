<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { api } from '@/api/client';
import type {
  Bot, Scene, LLMModel, KnowledgeBase, Tool, ChatMessage,
} from '@/api/types';
import { showToast } from '@/composables/useToast';
import { askConfirm } from '@/composables/useConfirm';
import BaseModal from '@/components/BaseModal.vue';

const route = useRoute();
const router = useRouter();
const botId = computed(() => String(route.params.botId));

const loading = ref(true);
const saving = ref(false);
const bot = ref<Bot | null>(null);
const scenes = ref<Scene[]>([]);
const models = ref<LLMModel[]>([]);
const knowledgeBases = ref<KnowledgeBase[]>([]);
const presets = ref<Record<string, unknown>>({});
const tools = ref<Tool[]>([]);
const sceneTools = ref<Array<{ id: string; tool_id: string; name: string; enabled: boolean }>>([]);
const activeSceneId = ref<string | null>(null);
const activeTab = ref<'scene' | 'global' | 'tools'>('scene');
const draftConfig = ref<Record<string, unknown>>({});

const trialMessages = ref<ChatMessage[]>([]);
const trialInput = ref('');
const trialLoading = ref(false);
const trialDebug = ref('');

const showAddScene = ref(false);
const newSceneName = ref('');
const showBindTool = ref(false);
const bindToolId = ref('');
const bindScope = ref('all');
const bindScopeValues = ref('');

const activeScene = computed(() => scenes.value.find((s) => s.id === activeSceneId.value) || null);

async function load(): Promise<void> {
  loading.value = true;
  try {
    const [botData, sceneData, modelData, kbData, presetData, toolData] = await Promise.all([
      api<Bot>(`/api/chatbots/${botId.value}`),
      api<Scene[]>(`/api/chatbots/${botId.value}/scenes`),
      api<LLMModel[]>('/api/models?type=llm'),
      api<KnowledgeBase[]>('/api/knowledge-bases'),
      api<Record<string, unknown>>('/api/rag-presets'),
      api<Tool[]>('/api/tools'),
    ]);
    bot.value = botData;
    scenes.value = sceneData.map((s) => ({ ...s, scene_id: s.scene_id || s.id }));
    models.value = modelData;
    knowledgeBases.value = kbData;
    presets.value = presetData;
    tools.value = toolData;
    const rawConfig = botData.draft_config || botData.config || {};
    const legacyMulti = Boolean(
      rawConfig.allow_multi_intent || rawConfig.allow_multi_scene || rawConfig.allow_multi_task
    );
    draftConfig.value = {
      ...rawConfig,
      intent_recognition_mode:
        rawConfig.intent_recognition_mode || (legacyMulti ? 'multi' : 'single'),
      aggregation_mode: rawConfig.aggregation_mode || 'primary_with_supplement',
    };
    activeSceneId.value = scenes.value[0]?.id || null;
  } catch (error) {
    showToast(error instanceof Error ? error.message : '加载失败', 'error');
  } finally {
    loading.value = false;
  }
}

async function saveDraft(): Promise<void> {
  saving.value = true;
  try {
    const result = await api<{ config_version: number }>(`/api/chatbots/${botId.value}`, {
      method: 'PUT',
      body: { config: draftConfig.value },
    });
    if (bot.value) bot.value.config_version = result.config_version;
    showToast('草稿已保存', 'success');
  } catch (error) {
    showToast(error instanceof Error ? error.message : '保存失败', 'error');
  } finally {
    saving.value = false;
  }
}

async function saveScene(): Promise<void> {
  const scene = activeScene.value;
  if (!scene) return;
  try {
    await api(`/api/scenes/${scene.id}`, {
      method: 'PUT',
      body: {
        name: scene.name,
        description: scene.description || '',
        system_prompt: scene.system_prompt,
        task_type: scene.task_type || 'chat',
        keywords: scene.keywords || [],
        llm_model_id: scene.llm_model_id || undefined,
        kb_id: scene.kb_id || undefined,
        is_fallback: !!scene.is_fallback,
      },
    });
    showToast('场景已保存', 'success');
  } catch (error) {
    showToast(error instanceof Error ? error.message : '保存失败', 'error');
  }
}

async function addScene(): Promise<void> {
  if (!newSceneName.value.trim()) {
    showToast('请输入场景名称', 'error');
    return;
  }
  if (scenes.value.length >= 10) {
    showToast('最多只能设置 10 种意图', 'error');
    return;
  }
  try {
    const result = await api<{ id: string }>(`/api/chatbots/${botId.value}/scenes`, {
      method: 'POST',
      body: { name: newSceneName.value.trim(), description: '', system_prompt: '', task_type: 'chat', keywords: [] },
    });
    showAddScene.value = false;
    newSceneName.value = '';
    await load();
    activeSceneId.value = result.id;
    showToast('场景已添加', 'success');
  } catch (error) {
    showToast(error instanceof Error ? error.message : '添加失败', 'error');
  }
}

async function deleteScene(scene: Scene): Promise<void> {
  if (!await askConfirm(`确认删除场景「${scene.name}」？`, '删除场景')) return;
  try {
    await api(`/api/scenes/${scene.id}`, { method: 'DELETE' });
    await load();
    showToast('已删除', 'success');
  } catch (error) {
    showToast(error instanceof Error ? error.message : '删除失败', 'error');
  }
}

async function loadSceneTools(): Promise<void> {
  if (!activeSceneId.value) {
    sceneTools.value = [];
    return;
  }
  try {
    sceneTools.value = await api(`/api/scenes/${activeSceneId.value}/tools`);
  } catch {
    sceneTools.value = [];
  }
}

async function bindTool(): Promise<void> {
  if (!activeSceneId.value || !bindToolId.value) {
    showToast('请选择场景和工具', 'error');
    return;
  }
  const values = bindScopeValues.value.split(',').map((v) => v.trim()).filter(Boolean);
  try {
    await api(`/api/scenes/${activeSceneId.value}/tools`, {
      method: 'POST',
      body: {
        tool_id: bindToolId.value,
        enabled: true,
        permission_scope: { type: bindScope.value, values },
        failure_policy: {},
      },
    });
    showBindTool.value = false;
    await loadSceneTools();
    showToast('工具已绑定', 'success');
  } catch (error) {
    showToast(error instanceof Error ? error.message : '绑定失败', 'error');
  }
}

async function unbindTool(bindingId: string): Promise<void> {
  try {
    await api(`/api/scene-tools/${bindingId}`, { method: 'DELETE' });
    await loadSceneTools();
    showToast('已解绑', 'success');
  } catch (error) {
    showToast(error instanceof Error ? error.message : '操作失败', 'error');
  }
}

async function sendTrial(): Promise<void> {
  const message = trialInput.value.trim();
  if (!message) return;
  trialInput.value = '';
  trialMessages.value.push({ role: 'user', content: message });
  trialLoading.value = true;
  try {
    const result = await api<Record<string, unknown>>(`/api/trial/${botId.value}`, {
      method: 'POST',
      body: {
        message,
        draft_config: draftConfig.value,
        draft_scenes: scenes.value,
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

watch(activeSceneId, () => { void loadSceneTools(); });
onMounted(() => { void load(); void loadSceneTools(); });
</script>

<template>
  <div>
    <template v-if="loading">
      <div class="card">加载中...</div>
    </template>
    <template v-else-if="bot">
      <div class="page-header between">
        <div class="row">
          <button class="btn btn-outline btn-sm" @click="router.push('/apps')">← 返回</button>
          <div>
            <h1 style="display: inline; margin-left: 8px">{{ bot.name }}</h1>
            <p>配置版本 v{{ bot.config_version }} · 草稿与发布态隔离</p>
          </div>
        </div>
        <div class="row">
          <button class="btn btn-outline" :disabled="saving" @click="saveDraft">保存草稿</button>
          <button class="btn btn-primary" @click="router.push(`/apps/${botId}/publish`)">去发布</button>
        </div>
      </div>

      <div class="editor-layout">
        <aside class="editor-panel">
          <header class="between">
            <span>意图列表 {{ scenes.length }}/10</span>
            <button class="btn btn-ghost btn-sm" :disabled="scenes.length >= 10" @click="showAddScene = true">+</button>
          </header>
          <div class="panel-body">
            <div
              v-for="scene in scenes"
              :key="scene.id"
              class="scene-item"
              :class="{ active: scene.id === activeSceneId }"
              @click="activeSceneId = scene.id; activeTab = 'scene'"
            >
              <div class="between">
                <span>{{ scene.name }}</span>
                <span v-if="scene.is_fallback" class="badge">兜底</span>
              </div>
              <div class="small muted">{{ scene.task_type === 'rag' ? 'RAG 检索' : '大模型对话' }}</div>
            </div>
            <div v-if="scenes.length === 0" class="small muted">尚无场景</div>

          </div>
        </aside>

        <section class="editor-panel">
          <header>
            <div class="tabs" style="margin: 0; border: none">
              <div class="tab" :class="{ active: activeTab === 'scene' }" @click="activeTab = 'scene'">场景配置</div>
              <div class="tab" :class="{ active: activeTab === 'global' }" @click="activeTab = 'global'">全局配置</div>
              <div class="tab" :class="{ active: activeTab === 'tools' }" @click="activeTab = 'tools'">工具绑定</div>
            </div>
          </header>
          <div class="panel-body">
            <template v-if="activeTab === 'scene'">
              <template v-if="activeScene">
                <div class="form-item">
                  <label class="form-label">分类名称</label>
                  <input v-model="activeScene.name" class="input" />
                </div>
                <div class="form-item">
                  <label class="form-label">意图描述（分类依据）</label>
                  <textarea v-model="activeScene.description" class="textarea" style="min-height: 72px" placeholder="用自然语言描述这类意图，例如：用户咨询订单状态、物流进度或下单结果"></textarea>
                  <div class="form-hint">模型根据意图描述做语义分类，描述越清晰准确分类越稳定。</div>
                </div>
                <div class="form-item">
                  <label class="form-label">任务逻辑（此意图分支）</label>
                  <label class="switch">
                    <input v-model="activeScene.task_type" type="radio" name="sceneTaskType" value="chat" />
                    直接大模型对话 —— 只按系统提示词生成回答
                  </label>
                  <label class="switch">
                    <input v-model="activeScene.task_type" type="radio" name="sceneTaskType" value="rag" />
                    RAG 知识库检索 —— 先召回资料再生成回答
                  </label>
                </div>
                <div class="form-item">
                  <label class="form-label">系统提示词</label>
                  <textarea v-model="activeScene.system_prompt" class="textarea" style="min-height: 160px"></textarea>
                </div>
                <div class="form-item">
                  <label class="form-label">关键词提示（可选）</label>
                  <input
                    class="input"
                    :value="(activeScene.keywords || []).join(',')"
                    placeholder="逗号分隔，例如：发货,物流,查订单"
                    @input="activeScene.keywords = ($event.target as HTMLInputElement).value.split(',').map(v => v.trim()).filter(Boolean)"
                  />
                  <div class="form-hint">仅给模型一点提示，不决定分类；没有关键词也能按描述分类。未配置大模型时作为兜底匹配。</div>
                </div>
                <div class="grid-2">
                  <div class="form-item">
                    <label class="form-label">绑定模型</label>
                    <select v-model="activeScene.llm_model_id" class="select">
                      <option :value="null">使用默认模型</option>
                      <option v-for="model in models" :key="model.id" :value="model.id">{{ model.name }}</option>
                    </select>
                  </div>
                  <div class="form-item">
                    <label class="form-label">绑定知识库</label>
                    <select v-model="activeScene.kb_id" class="select">
                      <option :value="null">不绑定</option>
                      <option v-for="kb in knowledgeBases" :key="kb.id" :value="kb.id">{{ kb.name }}</option>
                    </select>
                  </div>
                </div>
                <label class="switch">
                  <input v-model="activeScene.is_fallback" type="checkbox" /> 设为兜底场景
                </label>
                <div class="row mt-16">
                  <button class="btn btn-primary" @click="saveScene">保存场景</button>
                  <button class="btn btn-danger btn-sm" @click="deleteScene(activeScene)">删除场景</button>
                </div>
              </template>
              <div v-else class="empty">
                <div class="empty-title">尚未选择场景</div>
                <button class="btn btn-primary" @click="showAddScene = true">添加场景</button>
              </div>
            </template>

            <template v-else-if="activeTab === 'global'">
              <div class="form-item">
                <label class="form-label">RAG 检索预设</label>
                <select v-model="draftConfig.rag_preset" class="select">
                  <option value="standard">标准检索（推荐）</option>
                  <option value="deep">深度检索 + 重排</option>
                  <option value="fast">快速检索</option>
                </select>
                <div class="form-hint">深度：chunk 300 / top 10 / 重排；标准：chunk 500 / top 5；快速：chunk 800 / top 3</div>
              </div>
              <div class="form-item">
                <label class="form-label">意图分类指令（可选）</label>
                <textarea
                  v-model="draftConfig.intent_instructions as string"
                  class="textarea"
                  style="min-height: 72px"
                  placeholder="补充分类规则，例如：根据问题本质而非字面关键词分类；边界模糊时优先归到「其他」"
                ></textarea>
                <div class="form-hint">类似 Dify 的 Instructions，帮助模型处理意图边界和歧义情况。</div>
              </div>
              <div class="form-item">
                <label class="form-label">意图识别模式</label>
                <label class="switch">
                  <input v-model="draftConfig.intent_recognition_mode" type="radio" name="intentMode" value="single" />
                  单选互斥 —— 只识别 N 种意图中的一种
                </label>
                <label class="switch">
                  <input v-model="draftConfig.intent_recognition_mode" type="radio" name="intentMode" value="multi" />
                  多选多命中 —— 可同时识别 N 种中的多种
                </label>
                <div class="form-hint">对用户问题分类时，单选只取最匹配的一个意图执行；多选会识别多个意图并聚合回答。</div>
              </div>
              <div v-if="draftConfig.intent_recognition_mode === 'multi'" class="form-item">
                <label class="form-label">多命中聚合方式</label>
                <select v-model="draftConfig.aggregation_mode" class="select">
                  <option value="primary_with_supplement">主意图 + 补充</option>
                  <option value="concatenate">直接拼接</option>
                  <option value="summarize">模型汇总</option>
                </select>
              </div>
              <label class="switch"><input v-model="draftConfig.agent_rag_enabled" type="checkbox" /> 启用 Agent-RAG 多轮召回</label>
              <label class="switch"><input v-model="draftConfig.suggestion_enabled" type="checkbox" /> 启用问答联想</label>
              <label class="switch"><input v-model="draftConfig.handoff_enabled" type="checkbox" /> 启用人工介入</label>
              <div class="form-item">
                <label class="form-label">敏感词（逗号分隔）</label>
                <input
                  class="input"
                  :value="((draftConfig.sensitive_words as string[]) || []).join(',')"
                  @input="draftConfig.sensitive_words = ($event.target as HTMLInputElement).value.split(',').map(v => v.trim()).filter(Boolean)"
                />
              </div>
              <div class="grid-2">
                <div class="form-item">
                  <label class="form-label">敏感输入策略</label>
                  <select v-model="draftConfig.sensitive_input_policy" class="select">
                    <option value="block">拦截</option>
                    <option value="pass">放行</option>
                  </select>
                </div>
                <div class="form-item">
                  <label class="form-label">敏感输出策略</label>
                  <select v-model="draftConfig.sensitive_output_policy" class="select">
                    <option value="pass">放行</option>
                    <option value="mask">脱敏</option>
                    <option value="block">拦截</option>
                  </select>
                </div>
              </div>
              <div class="form-item">
                <label class="form-label">人工介入等待秒数</label>
                <input v-model.number="draftConfig.handoff_wait_time" class="input" type="number" min="0" />
              </div>
              <button class="btn btn-primary" :disabled="saving" @click="saveDraft">保存全局配置</button>
            </template>

            <template v-else>
              <div class="between mb-16">
                <div class="small muted">为当前场景绑定工具（HTTP / 内置 / 自定义，无 MCP）</div>
                <button class="btn btn-primary btn-sm" @click="showBindTool = true">+ 绑定工具</button>
              </div>
              <div v-if="sceneTools.length === 0" class="empty small">当前场景尚未绑定工具</div>
              <div v-for="binding in sceneTools" :key="binding.id" class="kv-row">
                <span>{{ binding.name }} <span class="badge">{{ binding.enabled ? '启用' : '停用' }}</span></span>
                <button class="btn btn-ghost btn-sm" @click="unbindTool(binding.id)">解绑</button>
              </div>
            </template>
          </div>
        </section>

        <aside class="editor-panel">
          <header class="card-title">试运行</header>
          <div class="panel-body">
            <div class="chat-shell" style="height: 420px">
              <div class="chat-header">{{ bot.name }} · 草稿配置</div>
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
            <div class="card mt-16" style="padding: 12px">
              <div class="card-title small">调试信息</div>
              <pre class="small muted" style="white-space: pre-wrap; max-height: 160px; overflow: auto; margin: 0">{{ trialDebug || '发送一条消息后查看意图、RAG 与工具调用轨迹。' }}</pre>
            </div>
          </div>
        </aside>
      </div>

      <BaseModal v-if="showAddScene" title="添加场景" confirm-text="添加" @close="showAddScene = false" @confirm="addScene">
        <div class="form-item">
          <label class="form-label">场景名称</label>
          <input v-model="newSceneName" class="input" placeholder="例如：售后咨询" />
        </div>
      </BaseModal>

      <BaseModal v-if="showBindTool" title="绑定工具" confirm-text="绑定" @close="showBindTool = false" @confirm="bindTool">
        <div class="form-item">
          <label class="form-label">工具</label>
          <select v-model="bindToolId" class="select">
            <option value="">请选择</option>
            <option v-for="tool in tools" :key="tool.id" :value="tool.id">{{ tool.name }}（{{ tool.tool_type }}）</option>
          </select>
        </div>
        <div class="form-item">
          <label class="form-label">权限范围</label>
          <select v-model="bindScope" class="select">
            <option value="all">所有用户</option>
            <option value="role">指定角色</option>
            <option value="user">指定用户</option>
          </select>
        </div>
        <div v-if="bindScope !== 'all'" class="form-item">
          <label class="form-label">范围值（逗号分隔）</label>
          <input v-model="bindScopeValues" class="input" />
        </div>
      </BaseModal>
    </template>
  </div>
</template>
