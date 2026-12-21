<script setup lang="ts">
import {computed, onBeforeUnmount, onMounted, reactive} from 'vue'
import AgCardBox from '../../../components/agione/AgCardBox.vue'
import AgDataTable from '../../../components/agione/AgDataTable.vue'
import AgFilterBox from '../../../components/agione/AgFilterBox.vue'
import AgHeaderBox from '../../../components/agione/AgHeaderBox.vue'
import AgKpiCard from '../../../components/agione/AgKpiCard.vue'
import AgMetricsStrip from '../../../components/agione/AgMetricsStrip.vue'
import AgStatusBadge from '../../../components/agione/AgStatusBadge.vue'
import MonitoringChartBoard from '../components/MonitoringChartBoard.vue'
import {useMockerMonitoring} from '../composables/useMockerMonitoring'
import type {MonitoringStatus} from '../chartTypes'
import type {MockerMetricDimension, MockerMetricTimeseriesPoint} from '../types'

const store = useMockerMonitoring()
const filters = reactive({
  minutes: 30,
  platform: '',
  model: '',
  accessKeyFingerprint: ''
})
let refreshTimer: number | undefined

const totals = computed(() => store.overview.value?.totals)
const rangeMinutes = computed(() => store.overview.value?.rangeMinutes ?? filters.minutes)
const timeseries = computed(() => store.overview.value?.timeseries ?? [])
const modelRows = computed(() => toDimensionRows(store.overview.value?.modelRanking ?? []))
const accessKeyRows = computed(() => toDimensionRows(store.overview.value?.accessKeyRanking ?? []))
const platformRows = computed(() => toDimensionRows(store.overview.value?.platformRanking ?? []))
const protocolRows = computed(() => toDimensionRows(store.overview.value?.protocolRanking ?? []))
const platformOptions = computed(() => store.overview.value?.platformRanking.map(item => item.key) ?? [])
const modelOptions = computed(() => store.overview.value?.modelRanking.map(item => item.key) ?? [])
const accessKeyOptions = computed(() => store.overview.value?.accessKeyRanking.map(item => item.key) ?? [])
const chartTickLabels = computed(() => tickLabelsFor(timeseries.value))
const trafficSeries = computed(() => [
  {
    label: 'RPM',
    value: formatRate(totals.value?.currentRpm),
    hint: `Peak ${formatRate(totals.value?.peakRpm)}`,
    path: pathFor(timeseries.value, 'rpm'),
    areaPath: areaFor(timeseries.value, 'rpm'),
    tone: 'primary' as const
  },
  {
    label: 'TPM',
    value: formatTokenRate(totals.value?.currentTpm),
    hint: `Peak ${formatTokenRate(totals.value?.peakTpm)}`,
    path: pathFor(timeseries.value, 'tpm'),
    areaPath: areaFor(timeseries.value, 'tpm'),
    tone: 'info' as const
  },
  {
    label: 'Tokens/s',
    value: formatTokenRate(totals.value?.currentThroughputTokensPerSecond),
    hint: `Peak ${formatTokenRate(totals.value?.peakThroughputTokensPerSecond)}`,
    path: pathFor(timeseries.value, 'throughputTokensPerSecond'),
    areaPath: areaFor(timeseries.value, 'throughputTokensPerSecond'),
    tone: 'warning' as const
  }
])
const reliabilitySeries = computed(() => [
  {
    label: 'Error Rate',
    value: formatPercent(totals.value?.errorRate),
    hint: `${formatNumber(totals.value?.errorCount)} errors`,
    path: pathFor(timeseries.value, 'errorRate', { top: 40, bottom: 220 }),
    tone: 'danger' as const
  },
  {
    label: 'FT P95',
    value: formatLatency(totals.value?.firstTokenLatencyP95Ms),
    hint: `Max ${formatLatency(totals.value?.maxFirstTokenLatencyMs)}`,
    path: pathFor(timeseries.value, 'firstTokenLatencyP95Ms', { top: 40, bottom: 220 }),
    tone: 'purple' as const
  },
  {
    label: 'Done P95',
    value: formatLatency(totals.value?.completionLatencyP95Ms),
    hint: `Max ${formatLatency(totals.value?.maxCompletionLatencyMs)}`,
    path: pathFor(timeseries.value, 'completionLatencyP95Ms', { top: 40, bottom: 220 }),
    tone: 'success' as const
  }
])
const runtimeSignals = computed<Array<{ label: string; value: string; status: MonitoringStatus }>>(() => [
  { label: 'Current RPM', value: formatRate(totals.value?.currentRpm), status: 'info' },
  { label: 'Current TPM', value: formatTokenRate(totals.value?.currentTpm), status: 'info' },
  { label: 'Tokens/s', value: formatTokenRate(totals.value?.currentThroughputTokensPerSecond), status: 'info' },
  { label: 'Requests', value: formatNumber(totals.value?.activeRequests), status: activeStatus(totals.value?.activeRequests) },
  { label: 'SSE Streams', value: formatNumber(totals.value?.activeStreams), status: activeStatus(totals.value?.activeStreams) },
  { label: 'Virtual Tasks', value: formatNumber(totals.value?.activeVirtualTasks), status: activeStatus(totals.value?.activeVirtualTasks) }
])
const protocolCoverageItems = computed(() => {
  const maxRequests = Math.max(...protocolRows.value.map(item => item.requestCount), 1)
  return protocolRows.value.slice(0, 5).map(item => ({
    label: item.label,
    value: `${formatNumber(item.requestCount)} req`,
    meta: `${formatTokenRate(item.totalTokens)} tokens · Error ${formatPercent(item.errorRate)}`,
    share: (item.requestCount / maxRequests) * 100,
    status: rateStatus(item.errorRate)
  }))
})
const dimensionSections = computed(() => [
  { key: 'model', eyebrow: 'Model Dimension', title: '模型运行排行', rows: modelRows.value },
  { key: 'accessKey', eyebrow: 'AccessKey Dimension', title: 'AK 消耗与异常', rows: accessKeyRows.value },
  { key: 'platform', eyebrow: 'Platform Dimension', title: '平台接入分布', rows: platformRows.value },
  { key: 'protocol', eyebrow: 'Protocol Dimension', title: '协议接入分布', rows: protocolRows.value }
])
const riskRows = computed(() => toRiskRows([
  ...withScope(store.overview.value?.modelRanking ?? [], '模型'),
  ...withScope(store.overview.value?.accessKeyRanking ?? [], 'AK'),
  ...withScope(store.overview.value?.platformRanking ?? [], '平台'),
  ...withScope(store.overview.value?.protocolRanking ?? [], '协议')
]))

const dimensionColumns = [
  { key: 'label', label: 'Dimension' },
  { key: 'requestCountLabel', label: 'Requests', mono: true },
  { key: 'totalTokensLabel', label: 'Tokens', mono: true },
  { key: 'rpmLabel', label: 'Avg RPM', mono: true },
  { key: 'peakRpmLabel', label: 'Peak RPM', mono: true },
  { key: 'errorRate', label: 'Error' },
  { key: 'firstTokenLatencyP95MsLabel', label: 'FT P95', mono: true },
  { key: 'completionLatencyP95MsLabel', label: 'Done P95', mono: true }
]

const riskColumns = [
  { key: 'scope', label: 'Scope' },
  { key: 'label', label: 'Dimension' },
  { key: 'errorCountLabel', label: 'Errors', mono: true },
  { key: 'errorRate', label: 'Error' },
  { key: 'interruptedRateLabel', label: 'Interrupt', mono: true },
  { key: 'firstTokenLatencyP95MsLabel', label: 'FT P95', mono: true }
]

async function refresh() {
  await store.load({
    minutes: filters.minutes,
    platform: filters.platform || undefined,
    model: filters.model || undefined,
    accessKeyFingerprint: filters.accessKeyFingerprint || undefined
  })
}

function resetFilters() {
  filters.platform = ''
  filters.model = ''
  filters.accessKeyFingerprint = ''
  void refresh()
}

function toDimensionRows(items: MockerMetricDimension[]) {
  return items.map(item => ({
    ...item,
    requestCountLabel: formatNumber(item.requestCount),
    totalTokensLabel: formatTokenRate(item.totalTokens),
    rpmLabel: formatRate(item.rpm),
    peakRpmLabel: formatRate(item.peakRpm),
    firstTokenLatencyP95MsLabel: formatLatency(item.firstTokenLatencyP95Ms),
    completionLatencyP95MsLabel: formatLatency(item.completionLatencyP95Ms)
  }))
}

function withScope(items: MockerMetricDimension[], scope: string) {
  return items.map(item => ({...item, scope}))
}

function toRiskRows(items: Array<MockerMetricDimension & { scope: string }>) {
  return items
    .filter(item => item.errorCount > 0 || item.interruptedCount > 0 || item.errorRate > 0)
    .sort((left, right) => {
      const byErrors = right.errorCount - left.errorCount
      if (byErrors !== 0) return byErrors
      return right.errorRate - left.errorRate
    })
    .slice(0, 8)
    .map(item => ({
      ...item,
      errorCountLabel: formatNumber(item.errorCount),
      interruptedRateLabel: formatPercent(item.interruptedRate),
      firstTokenLatencyP95MsLabel: formatLatency(item.firstTokenLatencyP95Ms)
    }))
}

function formatNumber(value?: number) {
  return Math.round(value ?? 0).toLocaleString('en-US')
}

function formatRate(value?: number) {
  return (value ?? 0).toLocaleString('en-US', { maximumFractionDigits: 2 })
}

function formatDecimal(value?: number) {
  return (value ?? 0).toLocaleString('en-US', { maximumFractionDigits: 2 })
}

function formatTokenRate(value?: number) {
  const normalized = value ?? 0
  if (normalized >= 1_000_000_000) return `${formatDecimal(normalized / 1_000_000_000)}B`
  if (normalized >= 1_000_000) return `${formatDecimal(normalized / 1_000_000)}M`
  if (normalized >= 1_000) return `${formatDecimal(normalized / 1_000)}K`
  return formatDecimal(normalized)
}

function formatPercent(value?: number) {
  return `${formatDecimal(value)}%`
}

function formatLatency(value?: number) {
  return `${formatRate(value)} ms`
}

function formatRange(minutes?: number) {
  const normalized = minutes ?? 0
  if (normalized >= 1440) return `${formatDecimal(normalized / 1440)}d`
  if (normalized >= 60) return `${formatDecimal(normalized / 60)}h`
  return `${normalized}m`
}

function eventStatus(severity: string) {
  return severity === 'error' ? 'error' : 'warning'
}

function rateStatus(errorRate?: number): MonitoringStatus {
  if ((errorRate ?? 0) >= 10) return 'error'
  if ((errorRate ?? 0) >= 2) return 'warning'
  return 'success'
}

function activeStatus(value?: number): MonitoringStatus {
  return (value ?? 0) > 0 ? 'success' : 'muted'
}

function tickLabelsFor(points: MockerMetricTimeseriesPoint[]) {
  if (points.length === 0) {
    return ['--:--', '--:--', '--:--', '--:--', '--:--']
  }
  const indexes = [0, 0.25, 0.5, 0.75, 1].map(ratio => Math.round((points.length - 1) * ratio))
  return indexes.map(index => formatTick(points[index]))
}

function formatTick(point?: MockerMetricTimeseriesPoint) {
  if (!point) return '--:--'
  const normalized = point.minute.includes('T') ? point.minute.split('T')[1] : point.minute
  return normalized.slice(0, 5) || point.minute
}

function pathFor(
  points: MockerMetricTimeseriesPoint[],
  key: keyof MockerMetricTimeseriesPoint,
  options: { top?: number; bottom?: number; left?: number; right?: number } = {}
) {
  if (points.length === 0) {
    return ''
  }
  const top = options.top ?? 42
  const bottom = options.bottom ?? 250
  const left = options.left ?? 46
  const right = options.right ?? 860
  const values = points.map(point => Number(point[key]) || 0)
  const max = Math.max(...values, 1)
  return points.map((point, index) => {
    const x = xFor(index, points.length, left, right)
    const y = bottom - ((Number(point[key]) || 0) / max) * (bottom - top)
    return `${index === 0 ? 'M' : 'L'} ${x.toFixed(1)} ${y.toFixed(1)}`
  }).join(' ')
}

function areaFor(
  points: MockerMetricTimeseriesPoint[],
  key: keyof MockerMetricTimeseriesPoint,
  options: { top?: number; bottom?: number; left?: number; right?: number } = {}
) {
  const path = pathFor(points, key, options)
  if (!path) return ''
  const bottom = options.bottom ?? 250
  const left = options.left ?? 46
  const right = options.right ?? 860
  const lastX = xFor(points.length - 1, points.length, left, right)
  return `${path} L ${lastX.toFixed(1)} ${bottom} L ${left} ${bottom} Z`
}

function xFor(index: number, total: number, left: number, right: number) {
  return left + (index / Math.max(1, total - 1)) * (right - left)
}

onMounted(async () => {
  await refresh()
  refreshTimer = window.setInterval(refresh, 10_000)
})

onBeforeUnmount(() => {
  if (refreshTimer) {
    window.clearInterval(refreshTimer)
  }
})
</script>

<template>
  <section class="ag-main-box monitor-page">
    <AgHeaderBox
      eyebrow="Mocker Observability"
      title="模型监控"
      subtitle="窗口运行、实时状态、维度风险和异常事件。"
    >
      <template #actions>
        <AgStatusBadge status="active" label="Active" />
        <span class="ag-status-badge ag-status-badge--info">Range {{ formatRange(rangeMinutes) }}</span>
        <button type="button" class="ag-button ag-button--primary" :disabled="store.loading.value" @click="refresh">
          {{ store.loading.value ? '刷新中...' : '刷新' }}
        </button>
      </template>
    </AgHeaderBox>

    <AgFilterBox>
      <select v-model.number="filters.minutes" @change="refresh">
        <option :value="15">最近 15 分钟</option>
        <option :value="30">最近 30 分钟</option>
        <option :value="60">最近 1 小时</option>
        <option :value="360">最近 6 小时</option>
        <option :value="1440">最近 24 小时</option>
      </select>
      <select v-model="filters.platform" @change="refresh">
        <option value="">全部平台</option>
        <option v-for="item in platformOptions" :key="item" :value="item">{{ item }}</option>
      </select>
      <select v-model="filters.model" @change="refresh">
        <option value="">全部模型</option>
        <option v-for="item in modelOptions" :key="item" :value="item">{{ item }}</option>
      </select>
      <select v-model="filters.accessKeyFingerprint" @change="refresh">
        <option value="">全部 AK</option>
        <option v-for="item in accessKeyOptions" :key="item" :value="item">{{ item }}</option>
      </select>
      <template #actions>
        <button type="button" class="ag-button" @click="resetFilters">重置</button>
      </template>
    </AgFilterBox>

    <p v-if="store.errorMessage.value" class="error-banner">{{ store.errorMessage.value }}</p>

    <div class="monitor-priority-grid">
      <AgKpiCard title="Requests" :value="formatNumber(totals?.requestCount)" :hint="`Success ${formatPercent(totals?.successRate)}`" trend="Window" trend-type="success" />
      <AgKpiCard title="Tokens" :value="formatTokenRate(totals?.totalTokens)" :hint="`Output ${formatTokenRate(totals?.outputTokens)}`" trend="Window" trend-type="info" />
      <AgKpiCard title="Avg RPM" :value="formatRate(totals?.rpm)" :hint="`TPM ${formatTokenRate(totals?.tpm)}`" trend="Window" trend-type="info" />
      <AgKpiCard title="Peak RPM" :value="formatRate(totals?.peakRpm)" :hint="`Peak TPM ${formatTokenRate(totals?.peakTpm)}`" trend="Peak" trend-type="warning" />
      <AgKpiCard title="Error Rate" :value="formatPercent(totals?.errorRate)" :hint="`Errors ${formatNumber(totals?.errorCount)}`" trend="Window" :trend-type="rateStatus(totals?.errorRate)" />
    </div>

    <AgMetricsStrip
      :cols="6"
      :items="[
        { label: '首 Token P95', value: formatLatency(totals?.firstTokenLatencyP95Ms) },
        { label: '首 Token P99', value: formatLatency(totals?.firstTokenLatencyP99Ms) },
        { label: '完成耗时 P95', value: formatLatency(totals?.completionLatencyP95Ms) },
        { label: '完成耗时 P99', value: formatLatency(totals?.completionLatencyP99Ms) },
        { label: '中断率', value: formatPercent(totals?.interruptedRate) },
        { label: '认证拒绝', value: formatNumber(totals?.authFailureCount) }
      ]"
    />

    <MonitoringChartBoard
      :has-timeseries="timeseries.length > 0"
      :tick-labels="chartTickLabels"
      :traffic-series="trafficSeries"
      :reliability-series="reliabilitySeries"
      :runtime-signals="runtimeSignals"
      :protocol-items="protocolCoverageItems"
    />

    <div class="dimension-grid">
      <AgCardBox v-for="section in dimensionSections" :key="section.key" :title="section.title" :eyebrow="section.eyebrow">
        <AgDataTable :columns="dimensionColumns" :rows="section.rows">
          <template #errorRate="{ value }">
            <AgStatusBadge :status="rateStatus(Number(value))" :label="formatPercent(Number(value))" />
          </template>
        </AgDataTable>
      </AgCardBox>
    </div>

    <div class="monitor-events-grid">
      <AgCardBox title="异常维度" eyebrow="Risk Ranking">
        <AgDataTable :columns="riskColumns" :rows="riskRows">
          <template #errorRate="{ value }">
            <AgStatusBadge :status="rateStatus(Number(value))" :label="formatPercent(Number(value))" />
          </template>
        </AgDataTable>
      </AgCardBox>

      <AgCardBox title="实时事件" eyebrow="Live Events">
        <div class="event-list">
          <div v-for="event in store.overview.value?.liveEvents ?? []" :key="event.occurredAt + event.message" class="event-row">
            <span class="mono-cell">{{ event.occurredAt }}</span>
            <span>{{ event.model }} · {{ event.message }}</span>
            <AgStatusBadge :status="eventStatus(event.severity)" :label="event.severity" />
          </div>
          <p v-if="(store.overview.value?.liveEvents.length ?? 0) === 0" class="empty-state">暂无实时异常事件。</p>
        </div>
      </AgCardBox>
    </div>
  </section>
</template>

<style scoped>
.monitor-page {
  gap: var(--ui-space-lg);
}

.monitor-priority-grid {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: var(--ui-space-base);
}

.dimension-grid,
.monitor-events-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--ui-space-base);
  align-items: start;
}

.event-list {
  display: grid;
  gap: var(--ui-space-sm);
}

.event-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: var(--ui-space-sm);
  align-items: center;
  padding: var(--ui-space-sm) var(--ui-space-md);
  border: 1px solid var(--ui-border);
  border-radius: var(--ui-radius-lg);
  background: var(--ui-color-surface-soft);
}

.event-row {
  grid-template-columns: 190px minmax(0, 1fr) auto;
}

.event-row span {
  color: var(--ui-text-muted);
  font-size: 12px;
}

@media (max-width: 1480px) {
  .monitor-priority-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 1180px) {
  .dimension-grid,
  .monitor-events-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 760px) {
  .monitor-priority-grid {
    grid-template-columns: 1fr;
  }

  .event-row {
    grid-template-columns: 1fr;
  }
}
</style>
