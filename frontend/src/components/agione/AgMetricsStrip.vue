<script setup lang="ts">
defineProps<{
  items: Array<{ label: string; value: string | number }>
  cols?: number
}>()
</script>

<template>
  <div class="ag-metrics-strip" :style="{ '--ag-metrics-cols': cols || items.length }">
    <div v-for="item in items" :key="item.label" class="ag-metrics-strip__item">
      <span class="ag-metrics-strip__label">{{ item.label }}</span>
      <strong class="ag-metrics-strip__value">{{ item.value }}</strong>
    </div>
  </div>
</template>
