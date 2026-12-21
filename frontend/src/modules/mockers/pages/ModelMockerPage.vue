<script setup lang="ts">
import {computed, onMounted, ref} from 'vue'
import AgHeaderBox from '../../../components/agione/AgHeaderBox.vue'
import AgStatusBadge from '../../../components/agione/AgStatusBadge.vue'
import ModelMockerEditorDialog from '../components/ModelMockerEditorDialog.vue'
import ModelMockerList from '../components/ModelMockerList.vue'
import {useModelMockers} from '../composables/useModelMockers'
import type {ModelMockerItem, ModelMockerUpsertRequest} from '../types'

const store = useModelMockers()
const dialogOpen = ref(false)
const editingMocker = ref<ModelMockerItem | null>(null)
const enabledCount = computed(() => store.items.value.filter(item => item.enabled).length)

function createNew() {
  editingMocker.value = null
  dialogOpen.value = true
}

function editMocker(mocker: ModelMockerItem) {
  editingMocker.value = mocker
  dialogOpen.value = true
}

async function saveMocker(payload: ModelMockerUpsertRequest, code?: string) {
  const success = await store.saveMocker(payload, code)
  if (success) {
    dialogOpen.value = false
  }
}

onMounted(async () => {
  await store.loadMockers()
})
</script>

<template>
  <section class="page-stack">
    <AgHeaderBox eyebrow="Model Mocker" title="模型模拟器" subtitle="创建本地协议模拟入口，验证流式节奏、usage、延迟分布与异常中断。">
      <template #actions>
        <AgStatusBadge status="info" :label="`Total ${store.items.value.length}`" />
        <AgStatusBadge status="success" :label="`Enabled ${enabledCount}`" />
        <button class="primary-action" @click="createNew">新增模拟器</button>
      </template>
    </AgHeaderBox>
    <p v-if="store.errorMessage.value" class="error-banner">{{ store.errorMessage.value }}</p>
    <ModelMockerList :items="store.items.value" @edit="editMocker" @remove="store.removeMocker" />
    <ModelMockerEditorDialog :open="dialogOpen" :mocker="editingMocker" @close="dialogOpen = false" @save="saveMocker" />
  </section>
</template>
