<script setup lang="ts">
import {computed, onMounted, ref} from 'vue'
import AgCardBox from '../../../components/agione/AgCardBox.vue'
import AgDataTable from '../../../components/agione/AgDataTable.vue'
import AgKpiCard from '../../../components/agione/AgKpiCard.vue'
import AgMetricsStrip from '../../../components/agione/AgMetricsStrip.vue'
import AgStatusBadge from '../../../components/agione/AgStatusBadge.vue'
import TaskDetailDrawer from '../../../components/TaskDetailDrawer.vue'
import {useTaskHistory} from '../../history/composables/useTaskHistory'
import {useTaskDetail} from '../../../shared/task/useTaskDetail'

const historyStore = useTaskHistory()
const taskDetail = useTaskDetail()
const drawerOpen = ref(false)

const successCount = computed(() => historyStore.history.value.filter(item => item.status === 'SUCCESS').length)
const failedCount = computed(() => historyStore.history.value.filter(item => item.status === 'FAILED').length)
const compareCount = computed(() => historyStore.history.value.filter(item => item.taskType === 'COMPARE').length)
const inspectionCount = computed(() => historyStore.history.value.filter(item => item.taskType === 'INSPECTION').length)
const latestTask = computed(() => historyStore.history.value[0] ?? null)
const successRate = computed(() => {
  const total = historyStore.history.value.length
  return total > 0 ? `${Math.round((successCount.value / total) * 100)}%` : '0%'
})
const recentRows = computed(() => historyStore.history.value.slice(0, 8).map(item => ({ ...item })))
const recentColumns = [
  { key: 'taskId', label: 'Task ID', mono: true },
  { key: 'taskType', label: '类型' },
  { key: 'createdAt', label: '创建时间', mono: true },
  { key: 'endpointAName', label: 'Endpoint A' },
  { key: 'endpointBName', label: 'Endpoint B' },
  { key: 'status', label: '状态' }
]

async function inspectTask(taskId: string) {
  drawerOpen.value = true
  await taskDetail.loadTask(taskId)
}

onMounted(async () => {
  await historyStore.loadHistory()
})
</script>

<template>
  <section class="page-stack">
    <div class="ag-kpi-grid">
      <AgKpiCard title="总任务数" :value="historyStore.history.value.length" hint="覆盖对比测试与模型巡检任务。" trend="Tasks" trend-type="info" />
      <AgKpiCard title="成功率" :value="successRate" :hint="`${successCount} 个成功任务`" trend="Success" trend-type="success" />
      <AgKpiCard title="失败任务" :value="failedCount" hint="失败任务可进入详情查看模型报文。" trend="Failed" trend-type="error" />
    </div>

    <AgCardBox title="任务运行概览" eyebrow="Operations">
      <template #headerRight>
        <AgStatusBadge :status="latestTask?.status === 'FAILED' ? 'failed' : latestTask?.status === 'SUCCESS' ? 'success' : 'info'" :label="`Latest ${latestTask?.status ?? 'N/A'}`" />
      </template>
      <AgMetricsStrip
        :cols="4"
        :items="[
          { label: '对比任务', value: compareCount },
          { label: '巡检任务', value: inspectionCount },
          { label: '最近任务', value: latestTask?.taskId ?? '-' },
          { label: '最近创建时间', value: latestTask?.createdAt ?? '-' }
        ]"
      />
    </AgCardBox>

    <AgCardBox title="最近任务" eyebrow="Task Archive">
      <AgDataTable :columns="recentColumns" :rows="recentRows">
        <template #taskId="{ row, value }">
          <button class="text-action" @click="inspectTask(String(value))">{{ value }}</button>
        </template>
        <template #endpointAName="{ row, value }">
          {{ value }}<span v-if="row.endpointAModel">（{{ row.endpointAModel }}）</span>
        </template>
        <template #endpointBName="{ row, value }">
          {{ value }}<span v-if="row.endpointBModel">（{{ row.endpointBModel }}）</span>
        </template>
        <template #status="{ value }">
          <AgStatusBadge :status="String(value) === 'FAILED' ? 'failed' : String(value) === 'SUCCESS' ? 'success' : 'info'" :label="String(value)" />
        </template>
      </AgDataTable>
    </AgCardBox>
    <TaskDetailDrawer :task="taskDetail.currentTask.value" :open="drawerOpen" :loading="taskDetail.loading.value" @close="drawerOpen = false" />
  </section>
</template>
