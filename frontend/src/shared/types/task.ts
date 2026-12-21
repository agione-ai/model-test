import type {BenchmarkRequest} from '../../modules/compare/types'
import type {InspectionRequest} from '../../modules/inspection/types'

export type TaskType = 'COMPARE' | 'INSPECTION'

export interface RequestMetrics {
  scenario: string
  endpointName: string
  requestIndex: number
  success: boolean
  connectionReused: boolean
  connectionTimeMs: number | null
  ttftMs: number
  totalTimeMs: number
  inputTokens: number
  outputTokens: number
  errorMessage: string | null
  requestStartedAt: string | null
  firstTokenAt: string | null
  finishedAt: string | null
  requestUrl: string | null
  requestHeaders: string | null
  requestBody: string | null
  responseProtocolText: string | null
  responseProtocolPreview: string | null
  responseProtocolTruncated: boolean
  responseFormatHint: string | null
  rawOutputText: string | null
  rawOutputPreview: string | null
  rawOutputTruncated: boolean
  outputFormatHint: string | null
  httpStatusCode: number | null
  errorCode: string | null
  errorBodyPreview: string | null
}

export interface Stats {
  min: number
  avg: number
  p50: number
  p95: number
  max: number
}

export interface BenchmarkSummary {
  scenario: string
  endpointName: string
  totalCount: number
  successCount: number
  failureCount: number
  connectionStats: Stats
  ttftStats: Stats
  totalStats: Stats
  inputTokenStats: Stats
  outputTokenStats: Stats
  totalOutputTokens: number
  averageOutputTokens: number
  outputTokensPerSecond: number
}

export interface InspectionFailureSummary {
  label: string
  count: number
}

export interface InspectionResult {
  totalCount: number
  successCount: number
  failureCount: number
  items: RequestMetrics[]
}

export interface BenchmarkResult {
  taskType: TaskType
  single: {
    endpointA: RequestMetrics | null
    endpointB: RequestMetrics | null
  } | null
  concurrent: {
    endpointA: BenchmarkSummary
    endpointB: BenchmarkSummary
  } | null
  inspection: InspectionResult | null
  csvDownloadPath: string | null
}

export interface TaskDetailResponse {
  taskId: string
  taskType: TaskType
  status: string
  createdAt: string
  startedAt: string | null
  finishedAt: string | null
  errorMessage: string | null
  request: BenchmarkRequest | InspectionRequest
  result: BenchmarkResult | null
}

export interface BenchmarkTaskResponse extends TaskDetailResponse {}

export interface TaskHistoryItem {
  taskId: string
  taskType: TaskType
  status: string
  createdAt: string
  endpointAName: string
  endpointAModel: string
  endpointBName: string
  endpointBModel: string
  promptPreview: string
  csvDownloadPath: string | null
}

export interface TaskEventPayload {
  event: string
  taskId: string
  taskType: TaskType
  endpoint: string | null
  status: string
  payload: RequestMetrics | null
  message: string | null
}
