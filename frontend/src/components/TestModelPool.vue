<script setup lang="ts">
import CompareSelector from './CompareSelector.vue'
import TestModelCard from './TestModelCard.vue'
import type {
  AuthMode,
  CompareSelection,
  EndpointProtocol,
  SavedCompareModelOption,
  TestModel
} from '../modules/compare/types'

const props = defineProps<{
  models: TestModel[]
  selection: CompareSelection
  savedModels: SavedCompareModelOption[]
  savedModelSelections: Record<string, string>
  savedModelMessages: Record<string, string>
}>()

const emit = defineEmits<{
  add: []
  remove: [string]
  'update:protocol': [string, EndpointProtocol]
  'update:auth-mode': [string, AuthMode]
  'apply:saved-model': [string, string]
}>()
</script>

<template>
  <section class="config-card">
    <div class="panel-header">
      <div>
        <p class="eyebrow">Model Pool</p>
        <h3>测试模型池</h3>
      </div>
      <div class="topbar__actions">
        <span class="status-badge status-badge--blue">{{ props.models.length }} Endpoints</span>
        <button type="button" class="primary-action compact add-model-button" @click="emit('add')">+ 添加测试模型</button>
      </div>
    </div>

    <div class="endpoint-grid">
      <TestModelCard
        v-for="(model, index) in props.models"
        :key="model.id"
        :model="model"
        :index="index"
        :saved-models="props.savedModels"
        :selected-saved-model-id="props.savedModelSelections[model.id] ?? ''"
        :saved-model-message="props.savedModelMessages[model.id] ?? ''"
        @remove="emit('remove', $event)"
        @update:protocol="(id, protocol) => emit('update:protocol', id, protocol)"
        @update:auth-mode="(id, authMode) => emit('update:auth-mode', id, authMode)"
        @apply:saved-model="(targetModelId, savedModelId) => emit('apply:saved-model', targetModelId, savedModelId)"
      />
    </div>

    <CompareSelector :models="props.models" :selection="props.selection" />
  </section>
</template>
