export type MockerProtocol =
  'OPENAI_CHAT_COMPLETIONS' |
  'OPENAI_RESPONSES' |
  'ANTHROPIC_MESSAGES' |
  'VOLC_IMAGE_GENERATIONS' |
  'ALI_IMAGE_GENERATIONS' |
  'VOLC_VIDEO_TASKS' |
  'ALI_VIDEO_TASKS' |
  'MINIMAX_SPEECH_T2A'
export type AccessKeyMode = 'ANY' | 'SINGLE' | 'MULTIPLE'
export type DistributionOutcome = 'SUCCESS' | 'ERROR'
export type StreamPacingMode = 'TOKEN_RATE' | 'EVEN_DURATION' | 'FIXED_CHUNKS'

export interface DistributionBucket {
  weight: number
  min: number
  max: number
  outcome: DistributionOutcome
}

export interface ModelMockerItem {
  code: string
  name: string
  protocol: MockerProtocol
  model: string
  accessKeyMode: AccessKeyMode
  accessKeyMasked: string[]
  firstTokenLatency: DistributionBucket[]
  completionLatency: DistributionBucket[]
  outputTokens: DistributionBucket[]
  streamPacingMode: StreamPacingMode
  minChunkIntervalMs: number
  maxChunkIntervalMs: number
  samplePath: string
  enabled: boolean
  requestBasePath: string
  createdAt: string
  updatedAt: string
}

export interface ModelMockerUpsertRequest {
  code?: string
  name: string
  protocol: MockerProtocol
  model: string
  accessKeyMode: AccessKeyMode
  accessKeys: string[]
  firstTokenLatency: DistributionBucket[]
  completionLatency: DistributionBucket[]
  outputTokens: DistributionBucket[]
  streamPacingMode: StreamPacingMode
  minChunkIntervalMs: number
  maxChunkIntervalMs: number
  samplePath: string
  enabled: boolean
}
