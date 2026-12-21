<script setup lang="ts">
import type {InspectionLiveItem} from '../../modules/inspection/types'

defineProps<{
  items: InspectionLiveItem[]
}>()

function statusClass(status: string) {
  if (status === 'SUCCESS') return 'status-badge--green'
  if (status === 'FAILED') return 'status-badge--red'
  return 'status-badge--orange'
}
</script>

<template>
  <section class="panel" v-if="items.length > 0">
    <div class="panel-header">
      <div>
        <p class="eyebrow">Inspection Live</p>
        <h2>巡检实时进度</h2>
      </div>
    </div>
    <table>
      <thead>
        <tr>
          <th>模型</th>
          <th>状态</th>
          <th>开始</th>
          <th>首Token</th>
          <th>耗时</th>
          <th>输出Tokens</th>
          <th>错误</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="item in items" :key="item.endpointName">
          <td>{{ item.endpointName }}</td>
          <td><span class="status-badge" :class="statusClass(item.status)">{{ item.status }}</span></td>
          <td>{{ item.metrics?.requestStartedAt ?? '-' }}</td>
          <td>{{ item.metrics?.firstTokenAt ?? '-' }}</td>
          <td>{{ item.metrics?.totalTimeMs ?? '-' }}</td>
          <td>{{ item.metrics?.outputTokens ?? '-' }}</td>
          <td>{{ item.metrics?.errorMessage ?? item.message ?? '-' }}</td>
        </tr>
      </tbody>
    </table>
  </section>
</template>
