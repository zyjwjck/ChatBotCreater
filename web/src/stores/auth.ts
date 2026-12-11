import { defineStore } from 'pinia';
import { computed, ref } from 'vue';
import { api, clearToken, getIdentity, getToken, saveIdentity, setToken } from '@/api/client';
import type { AuthResponse } from '@/api/types';

export const useAuthStore = defineStore('auth', () => {
  const token = ref<string | null>(getToken());
  const identity = ref(getIdentity());
  const isAuthenticated = computed(() => !!token.value);

  function persist(payload: AuthResponse): void {
    token.value = payload.token;
    identity.value = { email: payload.email, role: payload.role };
    setToken(payload.token);
    saveIdentity(payload.email, payload.role);
  }

  async function login(email: string, password: string): Promise<void> {
    persist(await api<AuthResponse>('/api/auth/login', {
      method: 'POST',
      body: { email, password },
    }));
  }

  async function register(email: string, password: string, inviteToken?: string): Promise<void> {
    persist(await api<AuthResponse>('/api/auth/register', {
      method: 'POST',
      body: { email, password, invite_token: inviteToken || undefined },
    }));
  }

  function logout(): void {
    token.value = null;
    identity.value = { email: null, role: null };
    clearToken();
  }

  window.addEventListener('auth:unauthorized', logout);

  return { token, identity, isAuthenticated, login, register, logout };
});
