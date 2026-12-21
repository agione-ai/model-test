<script setup lang="ts">
import {computed, ref} from 'vue'
import InspectionResultDrawer from './InspectionResultDrawer.vue'
import type {InspectionFailureSummary, InspectionResult, RequestMetrics} from '../../shared/types/task'

const props = defineProps<{
  result: InspectionResult | null
}>()

const selectedItem = ref<RequestMetrics | null>(null)
const drawerOpen = ref(false)

const failureSummary = computed<InspectionFailureSummary[]>(() => {
  const buckets = new Map<string, number>()
  for (const item of props.result?.items ?? []) {
    if (item.success) continue
    const label = classifyFailure(item)
    buckets.set(label, (buckets.get(label) ?? 0) + 1)
  }
  return Array.from(buckets.entries()).map(([label, count]) => ({ label, count }))
})

function openDetail(item: RequestMetrics) {
  selectedItem.value = item
  drawerOpen.value = true
}

function classifyFailure(item: RequestMetrics) {
  const message = `${item.errorCode ?? ''} ${item.errorMessage ?? ''} ${item.errorBodyPreview ?? ''}`.toLowerCase()
  if (message.includes('401') || message.includes('403') || message.includes('auth') || message.includes('api key') || message.includes('unauthorized')) {
    return '鉴权失败'
  }
  if (message.includes('timeout') || message.includes('timed out')) {
    return '请求超时'
  }
  if (message.includes('404') || message.includes('not found')) {
    return '路径错误'
  }
  if (message.includes('400') || message.includes('422') || message.includes('invalid')) {
    return '请求参数错误'
  }
  if (message.includes('500') || message.includes('502') || message.includes('503') || message.includes('504')) {
    return '服务端错误'
  }
  if (message.includes('parse') || message.includes('json')) {
    return '返回解析错误'
  }
  return '其他错误'
}

function statusClass(success: boolean) {
  return success ? 'status-badge--green' : 'status-badge--red'
}
</script>

<template>
  <section class="panel" v-if="result">
    <div class="panel-header">
      <div>
        <p class="eyebrow">Inspection Result</p>
        <h2>巡检报告</h2>
      </div>
    </div>
    <div class="summary-cards summary-cards--compact">
      <article class="summary-card summary-card--compact" data-accent="info"><p>总数</p><strong>{{ result.totalCount }}</strong></article>
      <article class="summary-card summary-card--compact" data-accent="success"><p>成功</p><strong>{{ result.successCount }}</strong></article>
      <article class="summary-card summary-card--compact" data-accent="danger"><p>失败</p><strong>{{ result.failureCount }}</strong></article>
    </div>
    <section class="subsection-box" v-if="failureSummary.length > 0">
      <div class="panel-header">
        <div>
          <p class="eyebrow">Failure Summary</p>
          <h3>失败原因聚合</h3>
        </div>
      </div>
      <div class="summary-cards summary-cards--compact">
        <article v-for="item in failureSummary" :key="item.label" class="summary-card summary-card--compact" data-accent="danger">
          <p>{{ item.label }}</p>
          <strong>{{ item.count }}</strong>
        </article>
      </div>
      <p class="field-hint">CSV 导出中已包含 failureCategory,count 汇总段。</p>
    </section>
    <table>
      <thead>
        <tr>
          <th>模型</th>
          <th>状态</th>
          <th>开始</th>
          <th>首Token</th>
          <th>结束</th>
          <th>总耗时</th>
          <th>OutputTokens</th>
          <th>错误</th>
          <th>详情</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="item in result.items" :key="item.endpointName + item.requestIndex">
          <td>{{ item.endpointName }}</td>
          <td><span class="status-badge" :class="statusClass(item.success)">{{ item.success ? 'SUCCESS' : 'FAILED' }}</span></td>
          <td>{{ item.requestStartedAt ?? '-' }}</td>
          <td>{{ item.firstTokenAt ?? '-' }}</td>
          <td>{{ item.finishedAt ?? '-' }}</td>
          <td>{{ item.totalTimeMs }}</td>
          <td>{{ item.outputTokens }}</td>
          <td>{{ item.errorMessage ?? '-' }}</td>
          <td><button class="text-action" @click="openDetail(item)">查看</button></td>
        </tr>
      </tbody>
    </table>
    <InspectionResultDrawer :item="selectedItem" :open="drawerOpen" @close="drawerOpen = false" />
  </section>
</template>
