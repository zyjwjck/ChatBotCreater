<script setup lang="ts">
import { confirmState, settleConfirm } from '@/composables/useConfirm';
</script>

<template>
  <div v-if="confirmState.visible" class="modal-backdrop" @click.self="settleConfirm(false)">
    <div class="modal" style="max-width: 420px">
      <div class="modal-header">{{ confirmState.title }}</div>
      <div class="modal-body">{{ confirmState.message }}</div>
      <div class="modal-footer">
        <button class="btn btn-outline" @click="settleConfirm(false)">取消</button>
        <button
          class="btn"
          :class="confirmState.danger ? 'btn-danger' : 'btn-primary'"
          @click="settleConfirm(true)"
        >确认</button>
      </div>
    </div>
  </div>
</template>
