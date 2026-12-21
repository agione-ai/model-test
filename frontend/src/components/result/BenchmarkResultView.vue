<script setup lang="ts">
import {computed} from 'vue'
import {csvDownloadUrl} from '../../api/benchmark'
import SingleOutputComparePanel from './SingleOutputComparePanel.vue'
import InspectionResultTable from './InspectionResultTable.vue'
import type {BenchmarkTaskResponse, RequestMetrics} from '../../shared/types/task'

const props = defineProps<{
  task: BenchmarkTaskResponse | null
  streamA?: RequestMetrics | null
  streamB?: RequestMetrics | null
  csvDownloadPath?: string | null
}>()

const compareA = computed(() => props.streamA ?? props.task?.result?.single?.endpointA ?? null)
const compareB = computed(() => props.streamB ?? props.task?.result?.single?.endpointB ?? null)
const downloadHref = computed(() => props.csvDownloadPath ? csvDownloadUrl(props.csvDownloadPath) : '')
</script>

<template>
  <section class="panel result-panel">
    <div class="panel-header">
      <div>
        <p class="eyebrow">Result Analysis</p>
        <h2>当前结果</h2>
      </div>
      <a v-if="downloadHref" class="button-link compact" :href="downloadHref">下载 CSV</a>
    </div>

    <template v-if="task?.taskType === 'COMPARE'">
      <SingleOutputComparePanel :endpoint-a="compareA" :endpoint-b="compareB" />
    </template>

    <template v-else-if="task?.taskType === 'INSPECTION'">
      <InspectionResultTable :result="task.result?.inspection ?? null" />
    </template>

    <p v-else class="empty-state">暂无任务，请先发起测试或巡检。</p>
  </section>
</template>
