export type EndpointProtocol = 'ANTHROPIC_MESSAGES' | 'OPENAI_CHAT_COMPLETIONS' | 'OPENAI_RESPONSES'

export type AuthMode = 'AUTHORIZATION' | 'X_API_KEY'

export interface EndpointRequest {
  name: string
  baseUrl: string
  apiKey: string
  model: string
  protocol: EndpointProtocol
  authMode: AuthMode
  requestPath: string
  requestHeaders: string
  requestBody: string
  modelRegistryId?: string
}
