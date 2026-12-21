import {ref} from 'vue'
import type {RequestMetrics, TaskEventPayload} from '../../../shared/types/task'
import type {InspectionLiveItem} from '../types'
import {useTaskEventStream} from '../../../shared/task/useTaskEventStream'

export function useInspectionStream() {
  const items = ref<InspectionLiveItem[]>([])
  const stream = useTaskEventStream(handleEvent, '巡检实时进度连接中断，正在尝试重连')

  function openStream(taskId: string) {
    items.value = []
    stream.openStream(taskId)
  }

  function handleEvent(event: TaskEventPayload) {
    if (event.taskType !== 'INSPECTION') {
      return
    }
    if (event.endpoint) {
      upsert(event.endpoint, event.status, event.payload, event.message)
    }
    if (event.event === 'inspection_task_completed' || event.event === 'inspection_task_failed') {
      stream.closeStream()
    }
  }

  function upsert(endpointName: string, status: string, metrics: RequestMetrics | null, message: string | null) {
    const next = [...items.value]
    const index = next.findIndex(item => item.endpointName === endpointName)
    const record: InspectionLiveItem = { endpointName, status, metrics, message }
    if (index >= 0) {
      next[index] = record
    } else {
      next.push(record)
    }
    items.value = next
  }

  return {
    items,
    streamError: stream.streamError,
    openStream,
    closeStream: stream.closeStream
  }
}
