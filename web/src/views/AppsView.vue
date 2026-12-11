<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { useRouter } from 'vue-router';
import { api } from '@/api/client';
import type { Bot, KnowledgeBase, TaskType, IntentRecognitionMode } from '@/api/types';
import { showToast } from '@/composables/useToast';
import { askConfirm } from '@/composables/useConfirm';
import BaseModal from '@/components/BaseModal.vue';

const MAX_INTENTS = 10;

interface WizardIntent {
  name: string;
  description: string;
  taskType: TaskType;
  systemPrompt: string;
  kbId: string;
}

const router = useRouter();
const bots = ref<Bot[]>([]);
const knowledgeBases = ref<KnowledgeBase[]>([]);
const loading = ref(true);
const showCreate = ref(false);
const showWizard = ref(false);
const wizardStep = ref(1);
const wizardBusy = ref(false);

const quickName = ref('');
const quickDesc = ref('');
const quickPreset = ref('standard');

const wizard = ref({
  name: '',
  description: '',
  intentMode: 'single' as IntentRecognitionMode,
  intentInstructions: '',
  intents: [] as WizardIntent[],
});

const wizardSteps = ['创建机器人', '设置意图', '任务逻辑', '结果'];

const wizardHint = computed(() => {
  switch (wizardStep.value) {
    case 1: return '第一步：创建对话机器人，填写名称与用途';
    case 2: return `第二步：设置 1-${MAX_INTENTS} 种意图，每种填写分类名称与描述，由大模型做语义分类`;
    case 3: return '第三步：为每个意图设置任务逻辑——RAG 知识库检索 或 直接大模型对话';
    default: return '第四步：确认配置并完成创建，之后可进入编辑器试运行与发布';
  }
});

function newIntent(): WizardIntent {
  return { name: '', description: '', taskType: 'chat', systemPrompt: '', kbId: '' };
}

async function load(): Promise<void> {
  loading.value = true;
  try {
    const [botList, kbList] = await Promise.all([
      api<Bot[]>('/api/chatbots'),
      api<KnowledgeBase[]>('/api/knowledge-bases').catch(() => [] as KnowledgeBase[]),
    ]);
    bots.value = botList;
    knowledgeBases.value = kbList;
  } catch (error) {
    showToast(error instanceof Error ? error.message : '加载失败', 'error');
  } finally {
    loading.value = false;
  }
}

async function createQuick(): Promise<void> {
  if (!quickName.value.trim()) {
    showToast('请输入名称', 'error');
    return;
  }
  try {
    const bot = await api<{ id: string }>('/api/chatbots', {
      method: 'POST',
      body: {
        name: quickName.value.trim(),
        description: quickDesc.value,
        config: { rag_preset: quickPreset.value },
      },
    });
    await api(`/api/chatbots/${bot.id}/scenes`, {
      method: 'POST',
      body: { name: '默认场景', description: '用户一般性问题', system_prompt: '你是一个专业的业务助手。', task_type: 'chat' },
    });
    showCreate.value = false;
    resetQuick();
    showToast('创建成功', 'success');
    router.push(`/apps/${bot.id}/config`);
  } catch (error) {
    showToast(error instanceof Error ? error.message : '创建失败', 'error');
  }
}

function resetQuick(): void {
  quickName.value = '';
  quickDesc.value = '';
  quickPreset.value = 'standard';
}

function openWizard(): void {
  wizardStep.value = 1;
  wizard.value = {
    name: '', description: '', intentMode: 'single', intentInstructions: '',
    intents: [newIntent()],
  };
  showWizard.value = true;
}

function addIntent(): void {
  if (wizard.value.intents.length >= MAX_INTENTS) {
    showToast(`最多只能设置 ${MAX_INTENTS} 种意图`, 'error');
    return;
  }
  wizard.value.intents.push(newIntent());
}

function removeIntent(index: number): void {
  wizard.value.intents.splice(index, 1);
}

function canAdvance(): boolean {
  if (wizardStep.value === 1 && !wizard.value.name.trim()) {
    showToast('请输入机器人名称', 'error');
    return false;
  }
  if (wizardStep.value === 2) {
    if (wizard.value.intents.length < 1) {
      showToast('至少设置一种意图', 'error');
      return false;
    }
    for (const [i, intent] of wizard.value.intents.entries()) {
      if (!intent.name.trim()) {
        showToast(`请填写第 ${i + 1} 个意图的分类名称`, 'error');
        return false;
      }
      if (!intent.description.trim()) {
        showToast(`请填写第 ${i + 1} 个意图的描述`, 'error');
        return false;
      }
    }
    const names = wizard.value.intents.map((i) => i.name.trim());
    if (new Set(names).size !== names.length) {
      showToast('意图名称不能重复', 'error');
      return false;
    }
  }
  if (wizardStep.value === 3) {
    for (const [i, intent] of wizard.value.intents.entries()) {
      if (intent.taskType === 'rag' && !intent.kbId) {
        showToast(`请为第 ${i + 1} 个意图选择知识库`, 'error');
        return false;
      }
    }
  }
  return true;
}

function nextStep(): void {
  if (canAdvance() && wizardStep.value < 4) wizardStep.value += 1;
}

function prevStep(): void {
  if (wizardStep.value > 1) wizardStep.value -= 1;
}

async function finishWizard(): Promise<void> {
  if (!canAdvance()) return;
  wizardBusy.value = true;
  try {
    const config = {
      intent_recognition_mode: wizard.value.intentMode,
      intent_instructions: wizard.value.intentInstructions,
      rag_preset: 'standard',
      handoff_enabled: false,
      suggestion_enabled: false,
      sensitive_input_policy: 'block',
      sensitive_output_policy: 'pass',
      handoff_wait_time: 60,
    };
    const bot = await api<{ id: string }>('/api/chatbots', {
      method: 'POST',
      body: { name: wizard.value.name.trim(), description: wizard.value.description, config },
    });
    for (const [index, intent] of wizard.value.intents.entries()) {
      await api(`/api/chatbots/${bot.id}/scenes`, {
        method: 'POST',
        body: {
          name: intent.name.trim(),
          description: intent.description.trim(),
          task_type: intent.taskType,
          system_prompt: intent.systemPrompt,
          kb_id: intent.taskType === 'rag' ? intent.kbId : null,
          is_fallback: index === 0,
        },
      });
    }
    showWizard.value = false;
    showToast('创建完成', 'success');
    router.push(`/apps/${bot.id}/config`);
  } catch (error) {
    showToast(error instanceof Error ? error.message : '创建失败', 'error');
  } finally {
    wizardBusy.value = false;
  }
}

async function removeBot(bot: Bot): Promise<void> {
  if (!await askConfirm(`确认删除「${bot.name}」？此操作不可恢复。`, '删除 ChatBot')) return;
  try {
    await api(`/api/chatbots/${bot.id}`, { method: 'DELETE' });
    showToast('已删除', 'success');
    await load();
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
        <h1>我的 ChatBot</h1>
        <p>共 {{ bots.length }} 个应用，点击卡片进入配置与发布</p>
      </div>
      <div class="row">
        <button class="btn btn-outline" @click="openWizard">创建向导</button>
        <button class="btn btn-primary" @click="showCreate = true">+ 快速创建</button>
      </div>
    </div>

    <div v-if="loading" class="card">加载中...</div>
    <div v-else-if="bots.length === 0" class="card empty">
      <div class="empty-title">还没有 ChatBot</div>
      <div class="mb-16">创建第一个机器人，几分钟内即可上线。</div>
      <button class="btn btn-primary" @click="openWizard">使用向导创建</button>
    </div>
    <div v-else class="app-grid">
      <div v-for="bot in bots" :key="bot.id" class="app-card">
        <div class="between">
          <div class="app-icon">{{ (bot.name || 'C').slice(0, 1) }}</div>
          <span class="badge" :class="'badge-' + bot.publish_status">{{ bot.publish_status }}</span>
        </div>
        <div class="app-name">{{ bot.name }}</div>
        <div class="app-desc">{{ bot.description || '暂无描述' }}</div>
        <div class="small muted">
          配置版本 v{{ bot.config_version || 1 }}
          <template v-if="bot.slug"> · /chat/{{ bot.slug }}</template>
        </div>
        <div class="app-actions">
          <button class="btn btn-primary btn-sm" @click="router.push(`/apps/${bot.id}/config`)">编辑</button>
          <button class="btn btn-outline btn-sm" @click="router.push(`/apps/${bot.id}/publish`)">发布</button>
          <button class="btn btn-outline btn-sm" @click="router.push(`/apps/${bot.id}/analytics`)">统计</button>
          <button class="btn btn-ghost btn-sm" @click="removeBot(bot)">删除</button>
        </div>
      </div>
    </div>

    <BaseModal v-if="showCreate" title="快速创建 ChatBot" confirm-text="创建" @close="showCreate = false" @confirm="createQuick">
      <div class="form-item">
        <label class="form-label">名称</label>
        <input v-model="quickName" class="input" placeholder="例如：客服助手" />
      </div>
      <div class="form-item">
        <label class="form-label">描述</label>
        <textarea v-model="quickDesc" class="textarea" placeholder="这个机器人用来做什么？"></textarea>
      </div>
      <div class="form-item">
        <label class="form-label">RAG 预设</label>
        <select v-model="quickPreset" class="select">
          <option value="standard">标准检索（推荐）</option>
          <option value="deep">深度检索</option>
          <option value="fast">快速检索</option>
        </select>
      </div>
    </BaseModal>

    <BaseModal
      v-if="showWizard"
      title="ChatBot 创建向导"
      wide
      :confirm-text="wizardStep === 4 ? '完成创建' : '下一步'"
      :loading="wizardBusy"
      @close="showWizard = false"
      @confirm="wizardStep === 4 ? finishWizard() : nextStep()"
    >
      <div class="wizard-steps">
        <div
          v-for="(step, index) in wizardSteps"
          :key="step"
          class="wizard-step"
          :class="{ active: wizardStep === index + 1, done: wizardStep > index + 1 }"
        >{{ index + 1 }}. {{ step }}</div>
      </div>
      <div class="small muted mb-16">{{ wizardHint }}</div>

      <template v-if="wizardStep === 1">
        <div class="form-item">
          <label class="form-label">机器人名称</label>
          <input v-model="wizard.name" class="input" placeholder="例如：售后客服助手" />
        </div>
        <div class="form-item">
          <label class="form-label">用途描述</label>
          <textarea v-model="wizard.description" class="textarea" placeholder="简单描述这个 ChatBot 的用途"></textarea>
        </div>
      </template>

      <template v-else-if="wizardStep === 2">
        <div class="between mb-16">
          <div class="small muted">已设置 {{ wizard.intents.length }} / {{ MAX_INTENTS }} 种意图</div>
          <button class="btn btn-outline btn-sm" :disabled="wizard.intents.length >= MAX_INTENTS" @click="addIntent">+ 添加意图</button>
        </div>
        <div v-for="(intent, index) in wizard.intents" :key="index" class="card mb-16" style="box-shadow:none">
          <div class="between mb-8">
            <b>意图 {{ index + 1 }}</b>
            <button class="btn btn-ghost btn-sm" :disabled="wizard.intents.length <= 1" @click="removeIntent(index)">移除</button>
          </div>
          <div class="form-item">
            <label class="form-label">分类名称</label>
            <input v-model="intent.name" class="input" placeholder="例如：查订单" />
          </div>
          <div class="form-item">
            <label class="form-label">意图描述（分类依据）</label>
            <textarea v-model="intent.description" class="textarea" style="min-height: 60px" placeholder="例如：用户咨询订单状态、物流进度或下单结果"></textarea>
            <div class="form-hint">大模型根据这段描述做语义分类，描述越清晰越稳定。</div>
          </div>
        </div>
        <div class="form-item">
          <label class="form-label">意图识别模式</label>
          <label class="switch">
            <input v-model="wizard.intentMode" type="radio" name="wizardIntentMode" value="single" />
            单选互斥 —— 只识别一种意图
          </label>
          <label class="switch">
            <input v-model="wizard.intentMode" type="radio" name="wizardIntentMode" value="multi" />
            多选多命中 —— 可同时识别多种意图
          </label>
        </div>
        <div class="form-item">
          <label class="form-label">分类指令（可选）</label>
          <textarea v-model="wizard.intentInstructions" class="textarea" style="min-height: 60px" placeholder="补充分类规则，例如：边界模糊时优先归到第一个意图"></textarea>
        </div>
      </template>

      <template v-else-if="wizardStep === 3">
        <div v-for="(intent, index) in wizard.intents" :key="index" class="card mb-16" style="box-shadow:none">
          <div class="between mb-8"><b>意图 {{ index + 1 }}：{{ intent.name }}</b></div>
          <div class="form-item">
            <label class="form-label">任务逻辑</label>
            <label class="switch">
              <input v-model="intent.taskType" type="radio" :name="`taskType-${index}`" value="chat" />
              直接大模型对话 —— 按系统提示词直接生成回答
            </label>
            <label class="switch">
              <input v-model="intent.taskType" type="radio" :name="`taskType-${index}`" value="rag" />
              RAG 知识库检索 —— 先从知识库召回，再生成回答
            </label>
          </div>
          <div v-if="intent.taskType === 'rag'" class="form-item">
            <label class="form-label">绑定知识库</label>
            <select v-model="intent.kbId" class="select">
              <option value="">请选择知识库</option>
              <option v-for="kb in knowledgeBases" :key="kb.id" :value="kb.id">{{ kb.name }}</option>
            </select>
          </div>
          <div class="form-item">
            <label class="form-label">系统提示词</label>
            <textarea v-model="intent.systemPrompt" class="textarea" style="min-height: 60px" placeholder="这一意图分支生成回答时使用的提示词"></textarea>
          </div>
        </div>
      </template>

      <template v-else>
        <div class="card">
          <div class="kv-row"><span class="kv-key">机器人名称</span><span>{{ wizard.name }}</span></div>
          <div class="kv-row"><span class="kv-key">意图数量</span><span>{{ wizard.intents.length }} 种</span></div>
          <div class="kv-row"><span class="kv-key">意图列表</span><span>{{ wizard.intents.map((i) => i.name).join('、') }}</span></div>
          <div class="kv-row"><span class="kv-key">识别模式</span><span>{{ wizard.intentMode === 'multi' ? '多选多命中' : '单选互斥' }}</span></div>
          <div class="kv-row"><span class="kv-key">任务逻辑</span><span>{{ wizard.intents.map((i) => `${i.name}: ${i.taskType === 'rag' ? 'RAG 检索' : '大模型对话'}`).join('；') }}</span></div>
        </div>
        <div class="small muted mt-16">第四步：配置将保存为草稿，完成后可进入编辑器试运行、调整并发布。</div>
      </template>

      <div v-if="wizardStep > 1" class="mt-16">
        <button class="btn btn-outline btn-sm" @click="prevStep">← 上一步</button>
      </div>
    </BaseModal>
  </div>
</template>
