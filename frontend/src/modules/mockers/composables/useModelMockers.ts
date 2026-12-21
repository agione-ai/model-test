import {ref} from 'vue'
import {createMocker, deleteMocker, fetchMockers, updateMocker} from '../api'
import type {ModelMockerItem, ModelMockerUpsertRequest} from '../types'

export function useModelMockers() {
  const items = ref<ModelMockerItem[]>([])
  const loading = ref(false)
  const errorMessage = ref('')

  async function loadMockers() {
    loading.value = true
    try {
      errorMessage.value = ''
      items.value = await fetchMockers()
    } catch (error) {
      errorMessage.value = error instanceof Error ? error.message : 'Failed to load model mockers.'
      items.value = []
    } finally {
      loading.value = false
    }
  }

  async function saveMocker(payload: ModelMockerUpsertRequest, code?: string) {
    loading.value = true
    try {
      errorMessage.value = ''
      if (code) {
        await updateMocker(code, payload)
      } else {
        await createMocker(payload)
      }
      await loadMockers()
      return true
    } catch (error) {
      errorMessage.value = error instanceof Error ? error.message : 'Failed to save model mocker.'
      return false
    } finally {
      loading.value = false
    }
  }

  async function removeMocker(code: string) {
    loading.value = true
    try {
      errorMessage.value = ''
      await deleteMocker(code)
      await loadMockers()
    } catch (error) {
      errorMessage.value = error instanceof Error ? error.message : 'Failed to delete model mocker.'
    } finally {
      loading.value = false
    }
  }

  return {
    items,
    loading,
    errorMessage,
    loadMockers,
    saveMocker,
    removeMocker
  }
}
