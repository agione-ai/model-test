<script setup lang="ts">
import {computed, onBeforeUnmount, onMounted, reactive} from 'vue'
import BenchmarkForm from '../../../components/BenchmarkForm.vue'
import BenchmarkResultView from '../../../components/result/BenchmarkResultView.vue'
import TopCommandBar from '../../../components/TopCommandBar.vue'
import {type ThemeMode, useTheme} from '../../../composables/useTheme'
import type {EndpointProtocol} from '../types'
import {useCompareTask} from '../composables/useCompareTask'
import {useCompareStream} from '../composables/useCompareStream'
import {useModelRegistry} from '../../models/composables/useModelRegistry'
import {
  addCompareModel,
  applySavedModelToCompareTarget,
  buildBenchmarkRequest,
  formatPreviewSection,
  removeCompareModel,
  resetRequestPreview,
  selectedEndpointPreviews,
  updateCompareModelAuthMode,
  updateCompareModelProtocol,
  validatePreviewSection
} from '../composables/useCompareForm'

const compareStore = useCompareTask()
const streamStore = useCompareStream()
const modelStore = useModelRegistry()
const { theme, applyTheme } = useTheme()
const savedModelState = reactive<Record<string, string>>({})
const savedModelMessages = reactive<Record<string, string>>({})

const errorMessage = computed(() => compareStore.errorMessage.value || streamStore.streamError.value)
const status = computed(() => {
  if (compareStore.loading.value) return 'RUNNING'
  if (compareStore.currentTask.value) return compareStore.currentTask.value.status
  return 'IDLE'
})
const previews = computed(() => selectedEndpointPreviews(compareStore.form.value))
const availableSavedModels = computed(() => modelStore.items.value.filter(item => item.enabled))

async function submitAndStream() {
  const request = buildBenchmarkRequest(compareStore.form.value)
  await compareStore.submit(request)
  if (compareStore.currentTask.value?.taskType === 'COMPARE') {
    streamStore.openStream(compareStore.currentTask.value.taskId)
  }
}

function addModel() {
  addCompareModel(compareStore.form.value)
}

function removeModel(id: string) {
  const message = removeCompareModel(compareStore.form.value, id)
  if (message) {
    compareStore.errorMessage.value = message
  }
}

function updateProtocol(id: string, protocol: EndpointProtocol) {
  updateCompareModelProtocol(compareStore.form.value, id, protocol)
}

function updateAuthMode(id: string, authMode: 'AUTHORIZATION' | 'X_API_KEY') {
  updateCompareModelAuthMode(compareStore.form.value, id, authMode)
}

function applySavedModel(targetModelId: string, savedModelId: string) {
  savedModelState[targetModelId] = savedModelId
  if (!savedModelId) {
    savedModelMessages[targetModelId] = ''
    return
  }
  const savedModel = availableSavedModels.value.find(item => item.modelId === savedModelId)
  if (!savedModel) {
    return
  }
  savedModelMessages[targetModelId] = applySavedModelToCompareTarget(compareStore.form.value, targetModelId, savedModel)
}

function handleFormatPreview(id: string, section: 'headers' | 'body') {
  try {
    formatPreviewSection(compareStore.form.value, id, section)
    compareStore.errorMessage.value = ''
  } catch (error) {
    compareStore.errorMessage.value = error instanceof Error ? error.message : 'JSON 格式化失败'
  }
}

function handleValidatePreview(id: string, section: 'headers' | 'body') {
  try {
    validatePreviewSection(compareStore.form.value, id, section)
    compareStore.errorMessage.value = 'JSON 校验通过'
  } catch (error) {
    compareStore.errorMessage.value = error instanceof Error ? error.message : 'JSON 校验失败'
  }
}

function handleResetPreview(id: string) {
  resetRequestPreview(compareStore.form.value, id)
  clearPreviewMessage()
}

function clearPreviewMessage() {
  if (compareStore.errorMessage.value === 'JSON 校验通过') {
    compareStore.errorMessage.value = ''
  }
}

function updateTheme(value: ThemeMode) {
  applyTheme(value)
}

onMounted(async () => {
  await modelStore.loadModels()
})

onBeforeUnmount(() => {
  streamStore.closeStream()
  compareStore.stopPolling()
})
</script>

<template>
  <section class="page-stack">
    <TopCommandBar title="模型对比测试" subtitle="选择两个模型做单次与并发对比，并实时查看左右输出。" :theme="theme" :status="status" :loading="compareStore.loading.value" @submit="submitAndStream" @add-model="addModel" @update:theme="updateTheme" />
    <p v-if="errorMessage" class="error-banner">{{ errorMessage }}</p>
    <section class="workspace-grid workspace-grid--single">
      <BenchmarkForm
        :model-value="compareStore.form.value"
        :loading="compareStore.loading.value"
        :previews="previews"
        :saved-models="availableSavedModels"
        :saved-model-selections="savedModelState"
        :saved-model-messages="savedModelMessages"
        @submit="submitAndStream"
        @add-model="addModel"
        @remove-model="removeModel"
        @update:protocol="updateProtocol"
        @update:auth-mode="updateAuthMode"
        @format-preview="handleFormatPreview"
        @validate-preview="handleValidatePreview"
        @reset-preview="handleResetPreview"
        @clear-preview-message="clearPreviewMessage"
        @apply:saved-model="applySavedModel"
      />
      <BenchmarkResultView :task="compareStore.currentTask.value" :stream-a="streamStore.endpointAStream.value" :stream-b="streamStore.endpointBStream.value" :csv-download-path="compareStore.currentTask.value?.result?.csvDownloadPath ?? null" />
    </section>
  </section>
</template>
