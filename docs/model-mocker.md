# Model Mocker 接入说明

Model Mocker 是本项目内置的本地模型返回模拟器，用于给模型代理、模型路由、SDK、网关或压测平台验证协议报文、流式输出、token usage、tool/function call 和异常中断行为。

下面协议示例默认通过部署机回环地址访问。若端口不同，先设置 `MOCKER_BASE_URL`：

```bash
export MOCKER_BASE_URL=http://127.0.0.1:8081
```

默认提供 14 个内置模拟器：

| 编号 | 协议 | 请求路径 |
| --- | --- | --- |
| `0001` | OpenAI Chat Completions | `/mocker/0001/v1/chat/completions` |
| `0002` | OpenAI Responses | `/mocker/0002/v1/responses` |
| `0003` | Anthropic Messages | `/mocker/0003/v1/messages` |
| `0004` | Volc Seedream Image | `/mocker/0004/api/v3/images/generations` |
| `0005` | Volc Seedream Image | `/mocker/0005/api/v3/images/generations` |
| `0006` | Ali Wan Image | `/mocker/0006/compatible-mode/v1/images/generations` |
| `0007` | Ali Wan Image Pro | `/mocker/0007/compatible-mode/v1/images/generations` |
| `0008` | Volc Seedance Video Task | `/mocker/0008/api/v3/contents/generations/tasks` |
| `0009` | Volc Seedance Video Task | `/mocker/0009/api/v3/contents/generations/tasks` |
| `0010` | Ali Wan Image-to-Video Task | `/mocker/0010/api/v1/services/aigc/video-generation/video-synthesis` |
| `0011` | Ali Wan Reference-to-Video Task | `/mocker/0011/api/v1/services/aigc/video-generation/video-synthesis` |
| `0012` | Ali Wan Text-to-Video Task | `/mocker/0012/api/v1/services/aigc/video-generation/video-synthesis` |
| `0013` | Ali Wan Video Edit Task | `/mocker/0013/api/v1/services/aigc/video-generation/video-synthesis` |
| `0014` | MiniMax Speech T2A HTTP | `/mocker/0014/v1/t2a_v2` |

默认模拟器不校验 accessKey。若在页面中配置了单个或多个 accessKey，调用方可以使用下面任一方式传入：

```bash
-H 'Authorization: Bearer your-access-key'
-H 'x-api-key: your-access-key'
-H 'api-key: your-access-key'
```

## OpenAI Chat Completions

非流式：

```bash
curl -s -X POST "${MOCKER_BASE_URL:-http://127.0.0.1:8081}/mocker/0001/v1/chat/completions" \
  -H 'Content-Type: application/json' \
  -d '{
    "model": "mocker-openai-chat",
    "stream": false,
    "messages": [
      {"role": "user", "content": "Summarize the current routing result."}
    ]
  }'
```

流式：

```bash
curl -N -X POST "${MOCKER_BASE_URL:-http://127.0.0.1:8081}/mocker/0001/v1/chat/completions" \
  -H 'Content-Type: application/json' \
  -d '{
    "model": "mocker-openai-chat",
    "stream": true,
    "messages": [
      {"role": "user", "content": "Stream a long answer slowly."}
    ]
  }'
```

Function / tool call：

```bash
curl -s -X POST "${MOCKER_BASE_URL:-http://127.0.0.1:8081}/mocker/0001/v1/chat/completions" \
  -H 'Content-Type: application/json' \
  -d '{
    "model": "mocker-openai-chat",
    "stream": false,
    "messages": [
      {"role": "user", "content": "Check weather and inventory."}
    ],
    "tools": [
      {
        "type": "function",
        "function": {
          "name": "get_weather",
          "parameters": {
            "type": "object",
            "properties": {
              "location": {"type": "string"}
            }
          }
        }
      }
    ]
  }'
```

## OpenAI Responses

非流式：

```bash
curl -s -X POST "${MOCKER_BASE_URL:-http://127.0.0.1:8081}/mocker/0002/v1/responses" \
  -H 'Content-Type: application/json' \
  -d '{
    "model": "mocker-openai-responses",
    "stream": false,
    "input": "Create an operational summary for the model router."
  }'
```

流式：

```bash
curl -N -X POST "${MOCKER_BASE_URL:-http://127.0.0.1:8081}/mocker/0002/v1/responses" \
  -H 'Content-Type: application/json' \
  -d '{
    "model": "mocker-openai-responses",
    "stream": true,
    "input": [
      {
        "role": "user",
        "content": [
          {"type": "input_text", "text": "Stream a response with lifecycle events."}
        ]
      }
    ]
  }'
```

Function call：

```bash
curl -N -X POST "${MOCKER_BASE_URL:-http://127.0.0.1:8081}/mocker/0002/v1/responses" \
  -H 'Content-Type: application/json' \
  -d '{
    "model": "mocker-openai-responses",
    "stream": true,
    "input": "Search local knowledge and create a support ticket.",
    "tools": [
      {
        "type": "function",
        "name": "search_knowledge_base",
        "parameters": {
          "type": "object",
          "properties": {
            "query": {"type": "string"}
          }
        }
      }
    ]
  }'
```

## Anthropic Messages

非流式：

```bash
curl -s -X POST "${MOCKER_BASE_URL:-http://127.0.0.1:8081}/mocker/0003/v1/messages" \
  -H 'Content-Type: application/json' \
  -H 'anthropic-version: 2023-06-01' \
  -d '{
    "model": "mocker-anthropic-messages",
    "stream": false,
    "max_tokens": 1024,
    "messages": [
      {"role": "user", "content": "Generate a routing inspection summary."}
    ]
  }'
```

流式：

```bash
curl -N -X POST "${MOCKER_BASE_URL:-http://127.0.0.1:8081}/mocker/0003/v1/messages" \
  -H 'Content-Type: application/json' \
  -H 'anthropic-version: 2023-06-01' \
  -d '{
    "model": "mocker-anthropic-messages",
    "stream": true,
    "max_tokens": 1024,
    "messages": [
      {"role": "user", "content": "Stream an Anthropic-compatible response."}
    ]
  }'
```

Tool use：

```bash
curl -s -X POST "${MOCKER_BASE_URL:-http://127.0.0.1:8081}/mocker/0003/v1/messages" \
  -H 'Content-Type: application/json' \
  -H 'anthropic-version: 2023-06-01' \
  -d '{
    "model": "mocker-anthropic-messages",
    "stream": false,
    "max_tokens": 1024,
    "messages": [
      {"role": "user", "content": "Use a tool to check weather and maintenance windows."}
    ],
    "tools": [
      {
        "name": "get_weather",
        "description": "Get local weather from a mock tool.",
        "input_schema": {
          "type": "object",
          "properties": {
            "location": {"type": "string"}
          },
          "required": ["location"]
        }
      }
    ]
  }'
```

## 图片生成

火山 Seedream 图片协议：

```bash
curl -s -X POST "${MOCKER_BASE_URL:-http://127.0.0.1:8081}/mocker/0004/api/v3/images/generations" \
  -H 'Content-Type: application/json' \
  -d '{
    "model": "doubao-seedream-5-0-260128",
    "prompt": "A clean product render on a white background",
    "size": "2048x2048",
    "response_format": "url"
  }'
```

阿里 Wan 图片兼容协议：

```bash
curl -s -X POST "${MOCKER_BASE_URL:-http://127.0.0.1:8081}/mocker/0006/compatible-mode/v1/images/generations" \
  -H 'Content-Type: application/json' \
  -d '{
    "model": "wan2.7-image",
    "prompt": "A clean product render on a white background",
    "size": "1024*1024"
  }'
```

阿里 Wan 图片异步任务协议可使用同一模拟器访问：

```bash
curl -s -X POST "${MOCKER_BASE_URL:-http://127.0.0.1:8081}/mocker/0006/api/v1/services/aigc/multimodal-generation/generation" \
  -H 'Content-Type: application/json' \
  -d '{
    "model": "wan2.7-image",
    "input": {"prompt": "A clean product render on a white background"},
    "parameters": {"size": "1024*1024", "n": 1}
  }'
```

随后使用返回的 `task_id` 查询：

```bash
curl -s "${MOCKER_BASE_URL:-http://127.0.0.1:8081}/mocker/0006/api/v1/tasks/{task_id}"
```

## 视频生成任务

火山 Seedance 视频任务：

```bash
curl -s -X POST "${MOCKER_BASE_URL:-http://127.0.0.1:8081}/mocker/0008/api/v3/contents/generations/tasks" \
  -H 'Content-Type: application/json' \
  -d '{
    "model": "doubao-seedance-2-0-fast-260128",
    "content": [{"type": "text", "text": "A camera glides through a modern data center"}],
    "resolution": "720p",
    "ratio": "16:9",
    "duration": 5
  }'
```

查询火山任务：

```bash
curl -s "${MOCKER_BASE_URL:-http://127.0.0.1:8081}/mocker/0008/api/v3/contents/generations/tasks/{id}"
```

阿里 Wan 视频任务：

```bash
curl -s -X POST "${MOCKER_BASE_URL:-http://127.0.0.1:8081}/mocker/0012/api/v1/services/aigc/video-generation/video-synthesis" \
  -H 'Content-Type: application/json' \
  -d '{
    "model": "wan2.7-t2v",
    "input": {"prompt": "A camera glides through a modern data center"},
    "parameters": {"size": "1280*720", "duration": 5}
  }'
```

查询阿里任务：

```bash
curl -s "${MOCKER_BASE_URL:-http://127.0.0.1:8081}/mocker/0012/api/v1/tasks/{task_id}"
```

## 语音合成

MiniMax Speech T2A HTTP：

```bash
curl -s -X POST "${MOCKER_BASE_URL:-http://127.0.0.1:8081}/mocker/0014/v1/t2a_v2" \
  -H 'Content-Type: application/json' \
  -d '{
    "model": "speech-2.8-hd",
    "text": "欢迎使用模型模拟器进行语音合成协议验证。",
    "stream": false,
    "voice_setting": {
      "voice_id": "male-qn-qingse",
      "speed": 1,
      "vol": 1,
      "pitch": 0
    },
    "audio_setting": {
      "sample_rate": 32000,
      "bitrate": 128000,
      "format": "mp3",
      "channel": 1
    },
    "output_format": "hex"
  }'
```

## 流式节奏与中断

每个模拟器可在页面中配置：

- 首 token 返回分布。
- 请求结束时间分布。
- 输出 token 数分布。
- 流式节奏模式：默认 `TOKEN_RATE`（按 token 速率模拟），另支持 `EVEN_DURATION`（按总耗时均摊）与 `FIXED_CHUNKS`（固定分片数，支持 0ms 零延迟突发多帧 SSE，用于网关静态耗时压测）。
- Chunk 间隔范围：默认 `80-250ms`（在 `FIXED_CHUNKS` 模式下表示目标分片数范围）。

命中错误分布时，模拟器会在首 token 前或流式输出中途主动中断，用于验证调用方的失败处理。
