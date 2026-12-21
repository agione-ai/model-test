<script setup lang="ts">
import {computed, onMounted, ref} from 'vue'
import AgHeaderBox from '../../../components/agione/AgHeaderBox.vue'
import AgStatusBadge from '../../../components/agione/AgStatusBadge.vue'
import ModelEditorDialog from '../../../components/model-registry/ModelEditorDialog.vue'
import ModelList from '../../../components/model-registry/ModelList.vue'
import {useModelRegistry} from '../composables/useModelRegistry'
import type {ModelRegistryItem, ModelRegistryUpsertRequest} from '../types'

const store = useModelRegistry()
const dialogOpen = ref(false)
const editingModel = ref<ModelRegistryItem | null>(null)
const enabledCount = computed(() => store.items.value.filter(item => item.enabled).length)

function createNew() {
  editingModel.value = null
  dialogOpen.value = true
}

function editModel(model: ModelRegistryItem) {
  editingModel.value = model
  dialogOpen.value = true
}

async function saveModel(payload: ModelRegistryUpsertRequest, modelId?: string) {
  const success = await store.saveModel(payload, modelId)
  if (success) {
    dialogOpen.value = false
  }
}

onMounted(async () => {
  await store.loadModels()
})
</script>

<template>
  <section class="page-stack">
    <AgHeaderBox eyebrow="Model Registry" title="模型管理" subtitle="集中维护模型连接、协议、认证方式与请求模板。">
      <template #actions>
        <AgStatusBadge status="info" :label="`Total ${store.items.value.length}`" />
        <AgStatusBadge status="success" :label="`Enabled ${enabledCount}`" />
        <button class="primary-action" @click="createNew">新增模型</button>
      </template>
    </AgHeaderBox>
    <p v-if="store.errorMessage.value" class="error-banner">{{ store.errorMessage.value }}</p>
    <ModelList :items="store.items.value" @edit="editModel" @remove="store.removeModel" />
    <ModelEditorDialog :open="dialogOpen" :model="editingModel" @close="dialogOpen = false" @save="saveModel" />
  </section>
</template>
