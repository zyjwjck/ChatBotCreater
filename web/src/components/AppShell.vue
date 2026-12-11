<script setup lang="ts">
import { computed } from 'vue';
import { RouterLink, RouterView, useRoute, useRouter } from 'vue-router';
import { useAuthStore } from '@/stores/auth';

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();

const titles: Record<string, string> = {
  dashboard: '工作台',
  apps: '我的 ChatBot',
  editor: '应用编辑',
  publish: '发布管理',
  analytics: '数据统计',
  knowledge: '知识库',
  models: '模型管理',
  templates: '应用模板',
  tools: '工具与 MCP',
  workspace: '工作空间',
};

const pageTitle = computed(() => titles[String(route.name)] || '控制台');
const userEmail = computed(() => auth.identity.email || '未登录');
const userRole = computed(() => auth.identity.role || '-');

function isActive(path: string): boolean {
  if (path === '/apps') return route.path.startsWith('/apps');
  return route.path === path;
}

function logout(): void {
  auth.logout();
  router.push('/login');
}
</script>

<template>
  <div class="app-shell">
    <aside class="sidebar">
      <div class="sidebar-brand">
        <span class="brand-mark">C</span>
        <span>ChatBotCreater</span>
      </div>
      <nav class="sidebar-nav">
        <div class="nav-group">
          <div class="nav-group-title">概览</div>
          <RouterLink to="/dashboard" class="nav-item" :class="{ active: isActive('/dashboard') }">
            <span class="nav-icon">▦</span> 工作台
          </RouterLink>
        </div>
        <div class="nav-group">
          <div class="nav-group-title">构建</div>
          <RouterLink to="/apps" class="nav-item" :class="{ active: isActive('/apps') }">
            <span class="nav-icon">◈</span> 我的 ChatBot
          </RouterLink>
          <RouterLink to="/knowledge" class="nav-item" :class="{ active: isActive('/knowledge') }">
            <span class="nav-icon">▤</span> 知识库
          </RouterLink>
          <RouterLink to="/models" class="nav-item" :class="{ active: isActive('/models') }">
            <span class="nav-icon">⚙</span> 模型管理
          </RouterLink>
          <RouterLink to="/templates" class="nav-item" :class="{ active: isActive('/templates') }">
            <span class="nav-icon">▣</span> 应用模板
          </RouterLink>
          <RouterLink to="/tools" class="nav-item" :class="{ active: isActive('/tools') }">
            <span class="nav-icon">🔧</span> 工具与 MCP
          </RouterLink>
        </div>
        <div class="nav-group">
          <div class="nav-group-title">运营</div>
          <RouterLink to="/workspace" class="nav-item" :class="{ active: isActive('/workspace') }">
            <span class="nav-icon">♙</span> 工作空间
          </RouterLink>
        </div>
      </nav>
      <div class="sidebar-footer">
        <div class="user-chip">
          <span class="avatar">{{ userEmail.slice(0, 1).toUpperCase() }}</span>
          <div style="min-width: 0; flex: 1">
            <div class="small" style="overflow: hidden; text-overflow: ellipsis; white-space: nowrap">{{ userEmail }}</div>
            <div class="small muted">{{ userRole }}</div>
          </div>
          <button class="btn btn-ghost btn-sm" title="退出登录" @click="logout">退出</button>
        </div>
      </div>
    </aside>
    <div class="main-area">
      <header class="topbar">
        <div class="topbar-title">{{ pageTitle }}</div>
        <div class="row small muted">
          <span>多租户智能体平台</span>
        </div>
      </header>
      <main class="page-content"><RouterView /></main>
    </div>
  </div>
</template>
