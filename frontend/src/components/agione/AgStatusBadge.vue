<script setup lang="ts">
withDefaults(defineProps<{
  status: 'active' | 'success' | 'pending' | 'warning' | 'error' | 'failed' | 'hosted' | 'info' | 'recommended' | 'muted'
  label?: string
}>(), {
  label: ''
})
</script>

<template>
  <span class="ag-status-badge" :class="`ag-status-badge--${status}`">
    {{ label || status }}
  </span>
</template>
