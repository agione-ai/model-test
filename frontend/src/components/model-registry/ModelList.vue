<script setup lang="ts">
import type {ModelRegistryItem} from '../../modules/models/types'

defineProps<{
  items: ModelRegistryItem[]
}>()

const emit = defineEmits<{
  edit: [ModelRegistryItem]
  remove: [string]
}>()

function protocolLabel(protocol: string) {
  if (protocol === 'ANTHROPIC_MESSAGES') return 'Anthropic'
  if (protocol === 'OPENAI_CHAT_COMPLETIONS') return 'OpenAI Chat'
  if (protocol === 'OPENAI_RESPONSES') return 'OpenAI Responses'
  return protocol
}
</script>

<template>
  <section class="panel">
    <div class="panel-header">
      <div>
        <p class="eyebrow">Registry</p>
        <h2>模型注册表</h2>
      </div>
      <span class="status-badge status-badge--blue">{{ items.length }} Models</span>
    </div>
    <table>
      <thead>
        <tr>
          <th>名称</th>
          <th>Base URL</th>
          <th>Model</th>
          <th>协议</th>
          <th>密钥</th>
          <th>启用</th>
          <th>操作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="item in items" :key="item.modelId">
          <td><strong>{{ item.name }}</strong></td>
          <td class="mono-cell">{{ item.baseUrl }}</td>
          <td class="mono-cell">{{ item.model }}</td>
          <td><span class="status-badge status-badge--purple">{{ protocolLabel(item.protocol) }}</span></td>
          <td class="mono-cell">{{ item.apiKeyConfigured ? item.apiKeyMasked : '未配置' }}</td>
          <td>
            <span class="status-badge" :class="item.enabled ? 'status-badge--green' : 'status-badge--muted'">
              {{ item.enabled ? 'Enabled' : 'Disabled' }}
            </span>
          </td>
          <td class="actions-cell">
            <button class="text-action" @click="emit('edit', item)">编辑</button>
            <button class="text-action" @click="emit('remove', item.modelId)">删除</button>
          </td>
        </tr>
      </tbody>
    </table>
    <p v-if="items.length === 0" class="empty-state">暂无模型配置。</p>
  </section>
</template>
