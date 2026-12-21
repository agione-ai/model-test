import type {AuthMode, EndpointProtocol} from '../../shared/types/endpoint'

export type {AuthMode, EndpointProtocol}

export interface ModelRegistryItem {
  modelId: string
  name: string
  baseUrl: string
  apiKeyMasked: string
  apiKeyConfigured: boolean
  model: string
  protocol: EndpointProtocol
  authMode: AuthMode
  requestPath: string
  requestHeaders: string
  requestBody: string
  enabled: boolean
  createdAt: string
  updatedAt: string
}

export interface ModelRegistryUpsertRequest {
  name: string
  baseUrl: string
  apiKey: string
  model: string
  protocol: EndpointProtocol
  authMode: AuthMode
  requestPath: string
  requestHeaders: string
  requestBody: string
  enabled: boolean
}
