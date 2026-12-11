<script setup lang="ts">
import { onMounted, ref } from 'vue';
import { api } from '@/api/client';
import type { KnowledgeBase, Bot } from '@/api/types';
import { showToast } from '@/composables/useToast';
import BaseModal from '@/components/BaseModal.vue';

const knowledgeBases = ref<KnowledgeBase[]>([]);
const bots = ref<Bot[]>([]);
const activeKbId = ref('');
const documents = ref<Array<Record<string, unknown>>>([]);
const jobs = ref<Array<Record<string, unknown>>>([]);
const loading = ref(true);
const uploading = ref(false);
const uploadPreset = ref('standard');
const fileInput = ref<HTMLInputElement | null>(null);

const showCreateKb = ref(false);
const kbName = ref('');
const kbDesc = ref('');
const kbScope = ref('all');

const chunks = ref<Array<Record<string, unknown>>>([]);
const showChunks = ref(false);

const debugBotId = ref('');
const debugKbId = ref('');
const debugMessage = ref('');
const debugResult = ref<Record<string, unknown> | null>(null);
const debugging = ref(false);

async function loadKbs(): Promise<void> {
  loading.value = true;
  try {
    const [kbData, botData] = await Promise.all([
      api<KnowledgeBase[]>('/api/knowledge-bases'),
      api<Bot[]>('/api/chatbots'),
    ]);
    knowledgeBases.value = kbData;
    bots.value = botData;
    if (!activeKbId.value && kbData.length) activeKbId.value = kbData[0].id;
    if (!debugBotId.value && botData.length) debugBotId.value = botData[0].id;
    if (!debugKbId.value && kbData.length) debugKbId.value = kbData[0].id;
    await loadDocuments();
  } catch (error) {
    showToast(error instanceof Error ? error.message : '加载失败', 'error');
  } finally {
    loading.value = false;
  }
}

async function loadDocuments(): Promise<void> {
  if (!activeKbId.value) {
    documents.value = [];
    jobs.value = [];
    return;
  }
  try {
    const result = await api<{ documents: Array<Record<string, unknown>>; jobs: Array<Record<string, unknown>> }>(
      `/api/rag-documents/${activeKbId.value}`,
    );
    documents.value = result.documents || [];
    jobs.value = result.jobs || [];
  } catch (error) {
    showToast(error instanceof Error ? error.message : '文档加载失败', 'error');
  }
}

async function createKb(): Promise<void> {
  if (!kbName.value.trim()) {
    showToast('请输入知识库名称', 'error');
    return;
  }
  try {
    await api('/api/knowledge-bases', {
      method: 'POST',
      body: { name: kbName.value.trim(), description: kbDesc.value, access_scope: kbScope.value },
    });
    showCreateKb.value = false;
    kbName.value = '';
    kbDesc.value = '';
    await loadKbs();
    showToast('知识库已创建', 'success');
  } catch (error) {
    showToast(error instanceof Error ? error.message : '创建失败', 'error');
  }
}

async function uploadFile(): Promise<void> {
  const file = fileInput.value?.files?.[0];
  if (!file || !activeKbId.value) {
    showToast('请选择文件和知识库', 'error');
    return;
  }
  uploading.value = true;
  try {
    const formData = new FormData();
    formData.append('file', file);
    await api(`/api/knowledge-bases/${activeKbId.value}/import?preset=${uploadPreset.value}`, {
      method: 'POST',
      body: formData,
    });
    if (fileInput.value) fileInput.value.value = '';
    await loadDocuments();
    showToast('导入成功', 'success');
  } catch (error) {
    showToast(error instanceof Error ? error.message : '导入失败', 'error');
  } finally {
    uploading.value = false;
  }
}

async function reindexDocument(docId: string): Promise<void> {
  try {
    await api(`/api/rag-documents/${docId}/reindex?preset=${uploadPreset.value}`, { method: 'POST' });
    await loadDocuments();
    showToast('已重新索引', 'success');
  } catch (error) {
    showToast(error instanceof Error ? error.message : '重建失败', 'error');
  }
}

async function previewChunks(docId: string): Promise<void> {
  try {
    chunks.value = await api(`/api/rag-documents/${docId}/chunks`);
    showChunks.value = true;
  } catch (error) {
    showToast(error instanceof Error ? error.message : '预览失败', 'error');
  }
}

async function debugRetrieve(): Promise<void> {
  if (!debugBotId.value || !debugMessage.value.trim()) {
    showToast('请选择应用并输入查询', 'error');
    return;
  }
  debugging.value = true;
  try {
    debugResult.value = await api('/api/rag/debug', {
      method: 'POST',
      body: {
        bot_id: debugBotId.value,
        message: debugMessage.value,
        kb_id: debugKbId.value || undefined,
      },
    });
  } catch (error) {
    showToast(error instanceof Error ? error.message : '调试失败', 'error');
  } finally {
    debugging.value = false;
  }
}

onMounted(loadKbs);
</script>

<template>
  <div>
    <div class="page-header between">
      <div>
        <h1>知识库</h1>
        <p>文档导入、索引重建、分块预览与召回调试</p>
      </div>
      <button class="btn btn-primary" @click="showCreateKb = true">+ 新建知识库</button>
    </div>

    <div v-if="loading" class="card">加载中...</div>
    <template v-else>
      <div v-if="knowledgeBases.length === 0" class="card empty">
        <div class="empty-title">还没有知识库</div>
        <button class="btn btn-primary" @click="showCreateKb = true">创建知识库</button>
      </div>
      <template v-else>
        <div class="row mb-16" style="flex-wrap: wrap">
          <div
            v-for="kb in knowledgeBases"
            :key="kb.id"
            class="badge"
            :class="kb.id === activeKbId ? 'badge-published' : ''"
            style="cursor: pointer; padding: 8px 14px; font-size: 13px"
            @click="activeKbId = kb.id; loadDocuments()"
          >{{ kb.name }}</div>
        </div>

        <div class="grid-2">
          <div>
            <div class="card mb-16">
              <div class="card-title">导入文档</div>
              <div class="form-item">
                <label class="form-label">RAG 预设</label>
                <select v-model="uploadPreset" class="select">
                  <option value="standard">标准（chunk 500 / top 5）</option>
                  <option value="deep">深度（chunk 300 / top 10 / 重排）</option>
                  <option value="fast">快速（chunk 800 / top 3）</option>
                </select>
              </div>
              <div class="form-item">
                <label class="form-label">选择文件（PDF / DOCX / TXT / MD）</label>
                <input ref="fileInput" type="file" class="input" />
              </div>
              <button class="btn btn-primary" :disabled="uploading" @click="uploadFile">
                {{ uploading ? '导入中...' : '导入并索引' }}
              </button>
            </div>

            <div class="card">
              <div class="card-title">文档列表</div>
              <div v-if="documents.length === 0" class="empty small">暂无文档</div>
              <div v-for="doc in documents" :key="String(doc.id)" class="mb-16" style="border-bottom: 1px solid var(--border); padding-bottom: 12px">
                <div class="between">
                  <div>
                    <div style="font-weight: 600">{{ doc.name }}</div>
                    <div class="small muted">{{ doc.format }} · {{ doc.chunk_count || 0 }} 分块 · {{ doc.status }}</div>
                  </div>
                  <div class="row">
                    <button class="btn btn-outline btn-sm" @click="previewChunks(String(doc.id))">分块</button>
                    <button class="btn btn-outline btn-sm" @click="reindexDocument(String(doc.id))">重建索引</button>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <div>
            <div class="card mb-16">
              <div class="card-title">召回调试</div>
              <div class="form-item">
                <label class="form-label">应用</label>
                <select v-model="debugBotId" class="select">
                  <option v-for="bot in bots" :key="bot.id" :value="bot.id">{{ bot.name }}</option>
                </select>
              </div>
              <div class="form-item">
                <label class="form-label">知识库</label>
                <select v-model="debugKbId" class="select">
                  <option v-for="kb in knowledgeBases" :key="kb.id" :value="kb.id">{{ kb.name }}</option>
                </select>
              </div>
              <div class="form-item">
                <label class="form-label">查询文本</label>
                <textarea v-model="debugMessage" class="textarea" placeholder="输入一条用户问题，查看召回片段与得分"></textarea>
              </div>
              <button class="btn btn-primary" :disabled="debugging" @click="debugRetrieve">
                {{ debugging ? '检索中...' : '开始调试' }}
              </button>
              <div v-if="debugResult" class="card mt-16" style="padding: 12px; background: #f9fafb">
                <pre style="white-space: pre-wrap; font-size: 12px; max-height: 240px; overflow: auto; margin: 0">{{ JSON.stringify(debugResult, null, 2) }}</pre>
              </div>
            </div>

            <div v-if="jobs.length" class="card">
              <div class="card-title">索引任务</div>
              <div v-for="job in jobs" :key="String(job.id)" class="kv-row">
                <span>{{ job.action }} · {{ job.preset }}</span>
                <span class="badge">{{ job.status }}</span>
              </div>
            </div>
          </div>
        </div>
      </template>
    </template>

    <BaseModal v-if="showCreateKb" title="新建知识库" confirm-text="创建" @close="showCreateKb = false" @confirm="createKb">
      <div class="form-item">
        <label class="form-label">名称</label>
        <input v-model="kbName" class="input" placeholder="例如：产品手册" />
      </div>
      <div class="form-item">
        <label class="form-label">描述</label>
        <textarea v-model="kbDesc" class="textarea"></textarea>
      </div>
      <div class="form-item">
        <label class="form-label">访问范围</label>
        <select v-model="kbScope" class="select">
          <option value="all">工作空间全部成员</option>
          <option value="admin">仅管理员</option>
          <option value="private">仅创建者</option>
        </select>
      </div>
    </BaseModal>

    <BaseModal v-if="showChunks" title="分块预览" wide hide-footer @close="showChunks = false">
      <div v-for="chunk in chunks" :key="String(chunk.index)" class="card mb-8" style="padding: 12px">
        <div class="small muted mb-8">块 #{{ chunk.index }} · {{ chunk.length }} 字符</div>
        <div class="small" style="white-space: pre-wrap">{{ chunk.text }}</div>
      </div>
    </BaseModal>
  </div>
</template>
