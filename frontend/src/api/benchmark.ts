export {createTaskEventSource as createBenchmarkEventSource} from '../shared/api/event-source'
export {resolveApiUrl, requestJson} from '../shared/api/http'
export {createBenchmarkTask} from '../modules/compare/api'
export {createInspectionTask} from '../modules/inspection/api'
export {fetchTaskDetail as fetchBenchmarkTask, fetchTaskHistory} from '../modules/history/api'
export {fetchModels, createModel, updateModel, deleteModel} from '../modules/models/api'

export function csvDownloadUrl(pathOrTaskId: string): string {
  if (!pathOrTaskId) {
    return ''
  }
  if (pathOrTaskId.startsWith('/')) {
    return pathOrTaskId
  }
  return `/api/benchmarks/${pathOrTaskId}/csv`
}
