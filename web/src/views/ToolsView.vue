<script setup lang="ts">
import { onMounted, ref } from 'vue';
import { api } from '@/api/client';
import { showToast } from '@/composables/useToast';
import { askConfirm } from '@/composables/useConfirm';
import BaseModal from '@/components/BaseModal.vue';

interface Tool {
  id: string;
  name: string;
  description: string;
  tool_type: string;
  endpoint: string | null;
  method: string;
}

interface MCPServer {
  id: string;
  name: string;
  transport: string;
  endpoint: string | null;
  command: string | null;
  enabled: boolean;
  description: string;
}

type Tab = 'tools' | 'mcp';
const activeTab = ref<Tab>('tools');
const tools = ref<Tool[]>([]);
const servers = ref<MCPServer[]>([]);
const loading = ref(true);
const showToolModal = ref(false);
const showServerModal = ref(false);

const toolForm = ref({ name: '', description: '', tool_type: 'http', endpoint: '', method: 'GET' });
const serverForm = ref({ name: '', transport: 'sse', endpoint: '', command: '', description: '' });

async function load(): Promise<void> {
  loading.value = true;
  try {
    const [toolList, serverList] = await Promise.all([
      api<Tool[]>('/api/tools'),
      api<MCPServer[]>('/api/mcp-servers').catch(() => [] as MCPServer[]),
    ]);
    tools.value = toolList;
    servers.value = serverList;
  } catch (error) {
    showToast(error instanceof Error ? error.message : '加载失败', 'error');
  } finally {
    loading.value = false;
  }
}

async function createTool(): Promise<void> {
  if (!toolForm.value.name.trim()) {
    showToast('请输入工具名称', 'error');
    return;
  }
  if (toolForm.value.tool_type === 'http' && !toolForm.value.endpoint.trim()) {
    showToast('HTTP 工具需要填写 endpoint', 'error');
    return;
  }
  try {
    await api('/api/tools', {
      method: 'POST',
      body: {
        name: toolForm.value.name.trim(), description: toolForm.value.description,
        tool_type: toolForm.value.tool_type,
        endpoint: toolForm.value.endpoint.trim() || null,
        method: toolForm.value.method,
      },
    });
    showToast('工具已创建', 'success');
    showToolModal.value = false;
    toolForm.value = { name: '', description: '', tool_type: 'http', endpoint: '', method: 'GET' };
    await load();
  } catch (error) {
    showToast(error instanceof Error ? error.message : '创建失败', 'error');
  }
}

async function createServer(): Promise<void> {
  if (!serverForm.value.name.trim()) {
    showToast('请输入 MCP 服务名称', 'error');
    return;
  }
  if (['sse', 'http'].includes(serverForm.value.transport) && !serverForm.value.endpoint.trim()) {
    showToast('SSE/HTTP 类型需要填写 endpoint', 'error');
    return;
  }
  if (serverForm.value.transport === 'stdio' && !serverForm.value.command.trim()) {
    showToast('stdio 类型需要填写启动命令', 'error');
    return;
  }
  try {
    await api('/api/mcp-servers', {
      method: 'POST',
      body: {
        name: serverForm.value.name.trim(), transport: serverForm.value.transport,
        endpoint: serverForm.value.endpoint.trim() || null,
        command: serverForm.value.command.trim() || null,
        description: serverForm.value.description,
      },
    });
    showToast('MCP 服务已添加', 'success');
    showServerModal.value = false;
    serverForm.value = { name: '', transport: 'sse', endpoint: '', command: '', description: '' };
    await load();
  } catch (error) {
    showToast(error instanceof Error ? error.message : '添加失败', 'error');
  }
}

async function removeTool(tool: Tool): Promise<void> {
  if (!await askConfirm(`确认删除工具「${tool.name}」？`, '删除工具')) return;
  await api(`/api/tools/${tool.id}`, { method: 'DELETE' });
  showToast('已删除', 'success');
  await load();
}

async function removeServer(server: MCPServer): Promise<void> {
  if (!await askConfirm(`确认删除 MCP 服务「${server.name}」？`, '删除 MCP 服务')) return;
  await api(`/api/mcp-servers/${server.id}`, { method: 'DELETE' });
  showToast('已删除', 'success');
  await load();
}

onMounted(load);
</script>

<template>
  <div>
    <div class="page-header between">
      <div>
        <h1>工具与 MCP</h1>
        <p>注册并管理可被意图分支调用的工具，以及 MCP 服务连接</p>
      </div>
      <div class="row">
        <button v-if="activeTab === 'tools'" class="btn btn-primary" @click="showToolModal = true">+ 新建工具</button>
        <button v-else class="btn btn-primary" @click="showServerModal = true">+ 添加 MCP 服务</button>
      </div>
    </div>

    <div class="tabs">
      <div class="tab" :class="{ active: activeTab === 'tools' }" @click="activeTab = 'tools'">工具</div>
      <div class="tab" :class="{ active: activeTab === 'mcp' }" @click="activeTab = 'mcp'">MCP 服务</div>
    </div>

    <div v-if="loading" class="card">加载中...</div>
    <template v-else>
      <template v-if="activeTab === 'tools'">
        <div v-if="tools.length === 0" class="card empty">
          <div class="empty-title">还没有工具</div>
          <div class="mb-16">注册 HTTP / 内置 / 自定义工具后，可在编辑器的意图分支中绑定并设置权限范围。</div>
          <button class="btn btn-primary" @click="showToolModal = true">新建工具</button>
        </div>
        <div v-else class="card">
          <div v-for="tool in tools" :key="tool.id" class="between" style="padding: 12px 0; border-bottom: 1px solid var(--border)">
            <div>
              <div><b>{{ tool.name }}</b> <span class="badge badge-draft">{{ tool.tool_type }}</span></div>
              <div class="small muted">{{ tool.description || '无描述' }} · {{ tool.method }} {{ tool.endpoint || '-' }}</div>
            </div>
            <button class="btn btn-danger btn-sm" @click="removeTool(tool)">删除</button>
          </div>
          <div class="small muted mt-16">工具可在编辑器「工具绑定」中绑定到具体意图分支，并设置权限范围与失败策略。</div>
        </div>
      </template>
      <template v-else>
        <div v-if="servers.length === 0" class="card empty">
          <div class="empty-title">还没有 MCP 服务</div>
          <div class="mb-16">配置外部 MCP 服务连接，支持 SSE、HTTP 与 stdio 三种传输方式。</div>
          <button class="btn btn-primary" @click="showServerModal = true">添加 MCP 服务</button>
        </div>
        <div v-else class="card">
          <div v-for="server in servers" :key="server.id" class="between" style="padding: 12px 0; border-bottom: 1px solid var(--border)">
            <div>
              <div>
                <b>{{ server.name }}</b>
                <span class="badge" :class="server.enabled ? 'badge-published' : 'badge-draft'">{{ server.transport }}</span>
              </div>
              <div class="small muted">{{ server.description || '无描述' }} · {{ server.endpoint || server.command }}</div>
            </div>
            <button class="btn btn-danger btn-sm" @click="removeServer(server)">删除</button>
          </div>
          <div class="small muted mt-16">MCP 服务配置用于连接外部工具服务器；实际工具调用需在运行时启用 MCP 适配器。</div>
        </div>
      </template>
    </template>

    <BaseModal v-if="showToolModal" title="新建工具" confirm-text="创建" @close="showToolModal = false" @confirm="createTool">
      <div class="form-item">
        <label class="form-label">工具名称</label>
        <input v-model="toolForm.name" class="input" placeholder="例如：查询订单" />
      </div>
      <div class="form-item">
        <label class="form-label">描述</label>
        <input v-model="toolForm.description" class="input" placeholder="这个工具做什么" />
      </div>
      <div class="form-item">
        <label class="form-label">类型</label>
        <select v-model="toolForm.tool_type" class="select">
          <option value="http">HTTP</option>
          <option value="builtin">内置</option>
          <option value="custom">自定义</option>
        </select>
      </div>
      <div v-if="toolForm.tool_type === 'http'" class="form-item">
        <label class="form-label">Endpoint</label>
        <input v-model="toolForm.endpoint" class="input" placeholder="https://api.example.com/query" />
        <label class="form-label mt-8">Method</label>
        <select v-model="toolForm.method" class="select">
          <option>GET</option><option>POST</option><option>PUT</option><option>DELETE</option>
        </select>
      </div>
    </BaseModal>

    <BaseModal v-if="showServerModal" title="添加 MCP 服务" confirm-text="添加" @close="showServerModal = false" @confirm="createServer">
      <div class="form-item">
        <label class="form-label">服务名称</label>
        <input v-model="serverForm.name" class="input" placeholder="例如：文件系统 MCP" />
      </div>
      <div class="form-item">
        <label class="form-label">传输方式</label>
        <select v-model="serverForm.transport" class="select">
          <option value="sse">SSE</option>
          <option value="http">HTTP</option>
          <option value="stdio">stdio</option>
        </select>
      </div>
      <div v-if="['sse', 'http'].includes(serverForm.transport)" class="form-item">
        <label class="form-label">Endpoint</label>
        <input v-model="serverForm.endpoint" class="input" placeholder="http://localhost:3000/sse" />
      </div>
      <div v-else class="form-item">
        <label class="form-label">启动命令</label>
        <input v-model="serverForm.command" class="input" placeholder="python -m my_mcp_server" />
      </div>
      <div class="form-item">
        <label class="form-label">描述</label>
        <input v-model="serverForm.description" class="input" placeholder="这个 MCP 服务提供什么能力" />
      </div>
    </BaseModal>
  </div>
</template>
