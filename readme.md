# Model Tester 使用指南

Model Tester 用于本地模拟多协议大模型推理接口（Model Mocker），并提供一键化的数据初始化脚本与 AGIOne 5 种聚合模型路由策略自动化测试及 Excel 报告能力。

**全流程总览：**
> **1. 准备环境与配置（`.local` / `.env` / `reports/`）** → **2. 部署服务（`model-tester` + `mock-ingress`）** → **3. 数据与平台资源初始化（`init_platform_data.py`）** → **4. 执行 5 个聚合模型策略测试（`run_aggregate_strategy_test.py`）** → **5. 查看终端结论概述与 `reports/` 下 Excel 报告**

更详细的平台接口约定、回滚与排障说明见 [Model Tester 操作手册](docs/model-tester-runbook.md)。

---

## 一、环境准备

### 1. 基础依赖
- **推荐方式（容器运行，零本地运行时依赖）**：
  - Docker Engine
  - `docker-compose` **1.29+**（仓库提供 [`scripts/compose.sh`](scripts/compose.sh) 自动检测并优先调用 `docker-compose`）
- **可选方式（宿主机直接跑 Python 脚本）**：
  - Python 3.11+，并安装依赖：`pip install -r scripts/aggregate-fixtures/qa/requirements.txt`

### 2. 初始化配置文件与报告目录
在仓库根目录执行（首次执行，已有文件勿覆盖）：

```bash
cp config-examples/local.env .local
cp .env.example .env
chmod 600 .local .env
mkdir -p reports
```

> **注意（`docker-compose 1.29` 兼容）**：`.local` 与 `.env` 中的配置值**不要加单/双引号，也不要留行尾空格或行内 `# 注释`**。

### 3. 填写 `.local`（部署地址与 AGIOne 网关参数）

| 配置项 | 是否必填 | 说明与示例 |
| --- | --- | --- |
| `MODEL_TESTER_BIND_IP` / `MODEL_TESTER_PORT` | 选填 | 管理界面绑定地址与端口，默认 `127.0.0.1` / `8081` |
| `MODEL_TESTER_MOCK_BIND_IP` / `MODEL_TESTER_MOCK_PORT` | 选填 | 专用 Mock 推理代理监听地址与端口，默认 `127.0.0.1` / `8082` |
| `MODEL_TESTER_MOCK_ALLOWED_SOURCE` | 选填 | 允许访问 Mock 代理（`8082`）的来源 IP 或 CIDR，默认 `10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,127.0.0.0/8`（覆盖常见内网与回环网段；如需收紧可改为具体 XAPI 来源 IP，禁止 `0.0.0.0/0`） |
| `MODEL_TESTER_MOCK_BASE_URL` | 联调必填 | AGIOne XAPI 可访问到的 Mock 代理地址（不带 `/mocker`），例如 `https://mocker.example.com:8082` |
| `MODEL_TESTER_PUBLIC_BASE_URL` | 返回媒体 URL 时选填 | 媒体 Mock 返回的公网或受控内网基址；留空时返回相对路径，例如 `https://mocker.example.com` |
| `MODEL_TESTER_ADMIN_TOKEN` | 跨机管理必填 | 管理 API 的访问令牌；默认回环地址可留空，非回环访问必须通过 `X-Model-Tester-Admin-Token` 发送 |
| `AGIONE_XAPI_BASE_URL` | 联调必填 | 目标 AGIOne 网关 XAPI 前缀，例如 `https://gateway.example.com/hyperone/xapi` |
| `AGIONE_SHOST` / `AGIONE_STATIC_ROUTE` | 按环境选填 | 目标网关要求路由头时填写，不需要时留空 |
| `AGIONE_ALLOW_HTTP` | 按需填写 | 目标网关为内网 `http://` 时设为 `1`，`https://` 保持 `0` |
| `AGIONE_FIXTURE_NAMESPACE` | 选填 | 资源命名空间，默认 `model-tester`；多套测试隔离时建议改独立值（如 `model-tester-222`） |
| `AGIONE_MODEL_AUTHOR_UID` / `AGIONE_MODEL_AUTHOR_ID` | 选填 | **均可留空**：留空时自动按 `authorUid=<AGIONE_FIXTURE_NAMESPACE>` 查找并在缺失时自动创建；也可填已有作者的 `authorUid` 或纯数字主键 ID |
| `AGIONE_ISOLATED_TEST` | 专项必填 | 启用成功率故障对照或体验预热专项时，在独占测试夹具环境下设为 `1` |
| `MODEL_TESTER_APP_IMAGE` / `MODEL_TESTER_QA_IMAGE` | 选填 | 使用预构建或镜像仓库镜像时指定镜像标签 |

### 4. 填写 `.env`（AGIOne 密钥与模型定价）
- `AGIONE_OPERATOR_API_KEY` / `AGIONE_OPERATOR_API_SECRET`：Operator 角色有效 System AK/SK（`type=0`）
- `AGIONE_PROVIDER_API_KEY` / `AGIONE_PROVIDER_API_SECRET`：Provider 角色有效 System AK/SK（`type=0`）
- `AGIONE_MODEL_API_KEY`：Provider 租户有效 Model API Key（`type=2`，仅推理跑测必需）
- `AGIONE_PRICE_*_INPUT_PER_MTOK` / `AGIONE_PRICE_*_OUTPUT_PER_MTOK`：8 个测试模型的输入/输出单价（模板已预填隔离测试建议值，保持正数且最多 6 位小数）


### 5. 配置参考
- ``.env`` 配置样例
```
# AGIOne 平台WEB访问地址
AGIONE_BASE_URL=http://master.agione.opr

# AGIOne 平台模型请求 Base URL，通常是$AGIONE_BASE_URL/hyperone/xapi
AGIONE_XAPI_BASE_URL=http://master.agione.opr/hyperone/xapi

# AGIOne 平台 operator 账号系统 API ak 信息，operator 账号登录后
# 在设置->我的 Keys->System API AK/SK Pairs中，点击“创建Key”或使用历史已经创建过的ak
AGIONE_OPERATOR_API_KEY=ak-xxxxxx
AGIONE_OPERATOR_API_SECRET=sk-xxxx

# AGIOne 平台 provider 账号系统 API ak 信息，provider 账号登录后
# 在设置->我的 Keys->System API AK/SK Pairs中，点击“创建Key”或使用历史已经创建过的ak
AGIONE_PROVIDER_API_KEY=ak-xxxx
AGIONE_PROVIDER_API_SECRET=sk-xxxxx

# AGIOne 平台 provider 账号模型调用 api-key，provider 账号登录后
# 在设置->我的 Keys->Model API Keys中，点击“创建Key”或历史已经创建过的 api-key
AGIONE_MODEL_API_KEY=ak-xxxxx
```

- `.local`配置样例
```
# model tester 提供的模型接口监听 ip和端口，通常 0.0.0.0和 8081，不变
MODEL_TESTER_BIND_IP=0.0.0.0
MODEL_TESTER_PORT=8081
# model tester WEB访问监听ip和端口，通常0.0.0.0和 8082，不变
MODEL_TESTER_MOCK_BIND_IP=0.0.0.0
MODEL_TESTER_MOCK_PORT=8082

# 允许访问 Mock 推理代理（8082）的来源 IP/网段白名单；默认放行私有内网与回环网段，如需更严格隔离可收紧为具体 XAPI 源 IP
MODEL_TESTER_MOCK_ALLOWED_SOURCE=10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,127.0.0.0/8
# tester WEB及模型API地址，部署tester的节点 ip+8082端口
MODEL_TESTER_MOCK_BASE_URL=http://192.168.31.222:8082

# AGIOne 平台模型请求 Base URL，通常是$AGIONE_BASE_URL/hyperone/xapi
AGIONE_XAPI_BASE_URL=http://master.agione.opr/hyperone/xapi
# 可以设置为空
AGIONE_INFERENCE_URL=
# 可以设置为空
AGIONE_SHOST=
# 可以设置为空
AGIONE_STATIC_ROUTE=
# 若 AGIOne 模型 API 是 http协议，需要设置为 1
AGIONE_ALLOW_HTTP=1

# 使用这个默认值，或更改，长度不操过 20
AGIONE_FIXTURE_NAMESPACE=model-tester-222
# 设置为空，除非明确要指定 agione 侧的模型作者
AGIONE_MODEL_AUTHOR_ID=

# 固定值，用来服务启动时，作为 model tester api 的认证凭证
AGIONE_ISOLATED_TEST=1
MODEL_TESTER_ADMIN_TOKEN=fc7d5f40bfbdb52649b0ce7e1a087f14fc3d96b0b7df3eda
```
---

## 二、构建与部署 Model Tester

### 1. 准备镜像（二选一）
- **方式 A：免 build 快速开始（推荐，直接下载预打包镜像）**
  - 预打包镜像已包含部署与全部测试所需的两个镜像（`model-tester-app:local` 与 `model-tester-qa:local`，覆盖 `model-tester`、`qa` 和 `mock-ingress` 全部 3 个服务），下载并导入后无需拉取基础镜像，也无需执行 `build`：
    ```bash
    # 在目标机仓库根目录下载预打包镜像并导入 Docker：
    curl -fSL -o model-tester-images.tar.gz https://wanm.oss-cn-beijing.aliyuncs.com/data/model-tester-images.tar.gz
    docker load -i model-tester-images.tar.gz
    ```
  - 若使用自有镜像仓库，也可在 `.local` 中直接配置 `MODEL_TESTER_APP_IMAGE` 和 `MODEL_TESTER_QA_IMAGE` 跳过构建。
  - 如需自行在构建机重新打包离线镜像：
    ```bash
    docker-compose --env-file .local --profile qa build model-tester qa
    docker save model-tester-app:local model-tester-qa:local | gzip > model-tester-images.tar.gz
    ```
- **方式 B：在目标机从源码本地构建**
  ```bash
  bash deploy.sh --build
  docker-compose --env-file .local --profile qa build qa
  ```

### 2. 快速启动服务
`deploy.sh` 默认使用 `--no-build` 快速启动，不重复编译：

```bash
# 1. 启动 Model Tester 应用（默认端口 8081）
bash deploy.sh

# 2. 启动受控 Mock 推理代理（默认端口 8082，仅放行 5 个聚合夹具推理路径和白名单来源 IP）
docker-compose --env-file .local --profile ingress up -d --no-build mock-ingress

# 3. 检查容器状态
docker-compose --env-file .local --profile ingress ps
```

容器启动后由 Flyway 自动建表并初始化 14 个内置模拟器，打开 `http://<主机IP>:8081/` 可进入管理界面。

---

## 三、数据与目标平台资源初始化

使用独立脚本 [`scripts/aggregate-fixtures/init_platform_data.py`](scripts/aggregate-fixtures/init_platform_data.py) 一次性完成两端初始化（支持幂等重跑，存量一致则 `SKIPPED_EXISTING`，配置漂移报 `CONFLICT` 不覆盖）：

1. **本地 Model Tester 夹具初始化**：写入并校验 5 个聚合测试夹具（`91001`–`91005`），并发出 10 条 JSON/SSE 冒烟验证。
2. **目标 AGIOne 平台自动建资源**：按依赖顺序自动创建/复用全部 15 个资源：
   - 模型作者（未填数字 ID 时按 `authorUid` 查找，不存在自动创建）
   - 元模型（`<namespace>-agg-chat-v1`）
   - 模型源（`<namespace>-mocker`）
   - 3 个固定 Endpoint（`91001` / `91002` / `91003`）
   - Provider 上游 Credential 及 3 条 Endpoint Binding
   - 3 个私有直连子模型（A=`agg-fast`、B=`agg-slow-first`、C=`agg-slow-generation`）
   - 5 个私有手工聚合模型（对应 5 种路由策略）

**执行方式（容器 / 宿主机二选一）：**

```bash
# 方式 1：通过 Docker qa 容器执行（推荐，免宿主机 Python 依赖）
docker-compose --env-file .local --profile qa run --rm --entrypoint python3 qa init_platform_data.py

# 方式 2：宿主机直接运行 Python 脚本
python3 scripts/aggregate-fixtures/init_platform_data.py
```

常用参数：
- `--mock-only`：只初始化并验证本地 5 个 Mock 夹具，不访问 AGIOne。
- `--verify-existing`：只读核对现有夹具与 AGIOne 资源，不执行任何写入。
- `--action rollback --confirm-unused-fixtures`：停测后清理 5 个聚合 Mock 夹具（不影响内置模拟器与 AGIOne 资源）。

---

## 四、执行 5 个聚合模型策略测试并生成报告

使用独立测试脚本 [`scripts/aggregate-fixtures/run_aggregate_strategy_test.py`](scripts/aggregate-fixtures/run_aggregate_strategy_test.py) 针对已上架的 5 个聚合模型执行全量测试、与 AGIOne Provider 调用明细逐批对账并导出 Excel 报告：

| 策略编号 | 路由策略 | 平台聚合模型 ID | 验证口径 |
| --- | --- | --- | --- |
| `1` | 价格优先 | `<ns>-route-price` | 权重 `A=1 / B=4 / C=8`，验证低价 A 占比 > 50% 且 `A > B >= C` |
| `2` | 成功率优先 | `<ns>-route-success` | 启用 `--failure-contrast` 时注入单次可恢复 B 故障，验证故障转移成功且恢复后 B 命中低于健康均值 |
| `3` | 体验优先 | `<ns>-route-experience` | 启用 `--experience-contrast` 时先轮巡预热 `20/20/20`，再切换体验优先验证快模型 A 占主导 |
| `4` | 加权随机 | `<ns>-route-random` | 权重 `A=1 / B=4 / C=8`，验证统计命中方向 `C > B > A` |
| `5` | 轮巡 | `<ns>-route-round-robin` | 验证分布均衡且相邻请求基本不重复（兼容多实例游标偶发切换） |

**执行方式（容器 / 宿主机二选一）：**

```bash
# 方式 1：通过 Docker qa 容器执行完整 5 策略测试（含故障对照 + 体验均衡预热专项）
docker-compose --env-file .local --profile qa run --rm --entrypoint python3 qa \
  run_aggregate_strategy_test.py --allow-paid-inference --failure-contrast --experience-contrast

# 方式 2：宿主机直接运行 Python 脚本
python3 scripts/aggregate-fixtures/run_aggregate_strategy_test.py \
  --allow-paid-inference --failure-contrast --experience-contrast
```

常用参数：
- `--allow-paid-inference`：显式确认使用授权测试额度发起 Gateway 推理请求（必传）。
- `--samples <6..100>`：统一指定每个策略的主测样本数；未传时概率型策略（价格优先、加权随机）默认 `60`，其余策略（成功率优先、体验优先冒烟、轮巡）默认 `30`。
- `--failure-contrast` / `--experience-contrast`：启用成功率故障对照与体验均衡预热专项（需 `.local` 中 `AGIONE_ISOLATED_TEST=1`）。
- `--init-first`：测试前先自动执行一次数据与平台初始化，实现单命令串联。
- `--reports-dir <目录>`：自定义报告输出目录，默认 `reports/`。

---

## 五、查看测试结果与 Excel 报告

### 1. 终端结论概述
脚本执行结束后，终端会自动输出 **5 个策略的结论概述** 及 **详细报告存放路径**，示例：

```text
==================== 聚合策略测试结果概述 ====================
运行 ID: 20261221-093500-xxxxxxxx
- [PASS] 1. 价格优先 | 主测=30 | 命中 A/B/C=21/6/3 | 未确认=0 | Gateway 与 Provider 已对账，n=30。预期 A 占比大于 50%，且 A > B >= C。
- [PASS] 2. 成功率优先 | 主测=30 | 命中 A/B/C=15/4/11 | 未确认=0 | Gateway 与 Provider 已对账，n=30。隔离 Mock 已证实 B 发生一次故障；恢复后预期 B 命中低于健康候选均值。
- [PASS] 3. 体验优先 | 主测=24 | 命中 A/B/C=24/0/0 | 未确认=0 | 聚合 ID=...；预热 20/20/20，测量 24/0/0；未验证 XAPI 单实例亲和。
- [PASS] 4. 加权随机 | 主测=30 | 命中 A/B/C=3/8/19 | 未确认=0 | Gateway 与 Provider 已对账，n=30。预期 C > B > A；仅验证本轮样本的统计方向。
- [PASS] 5. 轮巡 | 主测=30 | 命中 A/B/C=10/10/10 | 未确认=0 | Gateway 与 Provider 已对账，n=30。预期整体分布均衡且相邻请求基本不重复（兼容多实例游标偶发切换）。
--------------------------------------------------------------
报告目录: /reports/20261221-093500-xxxxxxxx
宿主机报告目录: reports/20261221-093500-xxxxxxxx
宿主机 Excel: reports/20261221-093500-xxxxxxxx/report.xlsx
宿主机 JSON:  reports/20261221-093500-xxxxxxxx/report.json
==============================================================
```

### 2. 报告文件与退出码
- 默认生成路径：`reports/<run-id>/report.xlsx`（人类阅读与汇报）和 `reports/<run-id>/report.json`（机器核对），`reports/` 已加入 `.gitignore` 不会提交到 Git。
- Excel 包含 7 张工作表：**「策略总览」**、5 个独立策略明细页（每条请求的模型、命中子模型、HTTP、TTFT、总耗时、输出 token 与断言）以及 **「基础检查」**。
- 进程退出码：`0` = 已执行项全部通过、`1` = 存在策略或检查失败、`2` = 前置条件缺失或配置冲突阻塞。

---

## Model Mocker 接入说明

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

### OpenAI Chat Completions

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

### OpenAI Responses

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

### Anthropic Messages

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

### 图片生成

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

### 视频生成任务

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

### 语音合成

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

### 流式节奏与中断

每个模拟器可在页面中配置：

- 首 token 返回分布。
- 请求结束时间分布。
- 输出 token 数分布。
- 流式节奏模式：默认 `TOKEN_RATE`（按 token 速率模拟），另支持 `EVEN_DURATION`（按总耗时均摊）与 `FIXED_CHUNKS`（固定分片数，支持 0ms 零延迟突发多帧 SSE，用于网关静态耗时压测）。
- Chunk 间隔范围：默认 `80-250ms`（在 `FIXED_CHUNKS` 模式下表示目标分片数范围）。

命中错误分布时，模拟器会在首 token 前或流式输出中途主动中断，用于验证调用方的失败处理。

---

## AGIOne 网关静态耗时及占比独立测试套件

如需剥离大模型自身推理耗时，专项评估经过 AGIOne 网关后各协议、单模型与聚合模型的静态额外耗时（$\Delta\text{TTFT}$ / $\Delta\text{E2E}$ / 单帧增量 / 并发拐点）及耗时占比，请使用完全独立的 [`scripts/static-latency/`](scripts/static-latency/) 套件（独立 `92xxx` 编号段、独立命名空间 `gw-static` 与独立报告目录 `reports/static-latency/`，与原有聚合策略测试互不混用）。

完整使用说明见 [AGIOne 网关静态耗时及占比评估手册](docs/static-latency-benchmark.md)。
