import {ref} from 'vue'
import type {TaskHistoryItem} from '../../../shared/types/task'
import {fetchTaskHistory} from '../api'

export function useTaskHistory() {
  const history = ref<TaskHistoryItem[]>([])
  const loading = ref(false)
  const errorMessage = ref('')

  async function loadHistory() {
    loading.value = true
    try {
      errorMessage.value = ''
      history.value = await fetchTaskHistory()
    } catch (error) {
      errorMessage.value = error instanceof Error ? error.message : '加载历史记录失败'
      history.value = []
    } finally {
      loading.value = false
    }
  }

  return {
    history,
    loading,
    errorMessage,
    loadHistory
  }
}
