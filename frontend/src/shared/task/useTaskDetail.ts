import {ref} from 'vue'
import type {BenchmarkTaskResponse} from '../types/task'
import {fetchTaskDetail} from '../../modules/history/api'

export function useTaskDetail() {
  const currentTask = ref<BenchmarkTaskResponse | null>(null)
  const loading = ref(false)
  const errorMessage = ref('')

  async function loadTask(taskId: string) {
    loading.value = true
    try {
      errorMessage.value = ''
      currentTask.value = await fetchTaskDetail(taskId)
    } catch (error) {
      errorMessage.value = error instanceof Error ? error.message : '加载任务失败'
      currentTask.value = null
    } finally {
      loading.value = false
    }
  }

  return {
    currentTask,
    loading,
    errorMessage,
    loadTask
  }
}
