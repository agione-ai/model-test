<script setup lang="ts">
import ThemeToggle from './ThemeToggle.vue'
import type {ThemeMode} from '../composables/useTheme'

defineProps<{
  title: string
  theme: ThemeMode
}>()

const emit = defineEmits<{
  'update:theme': [ThemeMode]
}>()
</script>

<template>
  <header class="panel app-header">
    <div class="shell-header__title">
      <p class="eyebrow">Workspace</p>
      <h1>{{ title }}</h1>
      <p class="subtitle">模型接入、巡检、对比测试和模拟器管理工作区。</p>
    </div>
    <div class="shell-header__meta">
      <span class="status-badge status-badge--green">Production</span>
      <ThemeToggle :model-value="theme" @update:model-value="emit('update:theme', $event)" />
    </div>
  </header>
</template>
