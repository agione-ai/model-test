import type {ModelRegistryItem, ModelRegistryUpsertRequest} from './types'
import {requestJson} from '../../shared/api/http'

export function fetchModels(): Promise<ModelRegistryItem[]> {
  return requestJson<ModelRegistryItem[]>('/api/models')
}

export function createModel(payload: ModelRegistryUpsertRequest): Promise<ModelRegistryItem> {
  return requestJson<ModelRegistryItem>('/api/models', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  })
}

export function updateModel(modelId: string, payload: ModelRegistryUpsertRequest): Promise<ModelRegistryItem> {
  return requestJson<ModelRegistryItem>(`/api/models/${modelId}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  })
}

export function deleteModel(modelId: string): Promise<void> {
  return requestJson<void>(`/api/models/${modelId}`, {
    method: 'DELETE'
  })
}
