import { reactive } from 'vue';

interface ConfirmState {
  visible: boolean;
  title: string;
  message: string;
  danger: boolean;
  resolve: ((value: boolean) => void) | null;
}

export const confirmState = reactive<ConfirmState>({
  visible: false,
  title: '确认操作',
  message: '',
  danger: true,
  resolve: null,
});

export function askConfirm(message: string, title = '确认操作'): Promise<boolean> {
  return new Promise((resolve) => {
    confirmState.title = title;
    confirmState.message = message;
    confirmState.visible = true;
    confirmState.resolve = resolve;
  });
}

export function settleConfirm(value: boolean): void {
  confirmState.visible = false;
  confirmState.resolve?.(value);
  confirmState.resolve = null;
}
