import type {
    AuthMode,
    BenchmarkFormState,
    BenchmarkRequest,
    EndpointPreview,
    EndpointProtocol,
    SavedCompareModelOption,
    TestModel
} from '../types'

function generateId() {
  const cryptoRef = globalThis.crypto as Crypto | undefined
  if (cryptoRef?.randomUUID) {
    return cryptoRef.randomUUID()
  }
  if (cryptoRef?.getRandomValues) {
    const bytes = new Uint8Array(16)
    cryptoRef.getRandomValues(bytes)
    bytes[6] = (bytes[6] & 0x0f) | 0x40
    bytes[8] = (bytes[8] & 0x3f) | 0x80
    const hex = Array.from(bytes, byte => byte.toString(16).padStart(2, '0')).join('')
    return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`
  }
  return `id-${Date.now()}-${Math.random().toString(16).slice(2)}`
}

function createEmptyModel(name = '新模型'): TestModel {
  return {
    id: generateId(),
    name,
    baseUrl: '',
    apiKey: '',
    model: '',
    protocol: 'ANTHROPIC_MESSAGES',
    authMode: 'AUTHORIZATION',
    requestPath: '',
    requestHeaders: '',
    requestBody: '',
    modelRegistryId: '',
    storedApiKeyConfigured: false
  }
}

function normalizeBaseUrl(baseUrl: string) {
  return baseUrl.endsWith('/') ? baseUrl.slice(0, -1) : baseUrl
}

function isAbsoluteUrl(url: string) {
  return /^https?:\/\//i.test(url)
}

export function defaultPath(protocol: EndpointProtocol) {
  if (protocol === 'OPENAI_CHAT_COMPLETIONS') {
    return '/v1/chat/completions'
  }
  if (protocol === 'OPENAI_RESPONSES') {
    return '/v1/responses'
  }
  return '/v1/messages'
}

function ensureAuthMode(model: Partial<TestModel>): AuthMode {
  return model.authMode ?? 'AUTHORIZATION'
}

export function defaultHeaders(model: TestModel) {
  const credential = model.apiKey || (model.modelRegistryId && model.storedApiKeyConfigured
    ? '[使用模型管理中的已保存密钥]'
    : '')
  const headers: Record<string, string> = {
    'content-type': 'application/json',
    accept: 'text/event-stream'
  }
  if (model.authMode === 'X_API_KEY') {
    headers['x-api-key'] = credential
  } else {
    headers.Authorization = `Bearer ${credential}`
  }
  if (model.protocol === 'ANTHROPIC_MESSAGES') {
    headers['anthropic-version'] = '2023-06-01'
  }
  return headers
}

export function defaultBody(model: TestModel, formState: BenchmarkFormState) {
  if (model.protocol === 'OPENAI_RESPONSES') {
    return {
      model: model.model,
      max_output_tokens: formState.maxTokens,
      stream: true,
      input: [{ role: 'user', content: [{ type: 'input_text', text: formState.prompt }] }]
    }
  }
  if (model.protocol === 'OPENAI_CHAT_COMPLETIONS') {
    return {
      model: model.model,
      max_tokens: formState.maxTokens,
      max_completion_tokens: formState.maxTokens,
      stream: true,
      messages: [{ role: 'user', content: formState.prompt }]
    }
  }
  return {
    model: model.model,
    max_tokens: formState.maxTokens,
    stream: true,
    messages: [{ role: 'user', content: formState.prompt }]
  }
}

function stringifyJson(value: unknown) {
  return JSON.stringify(value, null, 2)
}

function formatJsonText(text: string, fallback: unknown) {
  const source = text.trim() ? text : stringifyJson(fallback)
  return stringifyJson(JSON.parse(source))
}

function validateJsonText(text: string, fallback: unknown) {
  JSON.parse(text.trim() ? text : stringifyJson(fallback))
}

function resolveRequestUrl(model: TestModel) {
  const rawPath = model.requestPath.trim()
  if (!rawPath) {
    return `${normalizeBaseUrl(model.baseUrl)}${defaultPath(model.protocol)}`
  }
  if (isAbsoluteUrl(rawPath)) {
    return rawPath
  }
  return `${normalizeBaseUrl(model.baseUrl)}${rawPath.startsWith('/') ? rawPath : `/${rawPath}`}`
}

function buildEndpointPreview(model: TestModel, formState: BenchmarkFormState): EndpointPreview {
  const defaultHeadersObject = defaultHeaders(model)
  const defaultBodyObject = defaultBody(model, formState)
  return {
    url: resolveRequestUrl(model),
    defaultPath: defaultPath(model.protocol),
    headersText: model.requestHeaders.trim() || stringifyJson(defaultHeadersObject),
    defaultHeadersText: stringifyJson(defaultHeadersObject),
    bodyText: model.requestBody.trim() || stringifyJson(defaultBodyObject),
    defaultBodyText: stringifyJson(defaultBodyObject)
  }
}

function validateJson(text: string, fieldName: string) {
  if (!text.trim()) {
    return
  }
  try {
    JSON.parse(text)
  } catch {
    throw new Error(`${fieldName} 不是合法 JSON`)
  }
}

function toEndpointRequest(model: TestModel) {
  validateJson(model.requestHeaders, `${model.name || '模型'} Headers`)
  validateJson(model.requestBody, `${model.name || '模型'} Body`)
  return {
    name: model.name,
    baseUrl: model.baseUrl,
    apiKey: model.apiKey,
    model: model.model,
    protocol: model.protocol,
    authMode: model.authMode,
    requestPath: model.requestPath,
    requestHeaders: model.requestHeaders,
    requestBody: model.requestBody,
    modelRegistryId: model.modelRegistryId || undefined
  }
}

function applyEndpointDefaults(model: Partial<TestModel>): TestModel {
  return {
    id: generateId(),
    name: model.name ?? '',
    baseUrl: model.baseUrl ?? '',
    apiKey: model.apiKey ?? '',
    model: model.model ?? '',
    protocol: model.protocol ?? 'ANTHROPIC_MESSAGES',
    authMode: ensureAuthMode(model),
    requestPath: model.requestPath ?? '',
    requestHeaders: model.requestHeaders ?? '',
    requestBody: model.requestBody ?? '',
    modelRegistryId: model.modelRegistryId ?? '',
    storedApiKeyConfigured: false
  }
}

export function createInitialForm(): BenchmarkFormState {
  const modelA = createEmptyModel('Model A')
  const modelB = createEmptyModel('Model B')
  return {
    testModels: [modelA, modelB],
    selection: {
      endpointAId: modelA.id,
      endpointBId: modelB.id
    },
    prompt: '',
    maxTokens: 256,
    concurrency: 5,
    connectTimeoutSeconds: 30,
    readTimeoutSeconds: 120,
    writeTimeoutSeconds: 30
  }
}

export function createCompareFormState() {
  return createInitialForm()
}

export function addCompareModel(form: BenchmarkFormState) {
  form.testModels.push(createEmptyModel(`Model ${form.testModels.length + 1}`))
}

export function removeCompareModel(form: BenchmarkFormState, id: string): string {
  if (form.testModels.length <= 2) {
    return '至少保留两个测试模型'
  }
  form.testModels = form.testModels.filter(model => model.id !== id)
  if (form.selection.endpointAId === id) {
    form.selection.endpointAId = form.testModels[0]?.id ?? ''
  }
  if (form.selection.endpointBId === id) {
    form.selection.endpointBId = form.testModels[1]?.id ?? form.testModels[0]?.id ?? ''
  }
  return ''
}

export function updateCompareModelProtocol(form: BenchmarkFormState, id: string, protocol: EndpointProtocol) {
  const model = form.testModels.find(item => item.id === id)
  if (!model) {
    return
  }
  model.protocol = protocol
  if (!model.requestPath.trim()) {
    model.requestPath = ''
  }
}

export function updateCompareModelAuthMode(form: BenchmarkFormState, id: string, authMode: AuthMode) {
  const model = form.testModels.find(item => item.id === id)
  if (!model) {
    return
  }
  model.authMode = authMode
}

export function resetRequestPreview(form: BenchmarkFormState, id: string) {
  const model = form.testModels.find(item => item.id === id)
  if (!model) {
    return
  }
  model.requestPath = ''
  model.requestHeaders = ''
  model.requestBody = ''
}

export function selectedEndpointPreviews(form: BenchmarkFormState) {
  const endpointA = form.testModels.find(model => model.id === form.selection.endpointAId)
  const endpointB = form.testModels.find(model => model.id === form.selection.endpointBId)
  return {
    endpointA: endpointA ? buildEndpointPreview(endpointA, form) : null,
    endpointB: endpointB ? buildEndpointPreview(endpointB, form) : null
  }
}

export function formatPreviewSection(form: BenchmarkFormState, id: string, section: 'headers' | 'body') {
  const model = form.testModels.find(item => item.id === id)
  if (!model) {
    return
  }
  if (section === 'headers') {
    model.requestHeaders = formatJsonText(model.requestHeaders, defaultHeaders(model))
    return
  }
  model.requestBody = formatJsonText(model.requestBody, defaultBody(model, form))
}

export function validatePreviewSection(form: BenchmarkFormState, id: string, section: 'headers' | 'body') {
  const model = form.testModels.find(item => item.id === id)
  if (!model) {
    return
  }
  if (section === 'headers') {
    validateJsonText(model.requestHeaders, defaultHeaders(model))
    return
  }
  validateJsonText(model.requestBody, defaultBody(model, form))
}

export function buildBenchmarkRequest(form: BenchmarkFormState): BenchmarkRequest {
  const endpointA = form.testModels.find(model => model.id === form.selection.endpointAId)
  const endpointB = form.testModels.find(model => model.id === form.selection.endpointBId)
  if (!endpointA || !endpointB) {
    throw new Error('请先选择本轮比较的两个测试模型')
  }
  if (endpointA.id === endpointB.id) {
    throw new Error('A/B 不能选择同一个测试模型')
  }
  return {
    endpointA: toEndpointRequest(endpointA),
    endpointB: toEndpointRequest(endpointB),
    prompt: form.prompt,
    maxTokens: form.maxTokens,
    concurrency: form.concurrency,
    connectTimeoutSeconds: form.connectTimeoutSeconds,
    readTimeoutSeconds: form.readTimeoutSeconds,
    writeTimeoutSeconds: form.writeTimeoutSeconds
  }
}

export function fillFormFromRequest(request: BenchmarkRequest): BenchmarkFormState {
  const modelA = applyEndpointDefaults(request.endpointA)
  const modelB = applyEndpointDefaults(request.endpointB)
  modelA.apiKey = ''
  modelB.apiKey = ''
  modelA.storedApiKeyConfigured = !!request.endpointA.modelRegistryId
  modelB.storedApiKeyConfigured = !!request.endpointB.modelRegistryId
  return {
    testModels: [modelA, modelB],
    selection: {
      endpointAId: modelA.id,
      endpointBId: modelB.id
    },
    prompt: request.prompt,
    maxTokens: request.maxTokens,
    concurrency: request.concurrency,
    connectTimeoutSeconds: request.connectTimeoutSeconds,
    readTimeoutSeconds: request.readTimeoutSeconds,
    writeTimeoutSeconds: request.writeTimeoutSeconds
  }
}

export function applySavedModelToCompareTarget(form: BenchmarkFormState, targetModelId: string, savedModel: SavedCompareModelOption): string {
  const targetModel = form.testModels.find(model => model.id === targetModelId)
  if (!targetModel) {
    return ''
  }

  targetModel.name = savedModel.name
  targetModel.baseUrl = savedModel.baseUrl
  targetModel.apiKey = ''
  targetModel.model = savedModel.model
  targetModel.protocol = savedModel.protocol
  targetModel.authMode = savedModel.authMode
  targetModel.requestPath = savedModel.requestPath
  targetModel.requestHeaders = savedModel.requestHeaders
  targetModel.requestBody = savedModel.requestBody
  targetModel.modelRegistryId = savedModel.modelId
  targetModel.storedApiKeyConfigured = savedModel.apiKeyConfigured

  return savedModel.apiKeyConfigured
    ? '已绑定模型管理中的已保存密钥，提交时由服务端安全解密使用，页面不会展示明文。'
    : '已从模型管理回填模型配置，但该模型未保存 API Key，请补充后再执行对比测试。'
}
