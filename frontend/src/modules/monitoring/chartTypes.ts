export type ChartTone = 'primary' | 'info' | 'warning' | 'danger' | 'purple' | 'success'
export type MonitoringStatus = 'success' | 'warning' | 'error' | 'info' | 'muted'

export interface MonitoringTrendSeries {
  label: string
  value: string
  hint: string
  path: string
  areaPath?: string
  tone: ChartTone
}

export interface MonitoringRuntimeSignal {
  label: string
  value: string
  status: MonitoringStatus
}

export interface MonitoringProtocolItem {
  label: string
  value: string
  meta: string
  share: number
  status: MonitoringStatus
}
