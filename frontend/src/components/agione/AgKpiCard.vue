<script setup lang="ts">
defineProps<{
  title: string
  value: string | number
  hint?: string
  trend?: string
  trendType?: 'success' | 'warning' | 'error' | 'info' | 'muted'
}>()
</script>

<template>
  <article class="ag-kpi-card">
    <div>
      <p class="eyebrow">{{ title }}</p>
      <strong class="ag-kpi-card__value">{{ value }}</strong>
    </div>
    <div class="ag-kpi-card__footer">
      <span>{{ hint }}</span>
      <span v-if="trend" class="ag-status-badge" :class="`ag-status-badge--${trendType || 'info'}`">{{ trend }}</span>
    </div>
  </article>
</template>
