<script setup lang="ts">
import {computed} from 'vue'
import type {EndpointPreview, TestModel} from '../types'

const props = defineProps<{
  model: TestModel
  preview: EndpointPreview
}>()

const emit = defineEmits<{
  format: [string, 'headers' | 'body']
  validate: [string, 'headers' | 'body']
  reset: [string]
  'clear-message': []
}>()

const requestUrl = computed({
  get: () => props.model.requestPath.trim() || props.preview.url,
  set: value => {
    props.model.requestPath = value
  }
})

const requestHeaders = computed({
  get: () => props.model.requestHeaders.trim() || props.preview.defaultHeadersText,
  set: value => {
    props.model.requestHeaders = value
  }
})

const requestBody = computed({
  get: () => props.model.requestBody.trim() || props.preview.defaultBodyText,
  set: value => {
    props.model.requestBody = value
  }
})

function resetPreview() {
  emit('reset', props.model.id)
}
</script>

<template>
  <section class="form-section">
    <div class="panel-header">
      <div>
        <p class="eyebrow">Request Preview</p>
        <h3>{{ model.name || model.model || '未命名模型' }}</h3>
      </div>
      <button type="button" class="link-button compact" @click="resetPreview">恢复默认生成值</button>
    </div>

    <div class="field-block field-block--full">
      <label class="field-label">最终 URL</label>
      <p class="field-hint">可输入完整 URL 或相对路径（如 /v1/messages、/v1/chat/completions）。</p>
      <input v-model="requestUrl" :placeholder="preview.url" @input="emit('clear-message')" />
    </div>

    <div class="field-block field-block--full">
      <div class="panel-header">
        <label class="field-label">真实请求 Headers</label>
        <div class="inline-actions">
          <button type="button" class="tab-button compact" @click="emit('format', model.id, 'headers')">格式化 JSON</button>
          <button type="button" class="tab-button compact" @click="emit('validate', model.id, 'headers')">校验 JSON</button>
        </div>
      </div>
      <p class="field-hint">默认值已展开，可直接修改并提交。</p>
      <textarea v-model="requestHeaders" rows="8" :placeholder="preview.defaultHeadersText" @input="emit('clear-message')" />
    </div>

    <div class="field-block field-block--full">
      <div class="panel-header">
        <label class="field-label">真实请求 Body</label>
        <div class="inline-actions">
          <button type="button" class="tab-button compact" @click="emit('format', model.id, 'body')">格式化 JSON</button>
          <button type="button" class="tab-button compact" @click="emit('validate', model.id, 'body')">校验 JSON</button>
        </div>
      </div>
      <p class="field-hint">默认值已展开，可直接修改并提交。</p>
      <textarea v-model="requestBody" rows="14" :placeholder="preview.defaultBodyText" @input="emit('clear-message')" />
    </div>
  </section>
</template>

<style scoped>
.inline-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}
</style>
