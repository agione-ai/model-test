<script setup lang="ts">
import {computed, ref, watch} from 'vue'
import type {BenchmarkTaskResponse} from '../shared/types/task'

const props = defineProps<{
  task: BenchmarkTaskResponse | null
  open: boolean
  loading?: boolean
}>()

const emit = defineEmits<{
  close: []
}>()

const activeTab = ref<'overview' | 'request' | 'model-request' | 'raw' | 'output'>('overview')

watch(
  () => props.open,
  open => {
    if (open) activeTab.value = 'overview'
  }
)

const rawPayload = computed(() => {
  if (!props.task) return '{}'
  return JSON.stringify(maskSensitive(props.task), null, 2)
})

const maskedRequestText = computed(() => {
  if (!props.task) {
    return '{}'
  }
  return JSON.stringify(maskSensitive(props.task.request), null, 2)
})

const outputText = computed(() => {
  if (!props.task?.result) {
    return '暂无输出'
  }
  if (props.task.taskType === 'COMPARE') {
    return JSON.stringify({
      endpointA: props.task.result.single?.endpointA?.rawOutputText ?? '',
      endpointB: props.task.result.single?.endpointB?.rawOutputText ?? ''
    }, null, 2)
  }
  return JSON.stringify(props.task.result.inspection?.items.map(item => ({
    endpointName: item.endpointName,
    rawOutputText: item.rawOutputText,
    errorMessage: item.errorMessage
  })) ?? [], null, 2)
})

const modelPayloadSections = computed(() => {
  if (!props.task?.result) {
    return []
  }
  if (props.task.taskType === 'COMPARE') {
    return [
      {
        title: '模型 A',
        endpointName: props.task.result.single?.endpointA?.endpointName ?? 'endpointA',
        requestUrl: props.task.result.single?.endpointA?.requestUrl ?? '-',
        requestHeaders: maskHeaderJsonText(props.task.result.single?.endpointA?.requestHeaders ?? ''),
        requestBody: props.task.result.single?.endpointA?.requestBody ?? '-',
        readableOutput: props.task.result.single?.endpointA?.rawOutputText ?? '暂无输出',
        rawResponse: props.task.result.single?.endpointA?.responseProtocolText ?? '暂无原始报文',
        errorMessage: props.task.result.single?.endpointA?.errorMessage ?? '-'
      },
      {
        title: '模型 B',
        endpointName: props.task.result.single?.endpointB?.endpointName ?? 'endpointB',
        requestUrl: props.task.result.single?.endpointB?.requestUrl ?? '-',
        requestHeaders: maskHeaderJsonText(props.task.result.single?.endpointB?.requestHeaders ?? ''),
        requestBody: props.task.result.single?.endpointB?.requestBody ?? '-',
        readableOutput: props.task.result.single?.endpointB?.rawOutputText ?? '暂无输出',
        rawResponse: props.task.result.single?.endpointB?.responseProtocolText ?? '暂无原始报文',
        errorMessage: props.task.result.single?.endpointB?.errorMessage ?? '-'
      }
    ]
  }
  return (props.task.result.inspection?.items ?? []).map(item => ({
    title: item.endpointName,
    endpointName: item.endpointName,
    requestUrl: item.requestUrl ?? '-',
    requestHeaders: maskHeaderJsonText(item.requestHeaders ?? ''),
    requestBody: item.requestBody ?? '-',
    readableOutput: item.rawOutputText ?? '暂无输出',
    rawResponse: item.responseProtocolText ?? '暂无原始报文',
    errorMessage: item.errorMessage ?? '-'
  }))
})

const modelRequestEmptyState = computed(() => modelPayloadSections.value.length === 0)

const modelRequestSummary = computed(() => {
  if (modelRequestEmptyState.value) {
    return '暂无报文'
  }
  return `${modelPayloadSections.value.length} 个模型请求记录`
})

const prettyText = (text: string) => text && text.trim() ? text : '-'

function statusClass(status?: string) {
  if (status === 'SUCCESS') return 'status-badge--green'
  if (status === 'FAILED') return 'status-badge--red'
  if (status === 'RUNNING') return 'status-badge--orange'
  return 'status-badge--blue'
}

function maskSensitive(value: unknown): unknown {
  if (Array.isArray(value)) {
    return value.map(item => maskSensitive(item))
  }
  if (value && typeof value === 'object') {
    const source = value as Record<string, unknown>
    const masked: Record<string, unknown> = {}
    for (const [key, nestedValue] of Object.entries(source)) {
      const normalized = key.toLowerCase()
      if (normalized === 'apikey' || normalized === 'authorization' || normalized === 'x-api-key' || normalized === 'api-key') {
        masked[key] = '****'
        continue
      }
      if (normalized === 'requestheaders' && typeof nestedValue === 'string') {
        masked[key] = maskHeaderJsonText(nestedValue)
        continue
      }
      masked[key] = maskSensitive(nestedValue)
    }
    return masked
  }
  return value
}

function maskHeaderJsonText(text: string): string {
  const trimmed = text.trim()
  if (!trimmed) {
    return text
  }
  try {
    const parsed = JSON.parse(trimmed) as Record<string, unknown>
    for (const key of Object.keys(parsed)) {
      const normalized = key.toLowerCase()
      if (normalized === 'authorization' || normalized === 'x-api-key' || normalized === 'api-key') {
        parsed[key] = '****'
      }
    }
    return JSON.stringify(parsed, null, 2)
  } catch {
    return text
  }
}
</script>

<template>
  <transition name="drawer-fade">
    <div v-if="open" class="drawer-overlay" @click.self="emit('close')">
      <aside class="drawer-panel">
        <div class="drawer-header">
          <div>
            <p class="eyebrow">Task Inspector</p>
            <h2>任务详情</h2>
          </div>
          <button class="compact" @click="emit('close')">关闭</button>
        </div>

        <div class="drawer-content">
          <section v-if="loading" class="drawer-section">
            <h3>加载中</h3>
            <p class="empty-state">正在拉取任务详情，请稍候...</p>
          </section>

          <section v-else-if="!task" class="drawer-section">
            <h3>空状态</h3>
            <p class="empty-state">暂无可展示的任务详情。</p>
          </section>

          <template v-else>
            <div class="tab-bar">
              <button class="tab-button" :class="{ active: activeTab === 'overview' }" @click="activeTab = 'overview'">概览</button>
              <button class="tab-button" :class="{ active: activeTab === 'output' }" @click="activeTab = 'output'">原始输出</button>
              <button class="tab-button" :class="{ active: activeTab === 'request' }" @click="activeTab = 'request'">请求参数</button>
              <button class="tab-button" :class="{ active: activeTab === 'model-request' }" @click="activeTab = 'model-request'">模型报文</button>
              <button class="tab-button" :class="{ active: activeTab === 'raw' }" @click="activeTab = 'raw'">原始 JSON</button>
            </div>

            <section v-if="activeTab === 'overview'" class="drawer-section">
              <div class="detail-grid">
                <div><span>任务ID</span><strong class="mono-cell">{{ task.taskId }}</strong></div>
                <div><span>任务类型</span><strong>{{ task.taskType }}</strong></div>
                <div><span>状态</span><strong><span class="status-badge" :class="statusClass(task.status)">{{ task.status }}</span></strong></div>
                <div><span>创建时间</span><strong class="mono-cell">{{ task.createdAt }}</strong></div>
                <div><span>开始时间</span><strong class="mono-cell">{{ task.startedAt ?? '-' }}</strong></div>
                <div><span>结束时间</span><strong class="mono-cell">{{ task.finishedAt ?? '-' }}</strong></div>
                <div><span>错误信息</span><strong>{{ task.errorMessage ?? '-' }}</strong></div>
              </div>
            </section>

            <section v-else-if="activeTab === 'output'" class="drawer-section">
              <h3>原始输出</h3>
              <pre class="code-block">{{ outputText }}</pre>
            </section>

            <section v-else-if="activeTab === 'request'" class="drawer-section">
              <h3>请求参数</h3>
              <pre class="code-block">{{ maskedRequestText }}</pre>
            </section>

            <section v-else-if="activeTab === 'model-request'" class="drawer-section">
              <div class="panel-header">
                <div>
                  <p class="eyebrow">Model Payload</p>
                  <h3>发送到模型 API 的请求 / 响应报文</h3>
                </div>
                <span class="status-badge status-badge--blue">{{ modelRequestSummary }}</span>
              </div>
              <p v-if="modelRequestEmptyState" class="empty-state">暂无报文</p>
              <div v-else class="model-payload-stack">
                <section v-for="section in modelPayloadSections" :key="section.title + section.endpointName" class="model-payload-panel">
                  <div class="panel-header">
                    <div>
                      <p class="eyebrow">{{ section.title }}</p>
                      <h3>{{ section.endpointName }}</h3>
                    </div>
                  </div>
                  <div class="detail-grid">
                    <div><span>请求 URL</span><strong class="mono-cell">{{ section.requestUrl }}</strong></div>
                    <div><span>错误信息</span><strong>{{ section.errorMessage }}</strong></div>
                  </div>
                  <div class="model-payload-grid">
                    <section class="model-payload-section">
                      <h4>请求头</h4>
                      <pre class="code-block">{{ prettyText(section.requestHeaders) }}</pre>
                    </section>
                    <section class="model-payload-section">
                      <h4>请求体</h4>
                      <pre class="code-block">{{ prettyText(section.requestBody) }}</pre>
                    </section>
                  </div>
                  <section class="model-payload-section model-payload-section--readable">
                    <h4>适合阅读的输出</h4>
                    <pre class="code-block">{{ prettyText(section.readableOutput) }}</pre>
                  </section>
                  <details class="model-payload-section model-payload-raw">
                    <summary>查看模型原始报文</summary>
                    <pre class="code-block">{{ prettyText(section.rawResponse) }}</pre>
                  </details>
                </section>
              </div>
            </section>

            <section v-else class="drawer-section">
              <h3>原始 JSON</h3>
              <pre class="code-block">{{ rawPayload }}</pre>
            </section>
          </template>
        </div>

        <div class="drawer-footer">
          <button class="compact" @click="emit('close')">关闭</button>
        </div>
      </aside>
    </div>
  </transition>
</template>

<style scoped>
.model-payload-panel {
  padding: var(--ui-space-base);
  border: 1px solid var(--ui-border);
  border-radius: var(--ui-radius-lg);
  background: var(--ui-color-surface-elevated);
}

.model-payload-section + .model-payload-section--readable,
.model-payload-grid + .model-payload-section,
.model-payload-grid + .model-payload-raw {
  margin-top: var(--ui-space-base);
}

.model-payload-raw {
  border: 1px solid var(--border);
  border-radius: var(--ui-radius-lg);
  padding: var(--ui-space-md);
  background: var(--ui-color-surface-soft);
}

.model-payload-raw summary {
  cursor: pointer;
  font-weight: 650;
  color: var(--text);
}

.model-payload-raw pre {
  margin-top: var(--ui-space-md);
}

@media (max-width: 1080px) {
  .model-payload-grid {
    grid-template-columns: 1fr;
  }
}
</style>
