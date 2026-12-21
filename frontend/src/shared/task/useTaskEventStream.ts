import {ref} from 'vue'
import type {TaskEventPayload} from '../types/task'
import {createTaskEventSource} from '../api/event-source'

export function useTaskEventStream(onEvent: (event: TaskEventPayload) => void, reconnectMessage: string) {
  const streamError = ref('')
  let eventSource: EventSource | null = null
  let reconnectTimer: number | null = null
  let activeTaskId = ''

  function connect(taskId: string) {
    eventSource = createTaskEventSource(taskId, event => {
      streamError.value = ''
      onEvent(event)
    })
    eventSource.onerror = () => {
      streamError.value = reconnectMessage
      if (eventSource) {
        eventSource.close()
        eventSource = null
      }
      if (!reconnectTimer && activeTaskId === taskId) {
        reconnectTimer = window.setTimeout(() => {
          reconnectTimer = null
          connect(taskId)
        }, 1000)
      }
    }
  }

  function openStream(taskId: string) {
    closeStream()
    activeTaskId = taskId
    streamError.value = ''
    connect(taskId)
  }

  function closeStream() {
    activeTaskId = ''
    if (reconnectTimer != null) {
      window.clearTimeout(reconnectTimer)
      reconnectTimer = null
    }
    if (eventSource) {
      eventSource.close()
      eventSource = null
    }
  }

  return {
    streamError,
    openStream,
    closeStream
  }
}
