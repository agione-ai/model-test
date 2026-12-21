<script setup lang="ts">
import {computed, reactive, watch} from 'vue'
import type {ModelRegistryItem, ModelRegistryUpsertRequest} from '../../modules/models/types'

const props = defineProps<{
  open: boolean
  model?: ModelRegistryItem | null
}>()

const emit = defineEmits<{
  close: []
  save: [ModelRegistryUpsertRequest, string | undefined]
}>()

const form = reactive<ModelRegistryUpsertRequest>({
  name: '',
  baseUrl: '',
  apiKey: '',
  model: '',
  protocol: 'ANTHROPIC_MESSAGES',
  authMode: 'AUTHORIZATION',
  requestPath: '',
  requestHeaders: '',
  requestBody: '',
  enabled: true
})

const editing = computed(() => !!props.model)

watch(() => props.model, model => {
  form.name = model?.name ?? ''
  form.baseUrl = model?.baseUrl ?? ''
  form.apiKey = ''
  form.model = model?.model ?? ''
  form.protocol = model?.protocol ?? 'ANTHROPIC_MESSAGES'
  form.authMode = model?.authMode ?? 'AUTHORIZATION'
  form.requestPath = model?.requestPath ?? ''
  form.requestHeaders = model?.requestHeaders ?? ''
  form.requestBody = model?.requestBody ?? ''
  form.enabled = model?.enabled ?? true
}, { immediate: true })
</script>

<template>
  <transition name="drawer-fade">
    <div v-if="open" class="drawer-overlay" @click.self="emit('close')">
      <aside class="drawer-panel">
        <div class="drawer-header">
          <div>
            <p class="eyebrow">Model Registry</p>
            <h2>{{ editing ? '编辑模型' : '新增模型' }}</h2>
          </div>
          <button class="compact" @click="emit('close')">关闭</button>
        </div>

        <div class="drawer-content">
          <section class="form-section">
            <div class="form-section__header">
              <p class="eyebrow">Connection</p>
              <h3>连接信息</h3>
            </div>
            <div class="form-grid metrics-grid">
              <div class="field-block"><label>名称</label><input v-model="form.name" /></div>
              <div class="field-block"><label>Model</label><input v-model="form.model" /></div>
              <div class="field-block field-block--full"><label>Base URL</label><input v-model="form.baseUrl" /></div>
              <div class="field-block">
                <label>API Key</label>
                <input v-model="form.apiKey" type="password" :placeholder="editing ? '留空则保持现有密钥不变' : '请输入 API Key'" />
                <p v-if="editing && model?.apiKeyConfigured" class="field-hint">当前已保存: {{ model?.apiKeyMasked || '已配置密钥' }}</p>
              </div>
              <label class="check-card"><input v-model="form.enabled" type="checkbox" /> 启用模型</label>
            </div>
          </section>

          <section class="form-section">
            <div class="form-section__header">
              <p class="eyebrow">Protocol</p>
              <h3>协议与认证</h3>
            </div>
            <div class="form-grid metrics-grid">
              <div class="field-block">
                <label>协议</label>
                <select v-model="form.protocol">
                  <option value="ANTHROPIC_MESSAGES">ANTHROPIC_MESSAGES</option>
                  <option value="OPENAI_CHAT_COMPLETIONS">OPENAI_CHAT_COMPLETIONS</option>
                  <option value="OPENAI_RESPONSES">OPENAI_RESPONSES</option>
                </select>
              </div>
              <div class="field-block">
                <label>认证</label>
                <select v-model="form.authMode">
                  <option value="AUTHORIZATION">AUTHORIZATION</option>
                  <option value="X_API_KEY">X_API_KEY</option>
                </select>
              </div>
              <div class="field-block field-block--full"><label>Request Path</label><input v-model="form.requestPath" /></div>
            </div>
          </section>

          <section class="form-section">
            <div class="form-section__header">
              <p class="eyebrow">Request Template</p>
              <h3>请求模板</h3>
            </div>
            <div class="field-block"><label>Request Headers(JSON)</label><textarea v-model="form.requestHeaders" rows="5" /></div>
            <div class="field-block"><label>Request Body(JSON)</label><textarea v-model="form.requestBody" rows="8" /></div>
          </section>
        </div>

        <div class="drawer-footer">
          <button class="compact" @click="emit('close')">取消</button>
          <button class="primary-action" @click="emit('save', { ...form }, model?.modelId)">保存</button>
        </div>
      </aside>
    </div>
  </transition>
</template>
