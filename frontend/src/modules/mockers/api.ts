import {requestJson} from '../../shared/api/http'
import type {ModelMockerItem, ModelMockerUpsertRequest} from './types'

export function fetchMockers(): Promise<ModelMockerItem[]> {
  return requestJson<ModelMockerItem[]>('/api/mockers')
}

export function createMocker(payload: ModelMockerUpsertRequest): Promise<ModelMockerItem> {
  return requestJson<ModelMockerItem>('/api/mockers', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  })
}

export function updateMocker(code: string, payload: ModelMockerUpsertRequest): Promise<ModelMockerItem> {
  return requestJson<ModelMockerItem>(`/api/mockers/${code}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  })
}

export function deleteMocker(code: string): Promise<void> {
  return requestJson<void>(`/api/mockers/${code}`, {
    method: 'DELETE'
  })
}
