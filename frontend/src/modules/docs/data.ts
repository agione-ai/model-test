export type RecipeGroup = 'text' | 'image' | 'video' | 'audio'
export type BadgeStatus = 'success' | 'warning' | 'info' | 'recommended'

export interface MockerDocRow {
  code: string
  protocol: string
  model: string
  path: string
  group: RecipeGroup
}

export interface IntegrationRecipe {
  key: string
  group: RecipeGroup
  title: string
  caption: string
  method: 'GET' | 'POST'
  path: string
  headers: string[]
  body?: Record<string, unknown>
}

export const recipeTabs: Array<{ key: RecipeGroup; label: string; caption: string; status: BadgeStatus }> = [
  { key: 'text', label: '文本协议', caption: 'Chat / Responses / Messages', status: 'success' },
  { key: 'image', label: '图片生成', caption: 'Seedream / Wan Image', status: 'info' },
  { key: 'video', label: '视频任务', caption: 'Seedance / Wan Video', status: 'warning' },
  { key: 'audio', label: '语音合成', caption: 'MiniMax T2A HTTP', status: 'recommended' }
]

export const mockers: MockerDocRow[] = [
  { code: '0001', protocol: 'OpenAI Chat Completions', model: 'mocker-openai-chat', path: '/mocker/0001/v1/chat/completions', group: 'text' },
  { code: '0002', protocol: 'OpenAI Responses', model: 'mocker-openai-responses', path: '/mocker/0002/v1/responses', group: 'text' },
  { code: '0003', protocol: 'Anthropic Messages', model: 'mocker-anthropic-messages', path: '/mocker/0003/v1/messages', group: 'text' },
  { code: '0004', protocol: 'Volc Seedream Image', model: 'doubao-seedream-5-0-260128', path: '/mocker/0004/api/v3/images/generations', group: 'image' },
  { code: '0005', protocol: 'Volc Seedream Image', model: 'doubao-seedream-4-5-251128', path: '/mocker/0005/api/v3/images/generations', group: 'image' },
  { code: '0006', protocol: 'Ali Wan Image', model: 'wan2.7-image', path: '/mocker/0006/compatible-mode/v1/images/generations', group: 'image' },
  { code: '0007', protocol: 'Ali Wan Image Pro', model: 'wan2.7-image-pro', path: '/mocker/0007/compatible-mode/v1/images/generations', group: 'image' },
  { code: '0008', protocol: 'Volc Seedance Video Task', model: 'doubao-seedance-2-0-fast-260128', path: '/mocker/0008/api/v3/contents/generations/tasks', group: 'video' },
  { code: '0009', protocol: 'Volc Seedance Video Task', model: 'doubao-seedance-2-0-260128', path: '/mocker/0009/api/v3/contents/generations/tasks', group: 'video' },
  { code: '0010', protocol: 'Ali Wan Image-to-Video Task', model: 'wan2.7-i2v', path: '/mocker/0010/api/v1/services/aigc/video-generation/video-synthesis', group: 'video' },
  { code: '0011', protocol: 'Ali Wan Reference-to-Video Task', model: 'wan2.7-r2v', path: '/mocker/0011/api/v1/services/aigc/video-generation/video-synthesis', group: 'video' },
  { code: '0012', protocol: 'Ali Wan Text-to-Video Task', model: 'wan2.7-t2v', path: '/mocker/0012/api/v1/services/aigc/video-generation/video-synthesis', group: 'video' },
  { code: '0013', protocol: 'Ali Wan Video Edit Task', model: 'wan2.7-videoedit', path: '/mocker/0013/api/v1/services/aigc/video-generation/video-synthesis', group: 'video' },
  { code: '0014', protocol: 'MiniMax Speech T2A HTTP', model: 'speech-2.8-hd', path: '/mocker/0014/v1/t2a_v2', group: 'audio' }
]

export const recipes: IntegrationRecipe[] = [
  {
    key: 'openai-chat',
    group: 'text',
    title: 'OpenAI Chat Completions',
    caption: '支持非流式、SSE 流式和 tool/function call。',
    method: 'POST',
    path: '/mocker/0001/v1/chat/completions',
    headers: [],
    body: {
      model: 'mocker-openai-chat',
      stream: true,
      messages: [
        { role: 'user', content: 'Stream a long answer slowly.' }
      ]
    }
  },
  {
    key: 'openai-responses',
    group: 'text',
    title: 'OpenAI Responses',
    caption: '适合验证 Responses lifecycle event 与 function call。',
    method: 'POST',
    path: '/mocker/0002/v1/responses',
    headers: [],
    body: {
      model: 'mocker-openai-responses',
      stream: true,
      input: 'Create an operational summary for the model router.'
    }
  },
  {
    key: 'anthropic-messages',
    group: 'text',
    title: 'Anthropic Messages',
    caption: '兼容 Anthropic Messages 与 tool use 请求格式。',
    method: 'POST',
    path: '/mocker/0003/v1/messages',
    headers: ['anthropic-version: 2023-06-01'],
    body: {
      model: 'mocker-anthropic-messages',
      stream: true,
      max_tokens: 1024,
      messages: [
        { role: 'user', content: 'Stream an Anthropic-compatible response.' }
      ]
    }
  },
  {
    key: 'volc-image',
    group: 'image',
    title: 'Volc Seedream Image',
    caption: '火山图片生成同步返回模拟。',
    method: 'POST',
    path: '/mocker/0004/api/v3/images/generations',
    headers: [],
    body: {
      model: 'doubao-seedream-5-0-260128',
      prompt: 'A clean product render on a white background',
      size: '2048x2048',
      response_format: 'url'
    }
  },
  {
    key: 'ali-image',
    group: 'image',
    title: 'Ali Wan Image',
    caption: '阿里兼容模式图片生成。',
    method: 'POST',
    path: '/mocker/0006/compatible-mode/v1/images/generations',
    headers: [],
    body: {
      model: 'wan2.7-image',
      prompt: 'A clean product render on a white background',
      size: '1024*1024'
    }
  },
  {
    key: 'ali-image-task-query',
    group: 'image',
    title: 'Ali Image Task Query',
    caption: '使用返回的 task_id 查询图片异步任务。',
    method: 'GET',
    path: '/mocker/0006/api/v1/tasks/{task_id}',
    headers: []
  },
  {
    key: 'volc-video-task',
    group: 'video',
    title: 'Volc Seedance Video Task',
    caption: '火山视频生成任务创建。',
    method: 'POST',
    path: '/mocker/0008/api/v3/contents/generations/tasks',
    headers: [],
    body: {
      model: 'doubao-seedance-2-0-fast-260128',
      content: [
        { type: 'text', text: 'A camera glides through a modern data center' }
      ],
      resolution: '720p',
      ratio: '16:9',
      duration: 5
    }
  },
  {
    key: 'volc-video-query',
    group: 'video',
    title: 'Volc Task Query',
    caption: '使用任务 id 查询火山视频任务状态。',
    method: 'GET',
    path: '/mocker/0008/api/v3/contents/generations/tasks/{id}',
    headers: []
  },
  {
    key: 'ali-video-task',
    group: 'video',
    title: 'Ali Wan Video Task',
    caption: '阿里视频任务创建，t2v/i2v/r2v/videoedit 共用任务协议。',
    method: 'POST',
    path: '/mocker/0012/api/v1/services/aigc/video-generation/video-synthesis',
    headers: [],
    body: {
      model: 'wan2.7-t2v',
      input: { prompt: 'A camera glides through a modern data center' },
      parameters: { size: '1280*720', duration: 5 }
    }
  },
  {
    key: 'ali-video-query',
    group: 'video',
    title: 'Ali Task Query',
    caption: '使用 task_id 查询阿里视频任务状态。',
    method: 'GET',
    path: '/mocker/0012/api/v1/tasks/{task_id}',
    headers: []
  },
  {
    key: 'minimax-speech-t2a',
    group: 'audio',
    title: 'MiniMax Speech T2A',
    caption: '同步语音合成 HTTP，支持 hex 或 URL 音频占位返回。',
    method: 'POST',
    path: '/mocker/0014/v1/t2a_v2',
    headers: [],
    body: {
      model: 'speech-2.8-hd',
      text: '欢迎使用模型模拟器进行语音合成协议验证。',
      stream: false,
      voice_setting: {
        voice_id: 'male-qn-qingse',
        speed: 1,
        vol: 1,
        pitch: 0
      },
      audio_setting: {
        sample_rate: 32000,
        bitrate: 128000,
        format: 'mp3',
        channel: 1
      },
      output_format: 'hex'
    }
  }
]

export const mockerColumns = [
  { key: 'code', label: 'Code', mono: true },
  { key: 'protocol', label: 'Protocol' },
  { key: 'model', label: 'Model', mono: true },
  { key: 'path', label: 'Request Path', mono: true }
]
