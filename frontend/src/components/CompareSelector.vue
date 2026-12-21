<script setup lang="ts">
import type {CompareSelection, TestModel} from '../modules/compare/types'

defineProps<{
  models: TestModel[]
  selection: CompareSelection
}>()
</script>

<template>
  <section class="form-section">
    <div class="form-section__header">
      <p class="eyebrow">A/B Selection</p>
      <h3>本轮比较对象</h3>
    </div>
    <div class="metrics-grid">
      <select v-model="selection.endpointAId">
        <option value="">选择 A 端模型</option>
        <option v-for="model in models" :key="model.id + '-a'" :value="model.id">{{ model.name || model.model || model.id }}</option>
      </select>
      <select v-model="selection.endpointBId">
        <option value="">选择 B 端模型</option>
        <option v-for="model in models" :key="model.id + '-b'" :value="model.id">{{ model.name || model.model || model.id }}</option>
      </select>
    </div>
  </section>
</template>
