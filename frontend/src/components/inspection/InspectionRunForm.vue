<script setup lang="ts">
import {computed, reactive} from 'vue'
import type {ModelRegistryItem} from '../../modules/models/types'

const props = defineProps<{
  models: ModelRegistryItem[]
  loading: boolean
}>()

const emit = defineEmits<{
  submit: [{
    modelIds: string[]
    prompt: string
    maxTokens: number
    maxParallelism: number
    connectTimeoutSeconds: number
    readTimeoutSeconds: number
    writeTimeoutSeconds: number
  }]
}>()

const form = reactive({
  modelIds: [] as string[],
  prompt: '',
  maxTokens: 256,
  maxParallelism: 3,
  connectTimeoutSeconds: 30,
  readTimeoutSeconds: 120,
  writeTimeoutSeconds: 30
})

const enabledModels = computed(() => props.models.filter(item => item.enabled))
</script>

<template>
  <form class="panel" @submit.prevent="emit('submit', { ...form })">
    <div class="panel-header">
      <div>
        <p class="eyebrow">Run Configuration</p>
        <h2>巡检参数</h2>
      </div>
      <span class="status-badge" :class="form.modelIds.length > 0 ? 'status-badge--green' : 'status-badge--orange'">
        {{ form.modelIds.length }} Selected
      </span>
    </div>
    <section class="form-section">
      <div class="form-section__header">
        <p class="eyebrow">Targets</p>
        <h3>选择模型</h3>
      </div>
      <div class="check-grid">
        <label v-for="item in enabledModels" :key="item.modelId" class="check-card">
          <input v-model="form.modelIds" type="checkbox" :value="item.modelId" /> {{ item.name }}
        </label>
      </div>
      <p v-if="enabledModels.length === 0" class="empty-state">暂无已启用模型。</p>
    </section>

    <section class="form-section">
      <div class="form-section__header">
        <p class="eyebrow">Prompt</p>
        <h3>巡检输入</h3>
      </div>
      <div class="field-block">
        <label>Prompt</label>
        <textarea v-model="form.prompt" rows="8" />
      </div>
      <div class="metrics-grid form-grid">
        <div class="field-block"><label>Max Tokens</label><input v-model.number="form.maxTokens" type="number" min="1" /></div>
        <div class="field-block"><label>最大并发</label><input v-model.number="form.maxParallelism" type="number" min="1" /></div>
        <div class="field-block"><label>连接超时</label><input v-model.number="form.connectTimeoutSeconds" type="number" min="1" /></div>
        <div class="field-block"><label>读取超时</label><input v-model.number="form.readTimeoutSeconds" type="number" min="1" /></div>
        <div class="field-block"><label>写入超时</label><input v-model.number="form.writeTimeoutSeconds" type="number" min="1" /></div>
      </div>
    </section>

    <button class="primary-action full-width" :disabled="loading || form.modelIds.length === 0">{{ loading ? '巡检执行中...' : '一键巡检' }}</button>
  </form>
</template>
