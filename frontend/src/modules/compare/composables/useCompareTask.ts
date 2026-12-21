import {reactive, toRefs} from 'vue'
import {createBenchmarkTask} from '../api'
import type {BenchmarkFormState, BenchmarkRequest} from '../types'
import type {BenchmarkTaskResponse, TaskHistoryItem} from '../../../shared/types/task'
import {fetchTaskDetail, fetchTaskHistory} from '../../history/api'
import {useTaskPolling} from '../../../shared/task/useTaskPolling'
import {buildBenchmarkRequest, createInitialForm, fillFormFromRequest} from './useCompareForm'

const state = reactive({
  form: createInitialForm() as BenchmarkFormState,
  currentTask: null as BenchmarkTaskResponse | null,
  history: [] as TaskHistoryItem[],
  loading: false,
  errorMessage: ''
})

const polling = useTaskPolling()

export function useCompareTask() {
  async function loadDefaults() {
    state.form = createInitialForm()
  }

  async function loadHistory() {
    state.history = await fetchTaskHistory()
  }

  async function submit(request?: BenchmarkRequest) {
    try {
      state.errorMessage = ''
      state.loading = true
      state.currentTask = await createBenchmarkTask(request ?? buildBenchmarkRequest(state.form))
      await loadHistory()
      startPolling(state.currentTask.taskId)
    } catch (error) {
      state.loading = false
      state.errorMessage = error instanceof Error ? error.message : '请求失败'
    }
  }

  async function loadTask(taskId: string) {
    try {
      state.errorMessage = ''
      state.currentTask = await fetchTaskDetail(taskId)
    } catch (error) {
      state.errorMessage = error instanceof Error ? error.message : '加载任务失败'
    }
  }

  async function refillTask(taskId: string) {
    await loadTask(taskId)
    if (state.currentTask?.taskType === 'COMPARE' && state.currentTask.request) {
      state.form = fillFormFromRequest(state.currentTask.request as BenchmarkRequest)
      state.errorMessage = '已回填历史参数，请重新设置两个模型的 API Key 后再提交。'
    }
  }

  function startPolling(taskId: string) {
    polling.start(async () => {
      await loadTask(taskId)
      if (state.currentTask && ['SUCCESS', 'FAILED'].includes(state.currentTask.status)) {
        state.loading = false
        polling.stop()
        await loadHistory()
      }
    })
  }

  function stopPolling() {
    polling.stop()
  }

  return {
    ...toRefs(state),
    loadDefaults,
    loadHistory,
    submit,
    loadTask,
    refillTask,
    startPolling,
    stopPolling
  }
}
