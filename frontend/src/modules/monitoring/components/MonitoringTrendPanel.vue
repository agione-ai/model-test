<script setup lang="ts">
import {computed} from 'vue'
import type {MonitoringTrendSeries} from '../chartTypes'

const props = defineProps<{
  title: string
  description: string
  chartLabel: string
  compact?: boolean
  hasTimeseries: boolean
  tickLabels: string[]
  series: MonitoringTrendSeries[]
}>()

const chartConfig = computed(() => props.compact
  ? { viewBox: '0 0 900 260', lines: [40, 85, 130, 175, 220], bottom: 220, heightClass: 'monitor-trend-canvas--compact' }
  : { viewBox: '0 0 900 300', lines: [42, 94, 146, 198, 250], bottom: 250, heightClass: '' })
</script>

<template>
  <section class="monitor-trend-panel">
    <div class="monitor-trend-panel__head">
      <div>
        <h3>{{ title }}</h3>
        <p>{{ description }}</p>
      </div>
      <div class="monitor-trend-legend">
        <span v-for="item in series" :key="item.label">
          <i :class="['legend-dot', `legend-dot--${item.tone}`]" />
          {{ item.label }}
        </span>
      </div>
    </div>

    <div class="monitor-trend-canvas" :class="chartConfig.heightClass">
      <svg :viewBox="chartConfig.viewBox" :aria-label="chartLabel">
        <g class="chart-grid">
          <line x1="46" :y1="chartConfig.lines[0]" x2="46" :y2="chartConfig.bottom" />
          <line
            v-for="line in chartConfig.lines"
            :key="line"
            x1="46"
            :y1="line"
            x2="860"
            :y2="line"
          />
        </g>
        <path
          v-for="item in series.filter(entry => entry.areaPath)"
          :key="`${item.label}-area`"
          :class="['chart-area', `chart-area--${item.tone}`]"
          :d="item.areaPath"
        />
        <path
          v-for="item in series"
          :key="item.label"
          :class="['chart-line', `chart-line--${item.tone}`]"
          :d="item.path"
        />
        <g v-if="!compact" class="chart-axis-labels">
          <text v-for="(label, index) in tickLabels" :key="`${label}-${index}`" :x="46 + index * 203" y="284">{{ label }}</text>
        </g>
      </svg>
      <p v-if="!hasTimeseries" class="monitor-trend-empty">暂无趋势数据。</p>
    </div>

    <div class="monitor-trend-stats">
      <div v-for="item in series" :key="`${item.label}-stat`">
        <span>{{ item.label }}</span>
        <strong>{{ item.value }}</strong>
        <small>{{ item.hint }}</small>
      </div>
    </div>
  </section>
</template>

<style scoped>
.monitor-trend-panel {
  display: grid;
  gap: var(--ui-space-base);
  padding: var(--ui-space-base);
  border: 1px solid var(--ui-border);
  border-radius: var(--ui-radius-lg);
  background: var(--ui-color-surface-soft);
}

.monitor-trend-panel__head {
  display: flex;
  justify-content: space-between;
  gap: var(--ui-space-base);
  align-items: flex-start;
}

.monitor-trend-panel h3 {
  font-size: 16px;
}

.monitor-trend-panel p {
  color: var(--ui-text-muted);
  font-size: 12px;
}

.monitor-trend-legend {
  display: flex;
  gap: var(--ui-space-sm);
  align-items: center;
  flex-wrap: wrap;
  justify-content: flex-end;
  color: var(--ui-text-muted);
  font-size: 12px;
}

.monitor-trend-legend span {
  display: inline-flex;
  gap: var(--ui-space-xs);
  align-items: center;
}

.legend-dot {
  width: 9px;
  height: 9px;
  border-radius: var(--ui-radius-pill);
}

.legend-dot--primary,
.chart-line--primary {
  background: var(--ui-color-primary);
  stroke: var(--ui-color-primary);
}

.legend-dot--info,
.chart-line--info {
  background: var(--ui-color-info);
  stroke: var(--ui-color-info);
}

.legend-dot--warning,
.chart-line--warning {
  background: var(--ui-color-warning);
  stroke: var(--ui-color-warning);
}

.legend-dot--danger,
.chart-line--danger {
  background: var(--ui-color-danger);
  stroke: var(--ui-color-danger);
}

.legend-dot--purple,
.chart-line--purple {
  background: var(--ui-color-purple);
  stroke: var(--ui-color-purple);
}

.legend-dot--success,
.chart-line--success {
  background: var(--ui-color-success);
  stroke: var(--ui-color-success);
}

.monitor-trend-canvas {
  position: relative;
  min-height: 290px;
  border: 1px solid var(--ui-border);
  border-radius: var(--ui-radius-lg);
  background: var(--ui-color-field);
  overflow: hidden;
}

.monitor-trend-canvas--compact {
  min-height: 250px;
}

.monitor-trend-canvas svg {
  display: block;
  width: 100%;
  height: 100%;
  min-height: inherit;
}

.chart-grid line {
  stroke: var(--ui-border);
}

.chart-axis-labels text {
  fill: var(--ui-text-muted);
  font-family: var(--ui-font-mono);
  font-size: 11px;
}

.chart-line {
  fill: none;
  stroke-linecap: round;
  stroke-linejoin: round;
  stroke-width: 3;
}

.chart-area {
  stroke: none;
  opacity: 0.12;
}

.chart-area--primary {
  fill: var(--ui-color-primary);
}

.chart-area--info {
  fill: var(--ui-color-info);
}

.chart-area--warning {
  fill: var(--ui-color-warning);
}

.monitor-trend-empty {
  position: absolute;
  inset: 0;
  display: grid;
  place-items: center;
  color: var(--ui-text-muted);
  font-size: 13px;
}

.monitor-trend-stats {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: var(--ui-space-sm);
}

.monitor-trend-stats div {
  display: grid;
  gap: var(--ui-space-xs);
  min-width: 0;
  padding: var(--ui-space-md);
  border: 1px solid var(--ui-border);
  border-radius: var(--ui-radius-lg);
  background: var(--ui-color-surface);
}

.monitor-trend-stats span,
.monitor-trend-stats small {
  color: var(--ui-text-muted);
  font-size: 12px;
}

.monitor-trend-stats strong {
  color: var(--ui-text-primary);
  font-family: var(--ui-font-mono);
  font-size: 18px;
  font-variant-numeric: tabular-nums;
  overflow-wrap: anywhere;
}

@media (max-width: 820px) {
  .monitor-trend-panel__head {
    flex-direction: column;
  }

  .monitor-trend-legend {
    justify-content: flex-start;
  }

  .monitor-trend-stats {
    grid-template-columns: 1fr;
  }
}
</style>
