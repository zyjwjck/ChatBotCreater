<script setup lang="ts">
withDefaults(defineProps<{
  title: string;
  wide?: boolean;
  confirmText?: string;
  cancelText?: string;
  danger?: boolean;
  loading?: boolean;
  hideFooter?: boolean;
}>(), {
  wide: false,
  confirmText: '确定',
  cancelText: '取消',
  danger: false,
  loading: false,
  hideFooter: false,
});

const emit = defineEmits<{ close: []; confirm: [] }>();
</script>

<template>
  <div class="modal-backdrop" @click.self="emit('close')">
    <div class="modal" :class="{ wide }">
      <div class="modal-header">{{ title }}</div>
      <div class="modal-body"><slot /></div>
      <div v-if="!hideFooter" class="modal-footer">
        <button class="btn btn-outline" @click="emit('close')">{{ cancelText }}</button>
        <button
          class="btn"
          :class="danger ? 'btn-danger' : 'btn-primary'"
          :disabled="loading"
          @click="emit('confirm')"
        >{{ confirmText }}</button>
      </div>
    </div>
  </div>
</template>
