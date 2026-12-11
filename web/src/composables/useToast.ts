import { reactive } from 'vue';

export type ToastType = 'info' | 'success' | 'error';

export interface ToastItem {
  id: number;
  message: string;
  type: ToastType;
}

export const toastState = reactive<{ items: ToastItem[] }>({ items: [] });

let sequence = 0;

export function showToast(message: string, type: ToastType = 'info'): void {
  const id = ++sequence;
  toastState.items.push({ id, message, type });
  window.setTimeout(() => {
    const index = toastState.items.findIndex((item) => item.id === id);
    if (index >= 0) toastState.items.splice(index, 1);
  }, 3200);
}
