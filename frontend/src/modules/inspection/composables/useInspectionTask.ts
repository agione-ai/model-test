import {reactive, toRefs} from 'vue'
import {createInspectionTask} from '../api'
import type {InspectionRequest} from '../types'
import type {BenchmarkTaskResponse} from '../../../shared/types/task'
import {fetchTaskDetail} from '../../history/api'
import {useTaskPolling} from '../../../shared/task/useTaskPolling'

const state = reactive({
  currentTask: null as BenchmarkTaskResponse | null,
  loading: false,
  errorMessage: ''
})

const polling = useTaskPolling()

export function useInspectionTask() {
  async function submit(request: InspectionRequest) {
    state.loading = true
    state.errorMessage = ''
    try {
      state.currentTask = await createInspectionTask(request)
      startPolling(state.currentTask.taskId)
    } catch (error) {
      state.loading = false
      state.errorMessage = error instanceof Error ? error.message : '巡检任务提交失败'
    }
  }

  async function loadTask(taskId: string) {
    try {
      state.errorMessage = ''
      state.currentTask = await fetchTaskDetail(taskId)
    } catch (error) {
      state.errorMessage = error instanceof Error ? error.message : '加载巡检任务失败'
    }
  }

  function startPolling(taskId: string) {
    polling.start(async () => {
      await loadTask(taskId)
      if (state.currentTask && ['SUCCESS', 'FAILED'].includes(state.currentTask.status)) {
        state.loading = false
        polling.stop()
      }
    })
  }

  function stopPolling() {
    polling.stop()
  }

  return {
    ...toRefs(state),
    submit,
    loadTask,
    stopPolling
  }
}
