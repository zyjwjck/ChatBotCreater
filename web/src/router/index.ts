import { createRouter, createWebHashHistory, type RouteRecordRaw } from 'vue-router';
import { getToken } from '@/api/client';
import AppShell from '@/components/AppShell.vue';

const routes: RouteRecordRaw[] = [
  {
    path: '/login',
    name: 'login',
    component: () => import('@/views/LoginView.vue'),
    meta: { public: true },
  },
  {
    path: '/',
    component: AppShell,
    children: [
      { path: '', redirect: '/dashboard' },
      { path: 'dashboard', name: 'dashboard', component: () => import('@/views/DashboardView.vue') },
      { path: 'apps', name: 'apps', component: () => import('@/views/AppsView.vue') },
      { path: 'create-app', name: 'create-app', component: () => import('@/views/AppsView.vue') },
      { path: 'apps/:botId/config', name: 'editor', component: () => import('@/views/EditorView.vue') },
      { path: 'apps/:botId/publish', name: 'publish', component: () => import('@/views/PublishView.vue') },
      { path: 'apps/:botId/analytics', name: 'analytics', component: () => import('@/views/AnalyticsView.vue') },
      { path: 'knowledge', name: 'knowledge', component: () => import('@/views/KnowledgeView.vue') },
      { path: 'knowledge/:id', name: 'knowledge-detail', component: () => import('@/views/KnowledgeView.vue') },
      { path: 'models', name: 'models', component: () => import('@/views/ModelsView.vue') },
      { path: 'templates', name: 'templates', component: () => import('@/views/TemplatesView.vue') },
      { path: 'tools', name: 'tools', component: () => import('@/views/ToolsView.vue') },
      { path: 'workspace', name: 'workspace', component: () => import('@/views/WorkspaceView.vue') },
    ],
  },
  { path: '/:pathMatch(.*)*', redirect: '/dashboard' },
];

export const router = createRouter({
  history: createWebHashHistory(),
  routes,
});

router.beforeEach((to) => {
  if (!to.meta.public && !getToken()) {
    return { path: '/login', query: { redirect: to.fullPath } };
  }
  if (to.path === '/login' && getToken()) {
    return { path: '/dashboard' };
  }
  return true;
});
