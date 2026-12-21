import type {DistributionBucket, MockerProtocol} from './types'

export function defaultFirstTokenLatency(): DistributionBucket[] {
  return [
    { weight: 60, min: 1000, max: 3000, outcome: 'SUCCESS' },
    { weight: 30, min: 4000, max: 30000, outcome: 'SUCCESS' },
    { weight: 9, min: 31000, max: 60000, outcome: 'SUCCESS' },
    { weight: 1, min: 1000, max: 3000, outcome: 'ERROR' }
  ]
}

export function defaultCompletionLatency(): DistributionBucket[] {
  return [
    { weight: 60, min: 3000, max: 5000, outcome: 'SUCCESS' },
    { weight: 30, min: 6000, max: 60000, outcome: 'SUCCESS' },
    { weight: 9, min: 61000, max: 120000, outcome: 'SUCCESS' },
    { weight: 1, min: 3000, max: 120000, outcome: 'ERROR' }
  ]
}

export function defaultOutputTokens(): DistributionBucket[] {
  return [
    { weight: 60, min: 10000, max: 30000, outcome: 'SUCCESS' },
    { weight: 30, min: 30001, max: 100000, outcome: 'SUCCESS' },
    { weight: 10, min: 100001, max: 1000000, outcome: 'SUCCESS' }
  ]
}

export function defaultStreamPacing() {
  return {
    streamPacingMode: 'TOKEN_RATE' as const,
    minChunkIntervalMs: 80,
    maxChunkIntervalMs: 250
  }
}

export function samplePathFor(protocol: MockerProtocol) {
  if (
    protocol === 'VOLC_IMAGE_GENERATIONS' ||
    protocol === 'ALI_IMAGE_GENERATIONS' ||
    protocol === 'VOLC_VIDEO_TASKS' ||
    protocol === 'ALI_VIDEO_TASKS'
  ) {
    return 'mocker-samples/media-rich.json'
  }
  if (protocol === 'MINIMAX_SPEECH_T2A') {
    return 'mocker-samples/speech-rich.json'
  }
  if (protocol === 'OPENAI_RESPONSES') {
    return 'mocker-samples/openai-responses-rich.json'
  }
  if (protocol === 'ANTHROPIC_MESSAGES') {
    return 'mocker-samples/anthropic-messages-rich.json'
  }
  return 'mocker-samples/openai-chat-rich.json'
}

export function protocolPath(protocol: MockerProtocol) {
  if (protocol === 'VOLC_IMAGE_GENERATIONS') {
    return '/api/v3/images/generations'
  }
  if (protocol === 'ALI_IMAGE_GENERATIONS') {
    return '/compatible-mode/v1/images/generations'
  }
  if (protocol === 'VOLC_VIDEO_TASKS') {
    return '/api/v3/contents/generations/tasks'
  }
  if (protocol === 'ALI_VIDEO_TASKS') {
    return '/api/v1/services/aigc/video-generation/video-synthesis'
  }
  if (protocol === 'MINIMAX_SPEECH_T2A') {
    return '/v1/t2a_v2'
  }
  if (protocol === 'OPENAI_RESPONSES') {
    return '/v1/responses'
  }
  if (protocol === 'ANTHROPIC_MESSAGES') {
    return '/v1/messages'
  }
  return '/v1/chat/completions'
}

export function defaultModelFor(protocol: MockerProtocol) {
  if (protocol === 'ANTHROPIC_MESSAGES') return 'mocker-anthropic-messages'
  if (protocol === 'OPENAI_RESPONSES') return 'mocker-openai-responses'
  if (protocol === 'VOLC_IMAGE_GENERATIONS') return 'doubao-seedream-5-0-260128'
  if (protocol === 'ALI_IMAGE_GENERATIONS') return 'wan2.7-image'
  if (protocol === 'VOLC_VIDEO_TASKS') return 'doubao-seedance-2-0-fast-260128'
  if (protocol === 'ALI_VIDEO_TASKS') return 'wan2.7-t2v'
  if (protocol === 'MINIMAX_SPEECH_T2A') return 'speech-2.8-hd'
  return 'mocker-openai-chat'
}
