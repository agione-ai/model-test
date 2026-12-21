import {ref} from 'vue'
import type {RequestMetrics, TaskEventPayload} from '../../../shared/types/task'
import {useTaskEventStream} from '../../../shared/task/useTaskEventStream'

export function useCompareStream() {
  const endpointAStream = ref<RequestMetrics | null>(null)
  const endpointBStream = ref<RequestMetrics | null>(null)

  const stream = useTaskEventStream(handleEvent, '实时输出连接中断，正在尝试重连')

  function handleEvent(event: TaskEventPayload) {
    if (event.taskType !== 'COMPARE') {
      return
    }
    if (event.endpoint === 'endpointA') {
      endpointAStream.value = event.payload
    }
    if (event.endpoint === 'endpointB') {
      endpointBStream.value = event.payload
    }
    if (event.event === 'task_completed' || event.event === 'task_failed') {
      stream.closeStream()
    }
  }

  function openStream(taskId: string) {
    endpointAStream.value = null
    endpointBStream.value = null
    stream.openStream(taskId)
  }

  return {
    endpointAStream,
    endpointBStream,
    streamError: stream.streamError,
    openStream,
    closeStream: stream.closeStream
  }
}
