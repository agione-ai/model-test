import type {BenchmarkRequest} from './types'
import type {BenchmarkTaskResponse} from '../../shared/types/task'
import {requestJson} from '../../shared/api/http'

export function createBenchmarkTask(payload: BenchmarkRequest): Promise<BenchmarkTaskResponse> {
  return requestJson<BenchmarkTaskResponse>('/api/benchmarks', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  })
}
