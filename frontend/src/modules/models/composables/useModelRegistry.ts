import {ref} from 'vue'
import {createModel, deleteModel, fetchModels, updateModel} from '../api'
import type {ModelRegistryItem, ModelRegistryUpsertRequest} from '../types'

export function useModelRegistry() {
  const items = ref<ModelRegistryItem[]>([])
  const loading = ref(false)
  const errorMessage = ref('')

  async function loadModels() {
    loading.value = true
    try {
      errorMessage.value = ''
      items.value = await fetchModels()
    } catch (error) {
      errorMessage.value = error instanceof Error ? error.message : '加载模型列表失败'
      items.value = []
    } finally {
      loading.value = false
    }
  }

  async function saveModel(payload: ModelRegistryUpsertRequest, modelId?: string) {
    loading.value = true
    try {
      errorMessage.value = ''
      if (modelId) {
        await updateModel(modelId, payload)
      } else {
        await createModel(payload)
      }
      await loadModels()
      return true
    } catch (error) {
      errorMessage.value = error instanceof Error ? error.message : '保存模型失败'
      return false
    } finally {
      loading.value = false
    }
  }

  async function removeModel(modelId: string) {
    loading.value = true
    try {
      errorMessage.value = ''
      await deleteModel(modelId)
      await loadModels()
    } catch (error) {
      errorMessage.value = error instanceof Error ? error.message : '删除模型失败'
    } finally {
      loading.value = false
    }
  }

  return {
    items,
    loading,
    errorMessage,
    loadModels,
    saveModel,
    removeModel
  }
}
