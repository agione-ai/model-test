<script setup lang="ts">
import {computed, reactive, watch} from 'vue'
import {defaultCompletionLatency, defaultFirstTokenLatency, defaultModelFor, defaultOutputTokens, defaultStreamPacing, protocolPath, samplePathFor} from '../defaults'
import type {AccessKeyMode, DistributionBucket, ModelMockerItem, ModelMockerUpsertRequest, MockerProtocol, StreamPacingMode} from '../types'
import DistributionEditor from './DistributionEditor.vue'

const props = defineProps<{
  open: boolean
  mocker?: ModelMockerItem | null
}>()

const emit = defineEmits<{
  close: []
  save: [ModelMockerUpsertRequest, string | undefined]
}>()

const form = reactive({
  code: '',
  name: '',
  protocol: 'OPENAI_CHAT_COMPLETIONS' as MockerProtocol,
  model: '',
  accessKeyMode: 'ANY' as AccessKeyMode,
  accessKeysText: '',
  firstTokenLatency: defaultFirstTokenLatency(),
  completionLatency: defaultCompletionLatency(),
  outputTokens: defaultOutputTokens(),
  streamPacingMode: defaultStreamPacing().streamPacingMode as StreamPacingMode,
  minChunkIntervalMs: defaultStreamPacing().minChunkIntervalMs,
  maxChunkIntervalMs: defaultStreamPacing().maxChunkIntervalMs,
  samplePath: samplePathFor('OPENAI_CHAT_COMPLETIONS'),
  enabled: true
})

const editing = computed(() => !!props.mocker)
const previewPath = computed(() => `/mocker/${form.code || '0001'}${protocolPath(form.protocol)}`)

watch(() => props.mocker, mocker => {
  form.code = mocker?.code ?? ''
  form.name = mocker?.name ?? ''
  form.protocol = mocker?.protocol ?? 'OPENAI_CHAT_COMPLETIONS'
  form.model = mocker?.model ?? defaultModelFor(form.protocol)
  form.accessKeyMode = mocker?.accessKeyMode ?? 'ANY'
  form.accessKeysText = ''
  form.firstTokenLatency = cloneBuckets(mocker?.firstTokenLatency ?? defaultFirstTokenLatency())
  form.completionLatency = cloneBuckets(mocker?.completionLatency ?? defaultCompletionLatency())
  form.outputTokens = cloneBuckets(mocker?.outputTokens ?? defaultOutputTokens())
  form.streamPacingMode = mocker?.streamPacingMode ?? defaultStreamPacing().streamPacingMode
  form.minChunkIntervalMs = mocker?.minChunkIntervalMs ?? defaultStreamPacing().minChunkIntervalMs
  form.maxChunkIntervalMs = mocker?.maxChunkIntervalMs ?? defaultStreamPacing().maxChunkIntervalMs
  form.samplePath = mocker?.samplePath ?? samplePathFor(form.protocol)
  form.enabled = mocker?.enabled ?? true
}, { immediate: true })

watch(() => form.protocol, protocol => {
  if (!editing.value) {
    form.samplePath = samplePathFor(protocol)
    form.model = defaultModelFor(protocol)
  }
})

function cloneBuckets(buckets: DistributionBucket[]) {
  return buckets.map(bucket => ({ ...bucket }))
}

function parseAccessKeys() {
  return form.accessKeysText.split(/\r?\n|,/)
    .map(value => value.trim())
    .filter(Boolean)
}

function save() {
  emit('save', {
    code: form.code,
    name: form.name,
    protocol: form.protocol,
    model: form.model,
    accessKeyMode: form.accessKeyMode,
    accessKeys: parseAccessKeys(),
    firstTokenLatency: cloneBuckets(form.firstTokenLatency),
    completionLatency: cloneBuckets(form.completionLatency),
    outputTokens: cloneBuckets(form.outputTokens),
    streamPacingMode: form.streamPacingMode,
    minChunkIntervalMs: form.minChunkIntervalMs,
    maxChunkIntervalMs: form.maxChunkIntervalMs,
    samplePath: form.samplePath,
    enabled: form.enabled
  }, props.mocker?.code)
}
</script>

<template>
  <transition name="drawer-fade">
    <div v-if="open" class="drawer-overlay" @click.self="emit('close')">
      <aside class="drawer-panel mocker-drawer">
        <div class="drawer-header">
          <div>
            <p class="eyebrow">Model Mocker</p>
            <h2>{{ editing ? '编辑模拟器' : '新增模拟器' }}</h2>
          </div>
          <button class="compact" @click="emit('close')">关闭</button>
        </div>

        <div class="drawer-content">
          <section class="form-section">
            <div class="form-section__header">
              <p class="eyebrow">Mock Endpoint</p>
              <h3>基础信息</h3>
            </div>
            <div class="form-grid mocker-form-grid">
              <div class="field-block"><label>编号</label><input v-model="form.code" :disabled="editing" placeholder="留空自动生成，如 0004" /></div>
              <div class="field-block"><label>名称</label><input v-model="form.name" /></div>
              <div class="field-block">
                <label>协议</label>
                <select v-model="form.protocol">
                  <option value="OPENAI_CHAT_COMPLETIONS">OPENAI_CHAT_COMPLETIONS</option>
                  <option value="OPENAI_RESPONSES">OPENAI_RESPONSES</option>
                  <option value="ANTHROPIC_MESSAGES">ANTHROPIC_MESSAGES</option>
                  <option value="VOLC_IMAGE_GENERATIONS">VOLC_IMAGE_GENERATIONS</option>
                  <option value="ALI_IMAGE_GENERATIONS">ALI_IMAGE_GENERATIONS</option>
                  <option value="VOLC_VIDEO_TASKS">VOLC_VIDEO_TASKS</option>
                  <option value="ALI_VIDEO_TASKS">ALI_VIDEO_TASKS</option>
                  <option value="MINIMAX_SPEECH_T2A">MINIMAX_SPEECH_T2A</option>
                </select>
              </div>
              <div class="field-block"><label>Model</label><input v-model="form.model" /></div>
              <div class="field-block"><label>样本文件</label><input v-model="form.samplePath" /></div>
              <div class="field-block"><label>请求入口</label><input :value="previewPath" disabled /></div>
              <label class="check-card"><input v-model="form.enabled" type="checkbox" /> 启用模拟器</label>
            </div>
          </section>

          <section class="form-section">
            <div class="form-section__header">
              <p class="eyebrow">Access Control</p>
              <h3>AccessKey 校验</h3>
            </div>
            <div class="form-grid mocker-form-grid">
              <div class="field-block">
                <label>AccessKey 模式</label>
                <select v-model="form.accessKeyMode">
                  <option value="ANY">不校验，任意 key</option>
                  <option value="SINGLE">校验单个 key</option>
                  <option value="MULTIPLE">校验多个 key</option>
                </select>
              </div>
              <div class="field-block">
                <label>AccessKeys</label>
                <textarea v-model="form.accessKeysText" rows="3" :placeholder="editing ? '留空则保持已保存密钥；多个 key 用换行或逗号分隔' : '多个 key 用换行或逗号分隔'" />
                <p v-if="editing && mocker?.accessKeyMasked.length" class="field-hint">当前已保存: {{ mocker.accessKeyMasked.join(', ') }}</p>
              </div>
            </div>
          </section>

          <section class="form-section">
            <div class="form-section__header">
              <p class="eyebrow">Streaming Pace</p>
              <h3>流式节奏</h3>
            </div>
            <div class="form-grid mocker-form-grid">
              <div class="field-block">
                <label>流式节奏</label>
                <select v-model="form.streamPacingMode">
                  <option value="TOKEN_RATE">按 token 速率模拟</option>
                  <option value="EVEN_DURATION">按总耗时均摊</option>
                  <option value="FIXED_CHUNKS">固定分片数（零延迟多帧基准）</option>
                </select>
              </div>
              <div class="field-block">
                <label>Chunk 间隔范围（ms）</label>
                <div class="mocker-inline-inputs">
                  <input v-model.number="form.minChunkIntervalMs" type="number" min="0" />
                  <input v-model.number="form.maxChunkIntervalMs" type="number" min="0" />
                </div>
              </div>
            </div>
          </section>

          <section class="form-section">
            <div class="form-section__header">
              <p class="eyebrow">Distributions</p>
              <h3>返回分布</h3>
            </div>
            <DistributionEditor title="首 token 返回分布" unit="ms" :buckets="form.firstTokenLatency" @update:buckets="form.firstTokenLatency = $event" />
            <DistributionEditor title="请求结束时间分布" unit="ms" :buckets="form.completionLatency" @update:buckets="form.completionLatency = $event" />
            <DistributionEditor title="输出 token 数分布" unit="tokens" :buckets="form.outputTokens" @update:buckets="form.outputTokens = $event" />
          </section>
        </div>

        <div class="drawer-footer">
          <button class="compact" @click="emit('close')">取消</button>
          <button class="primary-action" @click="save">保存</button>
        </div>
      </aside>
    </div>
  </transition>
</template>
