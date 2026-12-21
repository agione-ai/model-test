<script setup lang="ts">
import {computed} from 'vue'
import type {RequestMetrics} from '../../shared/types/task'

const props = defineProps<{
  item: RequestMetrics | null
  open: boolean
}>()

const emit = defineEmits<{
  close: []
}>()

const formattedOutput = computed(() => {
  const text = props.item?.rawOutputText ?? ''
  if (!text) return '暂无输出'
  if (props.item?.outputFormatHint === 'json') {
    try {
      return JSON.stringify(JSON.parse(text), null, 2)
    } catch {
      return text
    }
  }
  return text
})

function statusClass(success?: boolean) {
  return success ? 'status-badge--green' : 'status-badge--red'
}
</script>

<template>
  <transition name="drawer-fade">
    <div v-if="open" class="drawer-overlay" @click.self="emit('close')">
      <aside class="drawer-panel">
        <div class="drawer-header">
          <div>
            <p class="eyebrow">Inspection Detail</p>
            <h2>{{ item?.endpointName ?? '-' }}</h2>
          </div>
          <button class="compact" @click="emit('close')">关闭</button>
        </div>
        <div class="drawer-content">
          <div v-if="item" class="detail-grid drawer-section">
            <div><span>状态</span><strong><span class="status-badge" :class="statusClass(item.success)">{{ item.success ? 'SUCCESS' : 'FAILED' }}</span></strong></div>
            <div><span>开始</span><strong class="mono-cell">{{ item.requestStartedAt ?? '-' }}</strong></div>
            <div><span>首Token</span><strong class="mono-cell">{{ item.firstTokenAt ?? '-' }}</strong></div>
            <div><span>结束</span><strong class="mono-cell">{{ item.finishedAt ?? '-' }}</strong></div>
            <div><span>总耗时</span><strong class="mono-cell">{{ item.totalTimeMs }}</strong></div>
            <div><span>输入Tokens</span><strong class="mono-cell">{{ item.inputTokens }}</strong></div>
            <div><span>输出Tokens</span><strong class="mono-cell">{{ item.outputTokens }}</strong></div>
            <div><span>HTTP状态</span><strong class="mono-cell">{{ item.httpStatusCode ?? '-' }}</strong></div>
            <div><span>错误码</span><strong>{{ item.errorCode ?? '-' }}</strong></div>
            <div><span>错误信息</span><strong>{{ item.errorMessage ?? '-' }}</strong></div>
          </div>
          <section class="drawer-section">
            <h3>错误体预览</h3>
            <pre class="code-block">{{ item?.errorBodyPreview ?? '暂无错误体' }}</pre>
          </section>
          <section class="drawer-section">
            <h3>完整输出</h3>
            <pre class="code-block">{{ formattedOutput }}</pre>
          </section>
        </div>
        <div class="drawer-footer">
          <button class="compact" @click="emit('close')">关闭</button>
        </div>
      </aside>
    </div>
  </transition>
</template>
