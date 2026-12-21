<script setup lang="ts">
import {onBeforeUnmount, onMounted} from 'vue'
import AgHeaderBox from '../../../components/agione/AgHeaderBox.vue'
import AgStatusBadge from '../../../components/agione/AgStatusBadge.vue'
import InspectionRunForm from '../../../components/inspection/InspectionRunForm.vue'
import InspectionLiveProgressTable from '../../../components/inspection/InspectionLiveProgressTable.vue'
import BenchmarkResultView from '../../../components/result/BenchmarkResultView.vue'
import {useInspectionTask} from '../composables/useInspectionTask'
import {useInspectionStream} from '../composables/useInspectionStream'
import {useModelRegistry} from '../../models/composables/useModelRegistry'

const inspectionStore = useInspectionTask()
const inspectionStream = useInspectionStream()
const modelStore = useModelRegistry()

async function submitInspection(payload: {
  modelIds: string[]
  prompt: string
  maxTokens: number
  maxParallelism: number
  connectTimeoutSeconds: number
  readTimeoutSeconds: number
  writeTimeoutSeconds: number
}) {
  await inspectionStore.submit(payload)
  if (inspectionStore.currentTask.value?.taskType === 'INSPECTION') {
    inspectionStream.openStream(inspectionStore.currentTask.value.taskId)
  }
}

onMounted(async () => {
  await modelStore.loadModels()
})

onBeforeUnmount(() => {
  inspectionStream.closeStream()
  inspectionStore.stopPolling()
})
</script>

<template>
  <section class="page-stack">
    <AgHeaderBox eyebrow="Inspection" title="模型巡检" subtitle="批量触发已启用模型的健康检查，并实时观察请求进度。">
      <template #actions>
        <AgStatusBadge status="info" :label="`${modelStore.items.value.length} Models`" />
      </template>
    </AgHeaderBox>
    <InspectionRunForm :models="modelStore.items.value" :loading="inspectionStore.loading.value" @submit="submitInspection" />
    <InspectionLiveProgressTable :items="inspectionStream.items.value" />
    <p v-if="inspectionStore.errorMessage.value || inspectionStream.streamError.value" class="error-banner">{{ inspectionStore.errorMessage.value || inspectionStream.streamError.value }}</p>
    <BenchmarkResultView :task="inspectionStore.currentTask.value" :csv-download-path="inspectionStore.currentTask.value?.result?.csvDownloadPath ?? null" />
  </section>
</template>
