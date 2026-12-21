<script setup lang="ts">
import {computed, ref} from 'vue'
import RequestPreviewEditor from './RequestPreviewEditor.vue'
import TestModelPool from './TestModelPool.vue'
import type {EndpointPreview, EndpointProtocol} from '../modules/compare/types'
import type {BenchmarkFormState} from '../types'

const props = defineProps<{
  modelValue: BenchmarkFormState
  loading: boolean
  previews: {
    endpointA: EndpointPreview | null
    endpointB: EndpointPreview | null
  }
  savedModels: import('../modules/compare/types').SavedCompareModelOption[]
  savedModelSelections: Record<string, string>
  savedModelMessages: Record<string, string>
}>()

const emit = defineEmits<{
  submit: []
  'add-model': []
  'remove-model': [string]
  'update:protocol': [string, EndpointProtocol]
  'update:auth-mode': [string, 'AUTHORIZATION' | 'X_API_KEY']
  'format-preview': [string, 'headers' | 'body']
  'validate-preview': [string, 'headers' | 'body']
  'reset-preview': [string]
  'clear-preview-message': []
  'apply:saved-model': [string, string]
}>()

const showAdvanced = ref(false)
const activeTab = ref<'basic' | 'preview'>('basic')
const validationMessage = ref('')

function hasAvailableApiKey(model: BenchmarkFormState['testModels'][number]) {
  return !!model.apiKey || !!(model.modelRegistryId && model.storedApiKeyConfigured)
}

const canSubmit = computed(() => {
  const selectedA = props.modelValue.testModels.find(model => model.id === props.modelValue.selection.endpointAId)
  const selectedB = props.modelValue.testModels.find(model => model.id === props.modelValue.selection.endpointBId)
  return props.modelValue.testModels.length >= 2
    && !!selectedA && !!selectedB
    && selectedA.id !== selectedB.id
    && selectedA.name && selectedA.baseUrl && hasAvailableApiKey(selectedA) && selectedA.model
    && selectedB.name && selectedB.baseUrl && hasAvailableApiKey(selectedB) && selectedB.model
    && props.modelValue.prompt && props.modelValue.maxTokens > 0 && props.modelValue.concurrency > 0
})

function submitWithValidation() {
  const selectedA = props.modelValue.testModels.find(model => model.id === props.modelValue.selection.endpointAId)
  const selectedB = props.modelValue.testModels.find(model => model.id === props.modelValue.selection.endpointBId)
  const missing: string[] = []
  if (props.modelValue.testModels.length < 2) {
    missing.push('至少配置两个测试模型')
  }
  if (!selectedA || !selectedB) {
    missing.push('请选择 A/B 对比模型')
  }
  if (selectedA && selectedB && selectedA.id === selectedB.id) {
    missing.push('A/B 不能为同一个模型')
  }

  if (selectedA) {
    if (!selectedA.name) missing.push('Endpoint A 显示名称')
    if (!selectedA.baseUrl) missing.push('Endpoint A Base URL')
    if (!hasAvailableApiKey(selectedA)) missing.push('Endpoint A API Key')
    if (!selectedA.model) missing.push('Endpoint A 模型标识')
  }

  if (selectedB) {
    if (!selectedB.name) missing.push('Endpoint B 显示名称')
    if (!selectedB.baseUrl) missing.push('Endpoint B Base URL')
    if (!hasAvailableApiKey(selectedB)) missing.push('Endpoint B API Key')
    if (!selectedB.model) missing.push('Endpoint B 模型标识')
  }

  if (!props.modelValue.prompt) {
    missing.push('测试提示词')
  }
  if (props.modelValue.maxTokens <= 0) {
    missing.push('最大输出 Token 数')
  }
  if (props.modelValue.concurrency <= 0) {
    missing.push('并发请求数')
  }

  if (missing.length > 0) {
    validationMessage.value = `请先完善：${missing.slice(0, 4).join('、')}${missing.length > 4 ? ' 等' : ''}`
    return
  }
  validationMessage.value = ''
  emit('submit')
}
</script>

<template>
  <form class="panel form-panel" @submit.prevent="submitWithValidation">
    <div class="panel-header">
      <div>
        <p class="eyebrow">Task Workbench</p>
        <h2>主动配置测试模型</h2>
      </div>
      <span class="status-badge" :class="canSubmit ? 'status-badge--green' : 'status-badge--orange'">
        {{ canSubmit ? 'Ready' : 'Draft' }}
      </span>
    </div>

    <div class="tab-bar">
      <button type="button" class="tab-button" :class="{ active: activeTab === 'basic' }" @click="activeTab = 'basic'">基础配置</button>
      <button type="button" class="tab-button" :class="{ active: activeTab === 'preview' }" @click="activeTab = 'preview'">请求预览</button>
    </div>

    <template v-if="activeTab === 'basic'">
      <TestModelPool
        :models="props.modelValue.testModels"
        :selection="props.modelValue.selection"
        :saved-models="props.savedModels"
        :saved-model-selections="props.savedModelSelections"
        :saved-model-messages="props.savedModelMessages"
        @add="emit('add-model')"
        @remove="emit('remove-model', $event)"
        @update:protocol="(id, protocol) => emit('update:protocol', id, protocol)"
        @update:auth-mode="(id, authMode) => emit('update:auth-mode', id, authMode)"
        @apply:saved-model="(targetModelId, savedModelId) => emit('apply:saved-model', targetModelId, savedModelId)"
      />

      <section class="form-section">
        <h3>公共 Benchmark 参数</h3>
        <div class="field-block field-block--full">
          <label class="field-label" for="benchmark-prompt">测试提示词</label>
          <p class="field-hint">输入要发送给两个模型的同一段 Prompt，用于公平比较响应表现。</p>
          <textarea id="benchmark-prompt" v-model="props.modelValue.prompt" rows="10" placeholder="例如：请用三段话总结量子计算的核心概念" />
        </div>
        <div class="metrics-grid form-grid">
          <div class="field-block">
            <label class="field-label" for="benchmark-max-tokens">最大输出 Token 数</label>
            <p class="field-hint">限制每次响应最多生成多少 Token。</p>
            <input id="benchmark-max-tokens" v-model.number="props.modelValue.maxTokens" type="number" min="1" placeholder="例如：256" />
          </div>
          <div class="field-block">
            <label class="field-label" for="benchmark-concurrency">并发请求数</label>
            <p class="field-hint">同一轮压测中，同时发起的请求数量。</p>
            <input id="benchmark-concurrency" v-model.number="props.modelValue.concurrency" type="number" min="1" placeholder="例如：5" />
          </div>
        </div>
      </section>

      <section class="form-section">
        <button type="button" class="link-button" @click="showAdvanced = !showAdvanced">
          {{ showAdvanced ? '收起高级参数' : '展开高级参数' }}
        </button>
        <div v-if="showAdvanced" class="metrics-grid advanced-grid form-grid">
          <div class="field-block">
            <label class="field-label" for="benchmark-connect-timeout">连接超时（秒）</label>
            <p class="field-hint">建立 TCP / TLS 连接允许等待的最长时间。</p>
            <input id="benchmark-connect-timeout" v-model.number="props.modelValue.connectTimeoutSeconds" type="number" min="1" placeholder="例如：30" />
          </div>
          <div class="field-block">
            <label class="field-label" for="benchmark-read-timeout">读取超时（秒）</label>
            <p class="field-hint">等待服务端持续返回数据的最长时间。</p>
            <input id="benchmark-read-timeout" v-model.number="props.modelValue.readTimeoutSeconds" type="number" min="1" placeholder="例如：120" />
          </div>
          <div class="field-block">
            <label class="field-label" for="benchmark-write-timeout">写入超时（秒）</label>
            <p class="field-hint">向服务端发送请求体时允许的最长时间。</p>
            <input id="benchmark-write-timeout" v-model.number="props.modelValue.writeTimeoutSeconds" type="number" min="1" placeholder="例如：30" />
          </div>
        </div>
      </section>
    </template>

    <template v-else>
      <RequestPreviewEditor
        v-if="props.modelValue.testModels.find(model => model.id === props.modelValue.selection.endpointAId) && props.previews.endpointA"
        :model="props.modelValue.testModels.find(model => model.id === props.modelValue.selection.endpointAId)!"
        :preview="props.previews.endpointA"
        @format="(id, section) => emit('format-preview', id, section)"
        @validate="(id, section) => emit('validate-preview', id, section)"
        @reset="emit('reset-preview', $event)"
        @clear-message="emit('clear-preview-message')"
      />
      <RequestPreviewEditor
        v-if="props.modelValue.testModels.find(model => model.id === props.modelValue.selection.endpointBId) && props.previews.endpointB"
        :model="props.modelValue.testModels.find(model => model.id === props.modelValue.selection.endpointBId)!"
        :preview="props.previews.endpointB"
        @format="(id, section) => emit('format-preview', id, section)"
        @validate="(id, section) => emit('validate-preview', id, section)"
        @reset="emit('reset-preview', $event)"
        @clear-message="emit('clear-preview-message')"
      />
    </template>

    <div class="submit-row">
      <button type="submit" class="primary-action full-width" :disabled="loading">
        {{ loading ? '任务执行中...' : '开始测试' }}
      </button>
      <p v-if="validationMessage" class="submit-hint">{{ validationMessage }}</p>
      <p v-else-if="!canSubmit" class="submit-hint">请填写必填项后再开始测试</p>
    </div>
  </form>
</template>

<style scoped>
.submit-row {
  margin-top: var(--ui-space-base);
  display: flex;
  align-items: center;
  gap: var(--ui-space-md);
  flex-wrap: wrap;
}

.submit-row .full-width {
  margin-top: 0;
  flex: 0 0 auto;
}

.submit-hint {
  margin: 0;
  color: var(--ui-color-danger);
  font-size: 12px;
}
</style>
