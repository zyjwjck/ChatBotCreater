<script setup lang="ts">
import { onMounted, ref } from 'vue';
import { api } from '@/api/client';
import type { User, HandoffItem, AuditLog } from '@/api/types';
import { useAuthStore } from '@/stores/auth';
import { showToast } from '@/composables/useToast';
import BaseModal from '@/components/BaseModal.vue';

const auth = useAuthStore();
const members = ref<User[]>([]);
const queue = ref<HandoffItem[]>([]);
const auditLogs = ref<AuditLog[]>([]);
const loading = ref(true);
const showInvite = ref(false);
const inviteEmail = ref('');
const inviteRole = ref('member');
const inviteToken = ref('');

async function load(): Promise<void> {
  loading.value = true;
  try {
    const [memberData, queueData, logData] = await Promise.all([
      api<User[]>('/api/workspace/members'),
      api<HandoffItem[]>('/api/handoff/queue').catch(() => []),
      api<AuditLog[]>('/api/audit-logs').catch(() => []),
    ]);
    members.value = memberData;
    queue.value = queueData;
    auditLogs.value = logData;
  } catch (error) {
    showToast(error instanceof Error ? error.message : '加载失败', 'error');
  } finally {
    loading.value = false;
  }
}

async function invite(): Promise<void> {
  if (!inviteEmail.value.trim()) {
    showToast('请输入邮箱', 'error');
    return;
  }
  try {
    const result = await api<{ invite_token: string }>('/api/workspace/invite', {
      method: 'POST',
      body: { email: inviteEmail.value.trim(), role: inviteRole.value },
    });
    inviteToken.value = result.invite_token;
    await navigator.clipboard.writeText(result.invite_token).catch(() => undefined);
    showToast('邀请已创建，Token 已复制', 'success');
    await load();
  } catch (error) {
    showToast(error instanceof Error ? error.message : '邀请失败', 'error');
  }
}

async function changeRole(member: User, role: string): Promise<void> {
  try {
    await api(`/api/workspace/members/${member.id}/role`, {
      method: 'PUT',
      body: { role },
    });
    showToast('角色已更新', 'success');
    await load();
  } catch (error) {
    showToast(error instanceof Error ? error.message : '更新失败', 'error');
  }
}

async function takeQueue(id: string): Promise<void> {
  try {
    await api(`/api/handoff/${id}/take`, { method: 'POST' });
    showToast('已接管', 'success');
    await load();
  } catch (error) {
    showToast(error instanceof Error ? error.message : '操作失败', 'error');
  }
}

async function resolveQueue(id: string): Promise<void> {
  try {
    await api(`/api/handoff/${id}/resolve`, { method: 'POST' });
    showToast('已标记完成', 'success');
    await load();
  } catch (error) {
    showToast(error instanceof Error ? error.message : '操作失败', 'error');
  }
}

const canManage = () => auth.identity.role === 'owner' || auth.identity.role === 'admin';

onMounted(load);
</script>

<template>
  <div>
    <div class="page-header between">
      <div>
        <h1>工作空间</h1>
        <p>成员与权限、人工介入队列、操作审计</p>
      </div>
      <button v-if="auth.identity.role === 'owner'" class="btn btn-primary" @click="showInvite = true">+ 邀请成员</button>
    </div>

    <div v-if="loading" class="card">加载中...</div>
    <template v-else>
      <div class="grid-2 mb-16">
        <div class="card">
          <div class="card-title">成员列表</div>
          <div v-for="member in members" :key="member.id" class="kv-row">
            <div>
              <div>{{ member.email }}</div>
              <div class="small muted">{{ member.id }}</div>
            </div>
            <select
              v-if="canManage()"
              class="select"
              style="width: 110px"
              :value="member.role"
              @change="changeRole(member, ($event.target as HTMLSelectElement).value)"
            >
              <option value="owner">owner</option>
              <option value="admin">admin</option>
              <option value="member">member</option>
            </select>
            <span v-else class="badge">{{ member.role }}</span>
          </div>
        </div>

        <div class="card">
          <div class="card-title">人工介入队列</div>
          <div v-if="queue.length === 0" class="empty small">暂无待处理会话</div>
          <div v-for="item in queue" :key="String(item.id)" class="mb-16" style="border-bottom: 1px solid var(--border); padding-bottom: 12px">
            <div class="between">
              <div>
                <div class="small">{{ item.summary || '用户请求人工介入' }}</div>
                <div class="small muted">{{ item.bot_id }} · {{ item.status }}</div>
              </div>
              <div class="row">
                <button v-if="item.status === 'pending'" class="btn btn-primary btn-sm" @click="takeQueue(String(item.id))">接管</button>
                <button v-else class="btn btn-outline btn-sm" @click="resolveQueue(String(item.id))">完成</button>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-title">审计日志</div>
        <table class="table">
          <thead><tr><th>时间</th><th>操作</th><th>资源</th><th>详情</th></tr></thead>
          <tbody>
            <tr v-for="log in auditLogs" :key="log.id">
              <td class="small">{{ log.created_at }}</td>
              <td><span class="badge">{{ log.action }}</span></td>
              <td class="small">{{ log.resource_type }} / {{ log.resource_id }}</td>
              <td class="small muted">{{ log.detail }}</td>
            </tr>
          </tbody>
        </table>
        <div v-if="auditLogs.length === 0" class="empty small">暂无审计记录</div>
      </div>
    </template>

    <BaseModal v-if="showInvite" title="邀请成员" confirm-text="生成邀请" @close="showInvite = false" @confirm="invite">
      <div class="form-item">
        <label class="form-label">成员邮箱</label>
        <input v-model="inviteEmail" class="input" type="email" />
      </div>
      <div class="form-item">
        <label class="form-label">角色</label>
        <select v-model="inviteRole" class="select">
          <option value="admin">admin</option>
          <option value="member">member</option>
        </select>
      </div>
      <div v-if="inviteToken" class="card" style="padding: 12px">
        <div class="small muted mb-8">邀请 Token（已复制，发给被邀请人注册时填写）</div>
        <div class="small" style="word-break: break-all; font-family: monospace">{{ inviteToken }}</div>
      </div>
    </BaseModal>
  </div>
</template>
