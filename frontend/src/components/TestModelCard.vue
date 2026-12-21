<script setup lang="ts">
import type {AuthMode, EndpointProtocol, SavedCompareModelOption, TestModel} from '../modules/compare/types'

defineProps<{
  model: TestModel
  index: number
  savedModels: SavedCompareModelOption[]
  selectedSavedModelId?: string
  savedModelMessage?: string
}>()

const emit = defineEmits<{
  remove: [string]
  'update:protocol': [string, EndpointProtocol]
  'update:auth-mode': [string, AuthMode]
  'apply:saved-model': [string, string]
}>()
</script>

<template>
  <section class="endpoint-card">
    <div class="model-card__header">
      <div>
        <p class="eyebrow">Endpoint {{ index + 1 }}</p>
        <h3>{{ model.name || model.model || `测试模型 ${index + 1}` }}</h3>
      </div>
      <div class="topbar__actions">
        <span class="status-badge status-badge--purple">{{ model.protocol }}</span>
        <button type="button" class="compact danger-button" @click="emit('remove', model.id)">删除</button>
      </div>
    </div>
    <div class="field-block field-block--full">
      <label class="field-label">从模型管理导入</label>
      <select :value="selectedSavedModelId ?? ''" @change="emit('apply:saved-model', model.id, ($event.target as HTMLSelectElement).value)">
        <option value="">手动配置</option>
        <option v-for="item in savedModels" :key="item.modelId" :value="item.modelId">
          {{ item.name }}（{{ item.model }}）{{ item.apiKeyConfigured ? '' : ' · 需补充Key' }}
        </option>
      </select>
      <p v-if="savedModelMessage" class="field-hint">{{ savedModelMessage }}</p>
    </div>
    <div class="field-block field-block--full">
      <label class="field-label">显示名称</label>
      <input v-model="model.name" placeholder="如：Origin / Relay / OpenAI" />
    </div>
    <div class="field-block field-block--full">
      <label class="field-label">协议类型</label>
      <select :value="model.protocol" @change="emit('update:protocol', model.id, ($event.target as HTMLSelectElement).value as EndpointProtocol)">
        <option value="ANTHROPIC_MESSAGES">Anthropic</option>
        <option value="OPENAI_CHAT_COMPLETIONS">OpenAI Chat</option>
        <option value="OPENAI_RESPONSES">OpenAI Responses</option>
      </select>
    </div>
    <div class="field-block field-block--full">
      <label class="field-label">认证方式</label>
      <select :value="model.authMode" @change="emit('update:auth-mode', model.id, ($event.target as HTMLSelectElement).value as AuthMode)">
        <option value="AUTHORIZATION">Authorization (Bearer)</option>
        <option value="X_API_KEY">x-api-key</option>
      </select>
    </div>
    <div class="field-block field-block--full">
      <label class="field-label">Base URL</label>
      <input v-model="model.baseUrl" placeholder="例如：https://api.example.com" />
    </div>
    <div class="field-block field-block--full">
      <label class="field-label">API Key</label>
      <input
        v-model="model.apiKey"
        :placeholder="model.modelRegistryId && model.storedApiKeyConfigured ? '已绑定模型管理密钥；如需覆盖，可在此输入新的 API Key' : '输入访问模型所需的密钥'"
      />
      <p v-if="model.modelRegistryId && model.storedApiKeyConfigured && !model.apiKey" class="field-hint">当前将使用模型管理中已保存的密钥，页面不会展示明文。</p>
    </div>
    <div class="field-block field-block--full">
      <label class="field-label">模型标识</label>
      <input v-model="model.model" placeholder="例如：claude-3-5-sonnet / gpt-4o-mini" />
    </div>
  </section>
</template>
