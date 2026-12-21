<script setup lang="ts">
import AgStatusBadge from '../../../components/agione/AgStatusBadge.vue'
import type {MonitoringProtocolItem, MonitoringRuntimeSignal, MonitoringTrendSeries} from '../chartTypes'
import MonitoringRuntimeSummary from './MonitoringRuntimeSummary.vue'
import MonitoringTrendPanel from './MonitoringTrendPanel.vue'

defineProps<{
  hasTimeseries: boolean
  tickLabels: string[]
  trafficSeries: MonitoringTrendSeries[]
  reliabilitySeries: MonitoringTrendSeries[]
  runtimeSignals: MonitoringRuntimeSignal[]
  protocolItems: MonitoringProtocolItem[]
}>()
</script>

<template>
  <section class="monitor-chart-board">
    <div class="monitor-chart-board__header">
      <div>
        <p class="eyebrow">Operational Charts</p>
        <h2>运行图表</h2>
      </div>
      <div class="monitor-chart-board__badges">
        <AgStatusBadge status="active" label="live" />
        <AgStatusBadge status="info" label="10s refresh" />
      </div>
    </div>

    <div class="monitor-chart-layout">
      <MonitoringTrendPanel
        title="流量与消耗"
        description="RPM、TPM 与实时吞吐统一观测。"
        chart-label="traffic and token usage trend"
        :has-timeseries="hasTimeseries"
        :tick-labels="tickLabels"
        :series="trafficSeries"
      />
      <MonitoringRuntimeSummary
        :runtime-signals="runtimeSignals"
        :protocol-items="protocolItems"
      />
      <MonitoringTrendPanel
        class="monitor-chart-layout__wide"
        title="异常与延迟"
        description="Error Rate、首 Token P95 与完成 P95 联动排查。"
        chart-label="reliability and latency trend"
        compact
        :has-timeseries="hasTimeseries"
        :tick-labels="tickLabels"
        :series="reliabilitySeries"
      />
    </div>
  </section>
</template>

<style scoped>
.monitor-chart-board {
  display: grid;
  gap: var(--ui-space-base);
  padding: var(--ui-space-base);
  border: 1px solid var(--ui-border);
  border-radius: var(--ui-radius-lg);
  background: var(--ui-color-surface);
  box-shadow: var(--ui-shadow-sm);
}

.monitor-chart-board__header {
  display: flex;
  justify-content: space-between;
  gap: var(--ui-space-base);
  align-items: flex-start;
}

.monitor-chart-board__badges {
  display: flex;
  gap: var(--ui-space-sm);
  align-items: center;
  flex-wrap: wrap;
  justify-content: flex-end;
}

.monitor-chart-layout {
  display: grid;
  grid-template-columns: minmax(0, 1.35fr) minmax(320px, 0.65fr);
  gap: var(--ui-space-base);
  align-items: stretch;
}

.monitor-chart-layout__wide {
  grid-column: 1 / -1;
}

@media (max-width: 1320px) {
  .monitor-chart-layout {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 820px) {
  .monitor-chart-board__header {
    flex-direction: column;
  }

  .monitor-chart-board__badges {
    justify-content: flex-start;
  }
}
</style>
