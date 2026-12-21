import type {AuthMode, EndpointProtocol, EndpointRequest} from '../../shared/types/endpoint'
import type {ModelRegistryItem} from '../models/types'

export type {AuthMode, EndpointProtocol}

export type SavedCompareModelOption = Pick<ModelRegistryItem,
  'modelId' |
  'name' |
  'baseUrl' |
  'apiKeyConfigured' |
  'model' |
  'protocol' |
  'authMode' |
  'requestPath' |
  'requestHeaders' |
  'requestBody' |
  'enabled'
>

export interface BenchmarkRequest {
  endpointA: EndpointRequest
  endpointB: EndpointRequest
  prompt: string
  maxTokens: number
  concurrency: number
  connectTimeoutSeconds: number
  readTimeoutSeconds: number
  writeTimeoutSeconds: number
}

export interface EndpointPreview {
  url: string
  defaultPath: string
  headersText: string
  defaultHeadersText: string
  bodyText: string
  defaultBodyText: string
}

export interface TestModel {
  id: string
  name: string
  baseUrl: string
  apiKey: string
  model: string
  protocol: EndpointProtocol
  authMode: AuthMode
  requestPath: string
  requestHeaders: string
  requestBody: string
  modelRegistryId: string
  storedApiKeyConfigured: boolean
}

export interface CompareSelection {
  endpointAId: string
  endpointBId: string
}

export interface BenchmarkFormState {
  testModels: TestModel[]
  selection: CompareSelection
  prompt: string
  maxTokens: number
  concurrency: number
  connectTimeoutSeconds: number
  readTimeoutSeconds: number
  writeTimeoutSeconds: number
}
