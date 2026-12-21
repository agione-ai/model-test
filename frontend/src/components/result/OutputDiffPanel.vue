<script setup lang="ts">
import {computed} from 'vue'
import type {RequestMetrics} from '../../shared/types/task'

type DiffRow = {
  type: 'context' | 'added' | 'removed'
  oldLine: number | null
  newLine: number | null
  oldText: string
  newText: string
}

const props = defineProps<{
  endpointA: RequestMetrics | null
  endpointB: RequestMetrics | null
}>()

const leftText = computed(() => props.endpointA?.responseProtocolText || props.endpointA?.rawOutputText || '')
const rightText = computed(() => props.endpointB?.responseProtocolText || props.endpointB?.rawOutputText || '')
const diffRows = computed(() => buildDiffRows(leftText.value, rightText.value))

function buildDiffRows(left: string, right: string): DiffRow[] {
  const leftLines = left.split('\n')
  const rightLines = right.split('\n')
  const leftLength = Math.min(leftLines.length, 300)
  const rightLength = Math.min(rightLines.length, 300)
  const a = leftLines.slice(0, leftLength)
  const b = rightLines.slice(0, rightLength)

  const dp = Array.from({ length: leftLength + 1 }, () => Array(rightLength + 1).fill(0))
  for (let i = leftLength - 1; i >= 0; i -= 1) {
    for (let j = rightLength - 1; j >= 0; j -= 1) {
      dp[i][j] = a[i] === b[j] ? dp[i + 1][j + 1] + 1 : Math.max(dp[i + 1][j], dp[i][j + 1])
    }
  }

  const rows: DiffRow[] = []
  let i = 0
  let j = 0
  while (i < leftLength && j < rightLength) {
    if (a[i] === b[j]) {
      rows.push({
        type: 'context',
        oldLine: i + 1,
        newLine: j + 1,
        oldText: a[i],
        newText: b[j]
      })
      i += 1
      j += 1
      continue
    }

    if (dp[i + 1][j] >= dp[i][j + 1]) {
      rows.push({
        type: 'removed',
        oldLine: i + 1,
        newLine: null,
        oldText: a[i],
        newText: ''
      })
      i += 1
    } else {
      rows.push({
        type: 'added',
        oldLine: null,
        newLine: j + 1,
        oldText: '',
        newText: b[j]
      })
      j += 1
    }
  }

  while (i < leftLength) {
    rows.push({
      type: 'removed',
      oldLine: i + 1,
      newLine: null,
      oldText: a[i],
      newText: ''
    })
    i += 1
  }

  while (j < rightLength) {
    rows.push({
      type: 'added',
      oldLine: null,
      newLine: j + 1,
      oldText: '',
      newText: b[j]
    })
    j += 1
  }

  if (rows.length === 0) {
    return [{ type: 'context', oldLine: null, newLine: null, oldText: '暂无差异数据', newText: '暂无差异数据' }]
  }

  return rows
}
</script>

<template>
  <section class="panel diff-panel">
    <div class="panel-header">
      <div>
        <p class="eyebrow">Output Diff</p>
        <h3>差异摘要</h3>
      </div>
    </div>

    <div class="gitlab-diff">
      <div class="gitlab-diff__header">
        <span>模型 A</span>
        <span>模型 B</span>
      </div>
      <div class="gitlab-diff__body">
        <div
          v-for="(row, index) in diffRows"
          :key="`${index}-${row.oldLine}-${row.newLine}-${row.oldText}-${row.newText}`"
          class="gitlab-diff__row"
          :class="`gitlab-diff__row--${row.type}`"
        >
          <span class="gitlab-diff__line">{{ row.oldLine ?? '' }}</span>
          <code class="gitlab-diff__code">{{ row.oldText || ' ' }}</code>
          <span class="gitlab-diff__line">{{ row.newLine ?? '' }}</span>
          <code class="gitlab-diff__code">{{ row.newText || ' ' }}</code>
        </div>
      </div>
    </div>
  </section>
</template>

<style scoped>
.gitlab-diff {
  border: 1px solid var(--border);
  border-radius: var(--ui-radius-lg);
  overflow: auto;
  background: var(--ui-color-field);
}

.gitlab-diff__header,
.gitlab-diff__row {
  display: grid;
  grid-template-columns: 56px minmax(0, 1fr) 56px minmax(0, 1fr);
}

.gitlab-diff__header {
  background: var(--ui-color-surface-soft);
  font-size: 12px;
  color: var(--text-muted);
  font-weight: 650;
}

.gitlab-diff__header span {
  padding: 10px 12px;
  border-bottom: 1px solid var(--border);
}

.gitlab-diff__header span:nth-child(2),
.gitlab-diff__header span:nth-child(4) {
  border-left: 1px solid var(--border);
}

.gitlab-diff__line {
  padding: 8px 10px;
  text-align: right;
  color: var(--text-muted);
  user-select: none;
  border-right: 1px solid var(--ui-border);
}

.gitlab-diff__code {
  display: block;
  padding: 8px 12px;
  white-space: pre;
  overflow-x: auto;
  font-family: var(--ui-font-mono);
}

.gitlab-diff__row + .gitlab-diff__row {
  border-top: 1px solid var(--ui-border);
}

.gitlab-diff__row--added {
  background: var(--ui-color-success-soft);
}

.gitlab-diff__row--removed {
  background: var(--ui-color-danger-soft);
}

.gitlab-diff__row--context {
  background: transparent;
}
</style>
