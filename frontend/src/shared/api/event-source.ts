import type {TaskEventPayload} from '../types/task'
import {resolveApiUrl} from './http'

export function createTaskEventSource(taskId: string, onEvent: (event: TaskEventPayload) => void): EventSource {
  const eventSource = new EventSource(resolveApiUrl(`/api/benchmarks/${taskId}/events`))
  const forward = (event: MessageEvent) => onEvent(JSON.parse(event.data) as TaskEventPayload)

  eventSource.addEventListener('endpointA_delta', forward)
  eventSource.addEventListener('endpointB_delta', forward)
  eventSource.addEventListener('task_completed', forward)
  eventSource.addEventListener('task_failed', forward)
  eventSource.addEventListener('inspection_model_queued', forward)
  eventSource.addEventListener('inspection_model_started', forward)
  eventSource.addEventListener('inspection_model_progress', forward)
  eventSource.addEventListener('inspection_model_completed', forward)
  eventSource.addEventListener('inspection_model_failed', forward)
  eventSource.addEventListener('inspection_task_completed', forward)
  eventSource.addEventListener('inspection_task_failed', forward)

  return eventSource
}
