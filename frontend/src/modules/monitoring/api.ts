import {requestJson} from '../../shared/api/http'
import type {MockerMonitoringOverview} from './types'

export interface MockerMonitoringQuery {
  minutes: number
  platform?: string
  model?: string
  accessKeyFingerprint?: string
}

export function fetchMockerMonitoringOverview(query: MockerMonitoringQuery): Promise<MockerMonitoringOverview> {
  const params = new URLSearchParams()
  params.set('minutes', String(query.minutes))
  if (query.platform) params.set('platform', query.platform)
  if (query.model) params.set('model', query.model)
  if (query.accessKeyFingerprint) params.set('accessKeyFingerprint', query.accessKeyFingerprint)
  return requestJson<MockerMonitoringOverview>(`/api/mocker-monitor/overview?${params.toString()}`)
}
