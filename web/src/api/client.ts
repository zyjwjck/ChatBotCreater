const TOKEN_KEY = 'chatbot_creator_token';
const EMAIL_KEY = 'chatbot_creator_email';
const ROLE_KEY = 'chatbot_creator_role';

export class ApiError extends Error {
  constructor(message: string, public readonly status: number) {
    super(message);
    this.name = 'ApiError';
  }
}

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken(): void {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(EMAIL_KEY);
  localStorage.removeItem(ROLE_KEY);
}

export function saveIdentity(email: string, role: string): void {
  localStorage.setItem(EMAIL_KEY, email);
  localStorage.setItem(ROLE_KEY, role);
}

export function getIdentity(): { email: string | null; role: string | null } {
  return {
    email: localStorage.getItem(EMAIL_KEY),
    role: localStorage.getItem(ROLE_KEY),
  };
}

export interface ApiRequestOptions extends Omit<RequestInit, 'body'> {
  body?: unknown;
}

function toBodyInit(value: unknown): BodyInit | null | undefined {
  if (value === undefined || value === null) return value ?? undefined;
  if (typeof value === 'string') return value;
  if (value instanceof FormData || value instanceof Blob || value instanceof URLSearchParams || value instanceof ArrayBuffer) {
    return value as BodyInit;
  }
  return JSON.stringify(value);
}

export async function api<T>(path: string, options: ApiRequestOptions = {}): Promise<T> {
  const headers = new Headers(options.headers);
  const token = getToken();
  if (token) headers.set('Authorization', `Bearer ${token}`);

  const body = toBodyInit(options.body);
  if (body instanceof FormData) {
    headers.delete('Content-Type');
  } else if (!headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  const response = await fetch(path, { ...options, headers, body });

  if (response.status === 401 && !path.startsWith('/api/auth/')) {
    clearToken();
    window.dispatchEvent(new CustomEvent('auth:unauthorized'));
  }

  const text = await response.text();
  let data: unknown = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = text;
  }

  if (!response.ok) {
    const detail = (data as { detail?: unknown } | null)?.detail
      ?? (typeof data === 'string' ? data : response.statusText);
    throw new ApiError(String(detail), response.status);
  }
  return data as T;
}

export async function apiDownload(path: string, filename: string): Promise<void> {
  const headers = new Headers();
  const token = getToken();
  if (token) headers.set('Authorization', `Bearer ${token}`);
  const response = await fetch(path, { headers });
  if (!response.ok) throw new ApiError('Export failed', response.status);
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  URL.revokeObjectURL(url);
}
