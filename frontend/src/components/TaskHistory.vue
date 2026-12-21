<script setup lang="ts">
import {computed, ref} from 'vue'
import {csvDownloadUrl} from '../api/benchmark'
import type {TaskHistoryItem, TaskType} from '../shared/types/task'

const props = defineProps<{
  history: TaskHistoryItem[]
}>()

const emit = defineEmits<{
  select: [string]
  refill: [string]
}>()

const filter = ref<'ALL' | TaskType>('ALL')
const filteredHistory = computed(() => {
  if (filter.value === 'ALL') {
    return props.history
  }
  return props.history.filter(item => item.taskType === filter.value)
})

function statusClass(status: string) {
  if (status === 'SUCCESS') return 'status-badge--green'
  if (status === 'FAILED') return 'status-badge--red'
  if (status === 'RUNNING') return 'status-badge--orange'
  return 'status-badge--blue'
}
</script>

<template>
  <section class="panel history-panel">
    <div class="panel-header">
      <div>
        <p class="eyebrow">Task Archive</p>
        <h2>历史记录</h2>
      </div>
      <div class="topbar__actions">
        <span class="status-badge status-badge--blue">{{ filteredHistory.length }} Tasks</span>
        <select v-model="filter">
          <option value="ALL">全部</option>
          <option value="COMPARE">对比测试</option>
          <option value="INSPECTION">模型巡检</option>
        </select>
      </div>
    </div>
    <table>
      <thead>
        <tr>
          <th>Task ID</th>
          <th>类型</th>
          <th>创建时间</th>
          <th>Endpoint A</th>
          <th>Endpoint B</th>
          <th>状态</th>
          <th>操作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="item in filteredHistory" :key="item.taskId">
          <td class="mono-cell">{{ item.taskId }}</td>
          <td><span class="status-badge status-badge--purple">{{ item.taskType }}</span></td>
          <td class="mono-cell">{{ item.createdAt }}</td>
          <td>{{ item.endpointAName }}<span v-if="item.endpointAModel">（{{ item.endpointAModel }}）</span></td>
          <td>{{ item.endpointBName }}<span v-if="item.endpointBModel">（{{ item.endpointBModel }}）</span></td>
          <td><span class="status-badge" :class="statusClass(item.status)">{{ item.status }}</span></td>
          <td class="actions-cell">
            <button class="text-action" @click="emit('select', item.taskId)">查看</button>
            <button class="text-action" @click="emit('refill', item.taskId)" :disabled="item.taskType !== 'COMPARE' || !item.endpointAModel || !item.endpointBModel">回填</button>
            <a v-if="item.csvDownloadPath" class="text-action inline-link" :href="csvDownloadUrl(item.csvDownloadPath)">CSV</a>
            <span v-else class="field-hint">-</span>
          </td>
        </tr>
      </tbody>
    </table>
    <p v-if="filteredHistory.length === 0" class="empty-state">暂无匹配的历史任务。</p>
  </section>
</template>
