<script setup lang="ts">
import {computed} from 'vue'
import type {RequestMetrics} from '../../shared/types/task'

const props = defineProps<{
  title: string
  metrics: RequestMetrics | null
  mode: 'visual' | 'plain'
}>()

const displayText = computed(() => {
  if (props.mode === 'plain') {
    const protocolText = props.metrics?.responseProtocolText ?? ''
    if (protocolText) {
      return protocolText
    }
  }
  return props.metrics?.rawOutputText ?? ''
})

const displayLines = computed(() => {
  const text = displayText.value
  if (!text) {
    return []
  }
  return text.split('\n')
})

const truncatedMessage = computed(() => {
  if (props.mode === 'plain' && props.metrics?.responseProtocolText) {
    return props.metrics.responseProtocolTruncated ? '协议报文已截断展示' : ''
  }
  return props.metrics?.rawOutputTruncated ? '输出已截断展示' : ''
})

const statusClass = computed(() => props.metrics?.finishedAt ? 'status-badge--green' : 'status-badge--orange')
</script>

<template>
  <article class="panel output-pane">
    <div class="panel-header">
      <div>
        <p class="eyebrow">{{ title }}</p>
        <h3>{{ metrics?.endpointName ?? '-' }}</h3>
      </div>
      <div class="status-badge" :class="statusClass">{{ metrics?.finishedAt ? 'DONE' : 'STREAMING' }}</div>
    </div>
    <div class="meta-grid">
      <span>开始: {{ metrics?.requestStartedAt ?? '-' }}</span>
      <span>首Token: {{ metrics?.firstTokenAt ?? '-' }}</span>
      <span>结束: {{ metrics?.finishedAt ?? '-' }}</span>
      <span>输出Tokens: {{ metrics?.outputTokens ?? '-' }}</span>
    </div>
    <p v-if="metrics?.errorMessage" class="error">{{ metrics.errorMessage }}</p>

    <template v-if="mode === 'visual'">
      <pre v-if="displayText" class="visual-output">{{ displayText }}</pre>
      <p v-else class="empty-state">暂无输出</p>
    </template>
    <template v-else>
      <div v-if="displayLines.length > 0" class="transcript-viewer">
        <div v-for="(line, index) in displayLines" :key="`${index}-${line}`" class="transcript-row">
          <span class="transcript-line-number">{{ index + 1 }}</span>
          <code class="transcript-line-content">{{ line || ' ' }}</code>
        </div>
      </div>
      <p v-else class="empty-state">暂无输出</p>
    </template>

    <p v-if="truncatedMessage" class="submit-hint">{{ truncatedMessage }}</p>
  </article>
</template>

<style scoped>
.output-pane {
  min-height: 420px;
}

.meta-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--ui-space-sm);
  color: var(--text-muted);
  font-size: 12px;
  margin-bottom: var(--ui-space-md);
}

.visual-output {
  min-height: 280px;
  padding: var(--ui-space-base);
  border: 1px solid var(--border);
  border-radius: var(--ui-radius-lg);
  background: var(--ui-color-field);
  white-space: pre-wrap;
  word-break: break-word;
}

.transcript-viewer {
  border: 1px solid var(--border);
  border-radius: var(--ui-radius-lg);
  background: var(--ui-color-field);
  overflow: auto;
}

.transcript-row {
  display: grid;
  grid-template-columns: 56px minmax(0, 1fr);
}

.transcript-row + .transcript-row {
  border-top: 1px solid var(--ui-border);
}

.transcript-line-number {
  padding: 8px 10px;
  color: var(--text-muted);
  text-align: right;
  border-right: 1px solid var(--ui-border);
  user-select: none;
}

.transcript-line-content {
  display: block;
  padding: 8px 12px;
  white-space: pre;
  font-family: var(--ui-font-mono);
}
</style>
