<script setup lang="ts">
import { toastState } from '@/composables/useToast';
</script>

<template>
  <div class="toast-container">
    <div v-for="item in toastState.items" :key="item.id" class="toast" :class="item.type">
      {{ item.message }}
    </div>
  </div>
</template>
