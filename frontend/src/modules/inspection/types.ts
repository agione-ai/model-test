import type {RequestMetrics} from '../../shared/types/task'

export interface InspectionRequest {
  modelIds: string[]
  prompt: string
  maxTokens: number
  maxParallelism: number
  connectTimeoutSeconds: number
  readTimeoutSeconds: number
  writeTimeoutSeconds: number
}

export type InspectionLiveItem = {
  endpointName: string
  status: string
  metrics: RequestMetrics | null
  message: string | null
}
