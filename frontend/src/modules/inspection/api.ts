import type {InspectionRequest} from './types'
import type {BenchmarkTaskResponse} from '../../shared/types/task'
import {requestJson} from '../../shared/api/http'

export function createInspectionTask(payload: InspectionRequest): Promise<BenchmarkTaskResponse> {
  return requestJson<BenchmarkTaskResponse>('/api/inspections', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  })
}
