import type {BenchmarkTaskResponse, TaskHistoryItem} from '../../shared/types/task'
import {requestJson} from '../../shared/api/http'

export function fetchTaskDetail(taskId: string): Promise<BenchmarkTaskResponse> {
  return requestJson<BenchmarkTaskResponse>(`/api/benchmarks/${taskId}`)
}

export function fetchTaskHistory(): Promise<TaskHistoryItem[]> {
  return requestJson<TaskHistoryItem[]>('/api/benchmarks/history')
}
