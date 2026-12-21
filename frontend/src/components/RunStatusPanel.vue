<script setup lang="ts">
import type {BenchmarkTaskResponse} from '../shared/types/task'

defineProps<{
  task: BenchmarkTaskResponse | null
  loading: boolean
}>()

function statusClass(status?: string) {
  if (status === 'SUCCESS') return 'status-badge--green'
  if (status === 'FAILED') return 'status-badge--red'
  if (status === 'RUNNING') return 'status-badge--orange'
  return 'status-badge--blue'
}
</script>

<template>
  <section class="panel run-status">
    <h2>运行状态</h2>
    <template v-if="task">
      <div class="run-status__grid">
        <div><span>任务ID</span><strong>{{ task.taskId }}</strong></div>
        <div><span>状态</span><strong><span class="status-badge" :class="statusClass(task.status)">{{ task.status }}</span></strong></div>
        <div><span>创建时间</span><strong>{{ task.createdAt }}</strong></div>
        <div><span>开始时间</span><strong>{{ task.startedAt ?? '-' }}</strong></div>
        <div><span>结束时间</span><strong>{{ task.finishedAt ?? '-' }}</strong></div>
        <div><span>轮询状态</span><strong>{{ loading ? 'RUNNING' : 'IDLE' }}</strong></div>
      </div>
      <p v-if="task.errorMessage" class="error">错误摘要：{{ task.errorMessage }}</p>
    </template>
    <p v-else>等待提交任务</p>
  </section>
</template>
