<script setup lang="ts">
import { ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { useAuthStore } from '@/stores/auth';
import { showToast } from '@/composables/useToast';

const auth = useAuthStore();
const router = useRouter();
const route = useRoute();

const mode = ref<'login' | 'register'>('login');
const email = ref('');
const password = ref('');
const inviteToken = ref('');
const loading = ref(false);

async function submit(): Promise<void> {
  if (!email.value.trim() || !password.value) {
    showToast('请输入邮箱和密码', 'error');
    return;
  }
  loading.value = true;
  try {
    if (mode.value === 'login') {
      await auth.login(email.value.trim(), password.value);
    } else {
      await auth.register(email.value.trim(), password.value, inviteToken.value.trim() || undefined);
    }
    const redirect = typeof route.query.redirect === 'string' ? route.query.redirect : '/dashboard';
    router.push(redirect);
  } catch (error) {
    showToast(error instanceof Error ? error.message : '操作失败', 'error');
  } finally {
    loading.value = false;
  }
}

function switchMode(): void {
  mode.value = mode.value === 'login' ? 'register' : 'login';
}
</script>

<template>
  <div class="auth-page">
    <div class="auth-visual">
      <div class="auth-visual-inner">
        <div class="auth-logo"><span class="brand-mark">C</span> ChatBotCreater</div>
        <h1>构建、发布并运营<br />你的企业级智能体</h1>
        <p>从场景配置到知识库检索，从试运行到灰度发布，一站式完成 ChatBot 全生命周期管理。</p>
        <div class="auth-features">
          <div>✦ 可视化无代码配置</div>
          <div>✦ 混合检索与 Agent-RAG</div>
          <div>✦ 版本对比与 AB 测试</div>
          <div>✦ 多租户权限隔离</div>
        </div>
      </div>
    </div>
    <div class="auth-form-wrap">
      <div class="auth-card">
        <div class="tabs">
          <div class="tab" :class="{ active: mode === 'login' }" @click="mode = 'login'">登录</div>
          <div class="tab" :class="{ active: mode === 'register' }" @click="mode = 'register'">注册</div>
        </div>
        <h2>{{ mode === 'login' ? '欢迎回来' : '创建账号' }}</h2>
        <p class="muted small mb-24">{{ mode === 'login' ? '使用你的企业账号继续' : '邀请注册需填写邀请 Token' }}</p>
        <form @submit.prevent="submit">
          <div class="form-item">
            <label class="form-label">邮箱</label>
            <input v-model="email" class="input" type="email" placeholder="you@company.com" autocomplete="username" />
          </div>
          <div class="form-item">
            <label class="form-label">密码</label>
            <input v-model="password" class="input" type="password" placeholder="至少 6 位" autocomplete="current-password" />
          </div>
          <div v-if="mode === 'register'" class="form-item">
            <label class="form-label">邀请 Token（可选）</label>
            <input v-model="inviteToken" class="input" placeholder="加入已有工作空间时填写" />
          </div>
          <button class="btn btn-primary btn-lg btn-block" type="submit" :disabled="loading">
            {{ loading ? '请稍候...' : mode === 'login' ? '登录' : '注册并进入' }}
          </button>
        </form>
        <div class="auth-switch">
          {{ mode === 'login' ? '还没有账号？' : '已有账号？' }}
          <a href="javascript:;" @click="switchMode">{{ mode === 'login' ? '立即注册' : '返回登录' }}</a>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.auth-page { display: grid; grid-template-columns: 1fr 1fr; min-height: 100vh; background: #fff; }
.auth-visual {
  background: linear-gradient(155deg, #0b4fd1 0%, #155eef 45%, #7c3aed 100%);
  color: #fff; display: flex; align-items: center; padding: 64px;
}
.auth-visual-inner { max-width: 480px; }
.auth-logo { display: flex; align-items: center; gap: 10px; font-size: 20px; font-weight: 700; margin-bottom: 56px; }
.auth-visual h1 { font-size: 38px; line-height: 1.3; margin: 0 0 18px; }
.auth-visual p { font-size: 15px; line-height: 1.8; opacity: .85; margin: 0 0 32px; }
.auth-features { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; font-size: 14px; opacity: .92; }
.auth-form-wrap { display: flex; align-items: center; justify-content: center; padding: 40px; }
.auth-card { width: min(400px, 100%); }
.auth-card h2 { margin: 24px 0 4px; font-size: 24px; }
.auth-switch { margin-top: 20px; text-align: center; font-size: 13px; color: var(--text-secondary); }
@media (max-width: 900px) {
  .auth-page { grid-template-columns: 1fr; }
  .auth-visual { display: none; }
}
</style>
