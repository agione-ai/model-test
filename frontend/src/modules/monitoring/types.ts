export interface MockerMetricTotals {
  requestCount: number
  successCount: number
  errorCount: number
  authFailureCount: number
  interruptedCount: number
  inputTokens: number
  cacheTokens: number
  outputTokens: number
  totalTokens: number
  rpm: number
  tpm: number
  throughputTokensPerSecond: number
  currentRpm: number
  currentTpm: number
  currentThroughputTokensPerSecond: number
  peakRpm: number
  peakTpm: number
  peakThroughputTokensPerSecond: number
  successRate: number
  errorRate: number
  interruptedRate: number
  avgFirstTokenLatencyMs: number
  firstTokenLatencyP95Ms: number
  firstTokenLatencyP99Ms: number
  maxFirstTokenLatencyMs: number
  avgCompletionLatencyMs: number
  completionLatencyP95Ms: number
  completionLatencyP99Ms: number
  maxCompletionLatencyMs: number
  activeRequests: number
  activeStreams: number
  activeVirtualTasks: number
}

export interface MockerMetricTimeseriesPoint {
  minuteEpoch: number
  minute: string
  requestCount: number
  successCount: number
  errorCount: number
  authFailureCount: number
  interruptedCount: number
  inputTokens: number
  cacheTokens: number
  outputTokens: number
  totalTokens: number
  rpm: number
  tpm: number
  throughputTokensPerSecond: number
  errorRate: number
  avgFirstTokenLatencyMs: number
  firstTokenLatencyP95Ms: number
  firstTokenLatencyP99Ms: number
  avgCompletionLatencyMs: number
  completionLatencyP95Ms: number
  completionLatencyP99Ms: number
}

export interface MockerMetricDimension {
  key: string
  label: string
  requestCount: number
  successCount: number
  errorCount: number
  authFailureCount: number
  interruptedCount: number
  inputTokens: number
  cacheTokens: number
  outputTokens: number
  totalTokens: number
  rpm: number
  tpm: number
  throughputTokensPerSecond: number
  currentRpm: number
  currentTpm: number
  currentThroughputTokensPerSecond: number
  peakRpm: number
  peakTpm: number
  peakThroughputTokensPerSecond: number
  successRate: number
  errorRate: number
  interruptedRate: number
  avgFirstTokenLatencyMs: number
  firstTokenLatencyP95Ms: number
  firstTokenLatencyP99Ms: number
  avgCompletionLatencyMs: number
  completionLatencyP95Ms: number
  completionLatencyP99Ms: number
}

export interface MockerLiveEvent {
  occurredAt: string
  severity: string
  platform: string
  mockerCode: string
  model: string
  accessKeyFingerprint: string
  message: string
}

export interface MockerMonitoringOverview {
  generatedAt: string
  rangeMinutes: number
  totals: MockerMetricTotals
  timeseries: MockerMetricTimeseriesPoint[]
  modelRanking: MockerMetricDimension[]
  accessKeyRanking: MockerMetricDimension[]
  platformRanking: MockerMetricDimension[]
  protocolRanking: MockerMetricDimension[]
  liveEvents: MockerLiveEvent[]
}
