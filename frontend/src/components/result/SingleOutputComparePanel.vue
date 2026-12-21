<script setup lang="ts">
import {ref} from 'vue'
import OutputDiffPanel from './OutputDiffPanel.vue'
import SingleOutputPane from './SingleOutputPane.vue'
import type {RequestMetrics} from '../../shared/types/task'

const outputMode = ref<'visual' | 'plain'>('visual')

defineProps<{
  endpointA: RequestMetrics | null
  endpointB: RequestMetrics | null
}>()
</script>

<template>
  <section class="output-compare-stack">
    <div class="tab-bar">
      <button type="button" class="tab-button" :class="{ active: outputMode === 'visual' }" @click="outputMode = 'visual'">可视输出</button>
      <button type="button" class="tab-button" :class="{ active: outputMode === 'plain' }" @click="outputMode = 'plain'">明文输出</button>
    </div>
    <div class="output-compare-grid">
      <SingleOutputPane :title="outputMode === 'visual' ? '模型 A 可视输出' : '模型 A 原始响应'" :metrics="endpointA" :mode="outputMode" />
      <SingleOutputPane :title="outputMode === 'visual' ? '模型 B 可视输出' : '模型 B 原始响应'" :metrics="endpointB" :mode="outputMode" />
    </div>
    <OutputDiffPanel :endpoint-a="endpointA" :endpoint-b="endpointB" />
  </section>
</template>

<style scoped>
.output-compare-stack {
  display: grid;
  gap: 16px;
}

.output-compare-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

@media (max-width: 1080px) {
  .output-compare-grid {
    grid-template-columns: 1fr;
  }
}
</style>
