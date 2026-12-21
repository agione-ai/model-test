<script setup lang="ts">
import {protocolPath} from '../defaults'
import type {ModelMockerItem} from '../types'

defineProps<{
  items: ModelMockerItem[]
}>()

const emit = defineEmits<{
  edit: [ModelMockerItem]
  remove: [string]
}>()

function protocolLabel(protocol: string) {
  if (protocol === 'OPENAI_CHAT_COMPLETIONS') return 'OpenAI Chat'
  if (protocol === 'OPENAI_RESPONSES') return 'OpenAI Responses'
  if (protocol === 'ANTHROPIC_MESSAGES') return 'Anthropic'
  if (protocol === 'VOLC_IMAGE_GENERATIONS') return 'Volc Image'
  if (protocol === 'ALI_IMAGE_GENERATIONS') return 'Ali Image'
  if (protocol === 'VOLC_VIDEO_TASKS') return 'Volc Video'
  if (protocol === 'ALI_VIDEO_TASKS') return 'Ali Video'
  if (protocol === 'MINIMAX_SPEECH_T2A') return 'MiniMax Speech'
  return protocol
}
</script>

<template>
  <section class="panel">
    <div class="panel-header">
      <div>
        <p class="eyebrow">Mockers</p>
        <h2>模拟器列表</h2>
      </div>
      <span class="status-badge status-badge--blue">{{ items.length }} Mockers</span>
    </div>
    <table>
      <thead>
        <tr>
          <th>编号</th>
          <th>名称</th>
          <th>协议</th>
          <th>Model</th>
          <th>AccessKey</th>
          <th>流式节奏</th>
          <th>入口</th>
          <th>启用</th>
          <th>操作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="item in items" :key="item.code">
          <td class="mono-cell">{{ item.code }}</td>
          <td><strong>{{ item.name }}</strong></td>
          <td><span class="status-badge status-badge--purple">{{ protocolLabel(item.protocol) }}</span></td>
          <td class="mono-cell">{{ item.model }}</td>
          <td class="mono-cell">{{ item.accessKeyMode === 'ANY' ? '任意' : item.accessKeyMasked.join(', ') }}</td>
          <td><span class="status-badge status-badge--orange">{{ `${item.streamPacingMode} ${item.minChunkIntervalMs}-${item.maxChunkIntervalMs}ms` }}</span></td>
          <td class="mono-cell">{{ `${item.requestBasePath}${protocolPath(item.protocol)}` }}</td>
          <td>
            <span class="status-badge" :class="item.enabled ? 'status-badge--green' : 'status-badge--muted'">
              {{ item.enabled ? 'Enabled' : 'Disabled' }}
            </span>
          </td>
          <td class="actions-cell">
            <button class="text-action" @click="emit('edit', item)">编辑</button>
            <button class="text-action" @click="emit('remove', item.code)">删除</button>
          </td>
        </tr>
      </tbody>
    </table>
    <p v-if="items.length === 0" class="empty-state">暂无模拟器配置。</p>
  </section>
</template>
