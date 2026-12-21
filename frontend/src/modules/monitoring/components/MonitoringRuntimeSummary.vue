<script setup lang="ts">
import AgStatusBadge from '../../../components/agione/AgStatusBadge.vue'
import type {MonitoringProtocolItem, MonitoringRuntimeSignal} from '../chartTypes'

defineProps<{
  runtimeSignals: MonitoringRuntimeSignal[]
  protocolItems: MonitoringProtocolItem[]
}>()
</script>

<template>
  <aside class="monitor-runtime-summary">
    <section class="runtime-grid">
      <div v-for="item in runtimeSignals" :key="item.label" class="runtime-signal">
        <span>{{ item.label }}</span>
        <strong>{{ item.value }}</strong>
        <AgStatusBadge :status="item.status" :label="item.status" />
      </div>
    </section>

    <section class="protocol-coverage">
      <div class="protocol-coverage__head">
        <div>
          <p class="eyebrow">Protocol Mix</p>
          <h3>协议覆盖</h3>
        </div>
        <AgStatusBadge status="info" label="top 5" />
      </div>
      <div class="protocol-coverage__list">
        <div v-for="item in protocolItems" :key="item.label" class="protocol-row">
          <div class="protocol-row__title">
            <strong>{{ item.label }}</strong>
            <AgStatusBadge :status="item.status" :label="item.value" />
          </div>
          <div class="protocol-row__bar">
            <span :style="{ width: `${Math.max(item.share, 3)}%` }" />
          </div>
          <p>{{ item.meta }}</p>
        </div>
        <p v-if="protocolItems.length === 0" class="empty-state">暂无协议维度数据。</p>
      </div>
    </section>
  </aside>
</template>

<style scoped>
.monitor-runtime-summary {
  display: grid;
  gap: var(--ui-space-base);
}

.runtime-grid,
.protocol-coverage {
  border: 1px solid var(--ui-border);
  border-radius: var(--ui-radius-lg);
  background: var(--ui-color-surface-soft);
}

.runtime-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--ui-space-sm);
  padding: var(--ui-space-sm);
}

.runtime-signal {
  display: grid;
  gap: var(--ui-space-xs);
  min-width: 0;
  padding: var(--ui-space-md);
  border: 1px solid var(--ui-border);
  border-radius: var(--ui-radius-lg);
  background: var(--ui-color-surface);
}

.runtime-signal span,
.protocol-row p {
  color: var(--ui-text-muted);
  font-size: 12px;
}

.runtime-signal strong {
  color: var(--ui-text-primary);
  font-family: var(--ui-font-mono);
  font-size: 18px;
  font-variant-numeric: tabular-nums;
  overflow-wrap: anywhere;
}

.protocol-coverage {
  display: grid;
  gap: var(--ui-space-base);
  padding: var(--ui-space-base);
}

.protocol-coverage__head,
.protocol-row__title {
  display: flex;
  justify-content: space-between;
  gap: var(--ui-space-base);
  align-items: flex-start;
}

.protocol-coverage h3 {
  font-size: 16px;
}

.protocol-coverage__list {
  display: grid;
  gap: var(--ui-space-md);
}

.protocol-row {
  display: grid;
  gap: var(--ui-space-xs);
}

.protocol-row strong {
  min-width: 0;
  color: var(--ui-text-primary);
  font-size: 13px;
  overflow-wrap: anywhere;
}

.protocol-row__bar {
  height: 8px;
  border-radius: var(--ui-radius-pill);
  background: var(--ui-color-field);
  overflow: hidden;
}

.protocol-row__bar span {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: var(--ui-color-primary);
}

@media (max-width: 820px) {
  .runtime-grid {
    grid-template-columns: 1fr;
  }

  .protocol-coverage__head {
    flex-direction: column;
  }
}
</style>
