<script setup lang="ts">
import AgHeaderBox from './agione/AgHeaderBox.vue'
import AgStatusBadge from './agione/AgStatusBadge.vue'
import ThemeToggle from './ThemeToggle.vue'
import type {ThemeMode} from '../composables/useTheme'

defineProps<{
  title: string
  subtitle: string
  theme: ThemeMode
  status: string
  loading: boolean
}>()

const emit = defineEmits<{
  submit: []
  addModel: []
  'update:theme': [ThemeMode]
}>()
</script>

<template>
  <AgHeaderBox eyebrow="模型性能测试" :title="title" :subtitle="subtitle">
    <template #actions>
      <AgStatusBadge :status="status === 'FAILED' ? 'failed' : status === 'SUCCESS' ? 'success' : status === 'RUNNING' ? 'warning' : 'info'" :label="status" />
      <ThemeToggle :model-value="theme" @update:model-value="emit('update:theme', $event)" />
      <button type="button" class="primary-action compact" @click="emit('addModel')">
        + 添加测试模型
      </button>
      <button type="button" class="primary-action" :disabled="loading" @click="emit('submit')">
        {{ loading ? '任务提交中...' : '开始测试' }}
      </button>
    </template>
  </AgHeaderBox>
</template>
