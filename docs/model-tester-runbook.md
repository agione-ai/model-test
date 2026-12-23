# Model Tester 安装、造数与 AGIOne 聚合模型跑测手册

**执行顺序：** 部署 Model Tester → 初始化 Mock → 在 AGIOne 创建并上架测试模型 → 跑测 → 查 Excel 与平台调用记录。部署地址和网关配置放在本机 `.local`；定价和凭据放在 `.env`，资源主键由平台读回。操作限于授权的隔离测试实例和测试租户。

## 1. 安装部署 Model Tester

### 1.1 新服务器：只使用 Docker 和 Compose

从仓库源码或交付包的根目录运行。不需要安装 Java、Maven、Node、Python、SQLite CLI。需要 Docker Engine、`docker-compose` 1.29+ 和可访问的镜像仓库及构建依赖源；离线环境由交付方提前构建并分发镜像。仓库提供 [`scripts/compose.sh`](../scripts/compose.sh) 统一封装 Compose 调用（优先使用 `docker-compose` 并校验 ≥ 1.29，同时兼容未创建 `.env` 的场景）。应用和 `qa` 分别构建，QA 依赖固定于镜像中。若 Docker 没有 Buildx 且当前 Compose/Engine 仍提供传统构建器，可临时设置 `COMPOSE_BAKE=false DOCKER_BUILDKIT=0` 后执行相同构建命令。若环境已禁用两种构建器，则使用预构建镜像。

```bash
# 仅首次配置；已有文件不要覆盖
cp config-examples/local.env .local
cp .env.example .env
chmod 600 .local .env
mkdir -p reports
# 填好 .local / .env 后（使用预构建/已导入镜像时直接快速启动，无需重新 build）：
bash deploy.sh
docker-compose --env-file .local --profile qa run --rm qa run --mock-only

# 如需在当前主机直接从源码构建镜像后再启动：
# bash deploy.sh --build
# docker-compose --env-file .local --profile qa build qa
```

应用容器启动后由 Flyway 初始化数据库。QA 等待应用及管理接口就绪，再在共享的、容器专用的命名卷上运行迁移。库和自动生成的本地主密钥都保存在同一个命名卷；不要用 `docker-compose down -v` 停机。需要迁移历史数据库时，须单独备份并沿用原密钥。`benchmark.db`、主密钥和报告只保留在受控运行目录，不提交到 Git。

用 `.local` 保存非敏感坐标，用 [`.env`](../.env.example) 保存 AGIOne 凭据及八个模型的价格，不在两个文件中重复填写同一变量。先由执行报告的账号创建 `reports` 目录，以便直接读取容器生成的文件。只验证 Model Tester 时不需要 AGIOne 凭据；若尚未创建 `.env`，执行 `bash deploy.sh` 或 `bash scripts/compose.sh ...` 会自动以空文件占位，直接手敲 `docker-compose` 前则需确保 `.env` 与 `.local` 均已存在。

为提升部署速度，推荐在构建机或镜像仓库**预先打包** `model-tester` 和 `qa` 镜像，目标机部署时直接快速启动。`bash deploy.sh` 默认使用 `--no-build`，不触发重新编译（仅在显式执行 `bash deploy.sh --build` 时才在本地构建）。可通过 `.local` 中的 `MODEL_TESTER_APP_IMAGE` 和 `MODEL_TESTER_QA_IMAGE` 指定镜像名和标签：

- **镜像仓库分发**：在构建机执行 `docker-compose --env-file .local --profile qa build model-tester qa` 并 `docker push`；目标机配置对应镜像地址后直接执行 `bash deploy.sh`（若本机尚未拉取，会自动拉取镜像并启动）。
- **离线包分发**：在构建机构建后执行 `docker save "$MODEL_TESTER_APP_IMAGE" "$MODEL_TESTER_QA_IMAGE" | gzip > model-tester-images.tar.gz`，传到目标机后执行 `docker load -i model-tester-images.tar.gz`，再直接运行 `bash deploy.sh` 即可快速启动，无需再次 `build`。

管理界面默认 `http://127.0.0.1:8081/`。`.local` 可设置管理绑定和端口；回环地址访问无需令牌。跨机管理必须配置 `MODEL_TESTER_ADMIN_TOKEN`，并在请求中通过 `X-Model-Tester-Admin-Token` 传入；未配置令牌时，远程管理请求会被拒绝。如果要让远端 XAPI 调 Mock，配好专用地址、端口和经核实的 XAPI 来源白名单后启用推理代理（应用管理端口仍建议只绑定回环）：

```bash
# 已预构建或导入 qa 镜像时直接快速启动；本地源码首次构建需先执行 build qa
docker-compose --env-file .local --profile ingress up -d --no-build mock-ingress
```

`MODEL_TESTER_MOCK_ALLOWED_SOURCE` 默认放行私有内网与回环网段（`10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,127.0.0.0/8`），如需更严格隔离可收紧为推理代理实际观察到的 XAPI 源 IP 或授权 CIDR，仍不接受 `0.0.0.0/0` 全网开放；`MODEL_TESTER_MOCK_BIND_IP` 默认回环，跨机时填部署机可达的受控地址；`MODEL_TESTER_MOCK_BASE_URL` 填 XAPI 可达的地址（不带 `/mocker`）。推理代理只接收 5 个合成 Mock 路径，其他路径包括 `/api/mockers` 不对外提供。若已在环境上有等效的受限 Nginx 入口，可以复用，不要重复占用端口。未启动代理时也能跑 `--mock-only`。

### 1.2 验收应用

用 `docker-compose --env-file .local ps` 查看容器状态，再打开管理首页。`qa run --mock-only` 成功时应在宿主机 `reports/` 生成报告，记录 10 条 Mock JSON/SSE 检查。`deploy.sh` 默认只在**执行命令的主机**以 `--no-build` 快速启动已有镜像（仅传 `--build` 时才本机构建），不改其他实例或数据卷。

## 2. 初始化 Model Tester 的模型数据

### 2.1 执行顺序与回滚

1. **先启动应用。** Flyway 负责结构和内置数据；当前 `V1`–`V8` 执行完成后，干净实例有 14 个内置 Mock。
2. **再写入 5 个聚合夹具。** 使用 Compose 直接写共享卷，并发 10 条 JSON/SSE 校验请求：

```bash
docker-compose --env-file .local --profile qa run --rm qa apply
```

3. **验证数据库和运行接口。** 干净实例的首次运行应有 5 条 `CREATED`；重跑应有 5 条 `SKIPPED_EXISTING`。在内置及夹具都未额外定制时，管理页的 Mock 列表合计 **19 个**。如果有额外 Mock，不以总行数判断失败。

其他数据库操作通过同一个容器完成：`qa plan` 预览、`qa verify` 核对；只在已停测且确认没有上架模型引用夹具后执行 `qa rollback --confirm-unused-fixtures`。

脚本不创建数据库文件，不修改 Flyway 记录；同编号且配置相同逐项提示 `SKIPPED_EXISTING`，发现同编号但内容不一致时报告 `CONFLICT` 并回滚，不覆盖。`rollback` 仅删除内容完全匹配的 `91001`–`91005`，不删除内置数据、历史报告或 AGIOne 资源。出现冲突或需要升级旧库时，先对运行库做一致性备份，不要复制正在写入的 SQLite 主文件作在线备份。

### 2.2 内置 Mock 清单（Flyway）

具体调用路径和请求示例见 [Model Mocker 协议说明](../readme.md#model-mocker-接入说明)。

| Mock 编号 | 返回 `model` | 协议 |
|---|---|---|
| `0001` | `mocker-openai-chat` | OpenAI Chat Completions |
| `0002` | `mocker-openai-responses` | OpenAI Responses |
| `0003` | `mocker-anthropic-messages` | Anthropic Messages |
| `0004` | `doubao-seedream-5-0-260128` | Volc Seedream Image |
| `0005` | `doubao-seedream-4-5-251128` | Volc Seedream Image |
| `0006` | `wan2.7-image` | Ali Wan Image |
| `0007` | `wan2.7-image-pro` | Ali Wan Image |
| `0008` | `doubao-seedance-2-0-fast-260128` | Volc Seedance Video Task |
| `0009` | `doubao-seedance-2-0-260128` | Volc Seedance Video Task |
| `0010` | `wan2.7-i2v` | Ali Wan Image-to-Video Task |
| `0011` | `wan2.7-r2v` | Ali Wan Reference-to-Video Task |
| `0012` | `wan2.7-t2v` | Ali Wan Text-to-Video Task |
| `0013` | `wan2.7-videoedit` | Ali Wan Video Edit Task |
| `0014` | `speech-2.8-hd` | MiniMax Speech T2A HTTP |

### 2.3 聚合夹具清单（`db-migrate`）

均为 OpenAI Chat Completions，请求路径 `/mocker/{编号}/v1/chat/completions`。成功回包的输出 token 为 **96**；表中的时延是 Mock 配置，不是客户端测量值。

| Mock 编号 | 返回 `model` | 首内容 / 完成配置 | 用途 |
|---|---|---|---|
| `91001` | `agg-fast`（A） | `120 / 600 ms` | 快模型，体验对照 |
| `91002` | `agg-slow-first`（B） | `650 / 1,250 ms` | 慢首包；成功率试验会临时注入一次故障并恢复 |
| `91003` | `agg-slow-generation`（C） | `120 / 2,520 ms` | 慢生成，体验对照 |
| `91004` | `agg-first-failure` | `120 / 600 ms` | 非流式 `500`；SSE 首内容前中断 |
| `91005` | `agg-late-failure` | `120 / 600 ms` | 非流式 `500`；SSE 输出内容后中断 |

`91004`、`91005` 是独立的故障夹具，默认不加入基线聚合。SSE 中断可仍返回 HTTP `200`，需检查是否有首内容以及是否收到 `[DONE]`。

## 3. 初始化 AGIOne 元模型、模型源和发布模型

### 3.1 身份与接口约定

这一步使用 AGIOne 的现有管理接口，不写 Gnosis 数据库或 Redis。账号密码只用于首次登录并创建各自的 **System AK/SK**；业务操作用对应角色的 AK/SK 签名。建议创建短期 Personal Key；当前 HTTP 联调只适用于明确授权的内网，不将账号及密钥用于其他域名或对公网开放。

| 身份 | 用途 | 本地变量 |
|---|---|---|
| Operator System AK/SK | 创建元模型、模型源、Endpoint；必要时只审核本次测试模型 | `AGIONE_OPERATOR_API_KEY` / `AGIONE_OPERATOR_API_SECRET` |
| Provider System AK/SK | 创建上游 Credential 和 Binding；提交直连及聚合模型 | `AGIONE_PROVIDER_API_KEY` / `AGIONE_PROVIDER_API_SECRET` |
| Provider 租户的 Model API Key | 发实际的模型推理请求，不用于目录管理 | `AGIONE_MODEL_API_KEY` |
| Mock 上游测试凭据 | 填入 Provider 的 Credential，不是 System SK，也不是 Model API Key | `MODEL_TESTER_UPSTREAM_API_KEY` |

- 当前网关的路由前缀由页面配置核实。下节管理路径是**相对 XAPI 前缀**；此环境验证过的 XAPI 前缀为 `/hyperone/xapi`。UPMS 和金融服务使用各自的入口。首次登录后可通过 UPMS `POST /admin/secret/create` 签发 System Key：`type=0`、`keyType=PERSONAL`、短期 `expireTime`。Model API Key 使用金融服务 `POST /financial/api/finance/v1/model-api-keys`：`type=2`、`keyType=PERSONAL`。这两个路径在当前环境还要加 `/hyperone`；不将被签发的 SK 或推理 Key 放到命令行、仓库、日志或 Excel。
- 当前 Gateway 验签使用 `x-request-verify-type: HmacSHA256`，并发送 `x-request-access-key`、毫秒时间戳 `x-request-timestamp`、十六进制 `x-request-sign`。对于本手册的 JSON 请求，先将查询参数按键排序，逐项拼成 `key=value`，项之间不加分隔符；`POST`/`PUT` 的签名内容是**实际发送的 UTF-8 JSON 原文**再拼接这些查询项，`GET`/`DELETE` 只使用查询项。按 `HMAC-SHA256(SK, 大写HTTP方法 + 签名内容 + 毫秒时间戳 + AK + SK)` 生成十六进制签名，签名使用的 JSON 与发送的字节必须一致。`qa` 封装验签，先用双方签名请求核对 `/admin/user/info`，确认角色与租户再写入；`shost`、`static_route` 等路由头按目标环境配置，不盲用其他环境的值。
- 既检查 HTTP 状态，也检查 AGIOne 响应体的业务 `status`。创建后用稳定业务标识查询精确匹配，核对关系或归属再复用。超时后先读回再决定重试，不能仅因客户端超时重复创建。

### 3.2 按依赖顺序创建并读回

用第 4 节的 `qa provision` 只发布不调用，或用 `qa run --allow-paid-inference` 发布并跑测。首次配置 `AGIONE_XAPI_BASE_URL` 和 `MODEL_TESTER_MOCK_BASE_URL`；作者可通过 `AGIONE_MODEL_AUTHOR_UID`（或 `AGIONE_MODEL_AUTHOR_ID` 填写作者唯一标识 `authorUid`，置空时默认使用 `AGIONE_FIXTURE_NAMESPACE`）按 `GET /author/list` 精确查找并在缺失时通过 `POST /author/save` 自动创建，仍兼容直接填写已有作者的纯数字 ID。`.env` 必须有已授权且有效的 Operator/Provider System AK/SK；只有要发推理请求才需要 Model API Key。Docker 能完成工具运行，但不会代替平台登录签发凭据、审批或 License。未授权不自动审核；已有匹配待审修订会等待，超时给出阻塞，不重提。下表也可用于手动核对和接管异常。默认 `AGIONE_FIXTURE_NAMESPACE=model-tester`，两次重跑需保持一致。不同服务器的 Compose 卷不能共享 QA 锁，同一平台同一命名空间不要跨服务器并行初始化。


| 顺序 | 身份 / 实际接口 | 输入和验收 |
|---|---|---|
| 0. 模型作者（可选自动初始化） | Operator `GET /author/list` / `POST /author/save` | 未指定纯数字 `AGIONE_MODEL_AUTHOR_ID` 时，按 `AGIONE_MODEL_AUTHOR_UID`（或非数字 `AGIONE_MODEL_AUTHOR_ID`，均留空则取 `AGIONE_FIXTURE_NAMESPACE`）精确匹配 `authorUid`；不存在时以 `status=1` 自动创建并回读数字主键 `id`。 |
| 1. 元模型 | Operator `POST /meta-model/save` | 使用步骤 0 解析或指定的已启用作者 ID。`metaModelUid=model-tester-agg-chat-v1`、`displayName=Model Tester Aggregate Chat`、`series=Model Tester`、`type=1`、`subType=1`、`status=1`。输入/输出模态为 `text`，窗口 `32768`、最大输入 `8192`、最大输出 `4096`。协议 `openai/chat_completions`，`endpoint=/v1/chat/completions`。通过 `GET /meta-model/list` 搜索并精确匹配 UID 取得元模型主键，再查详情。 |
| 2. 模型源 | Operator `POST /model-source/save` | `code=model-tester-mocker`，多语言 `displayName` 形如 `{"en-US":{"name":"Model Tester Mocker"},"zh-CN":{"name":"Model Tester Mock"}}`。通过 `GET /model-source/list` 或详情核对 code 和主键。只创建来源本身，不附带旧样例中的泛用 Endpoint。 |
| 3. 固定 Endpoint | Operator `POST /model-source/endpoint/save` | 对 `91001`、`91002`、`91003` 分别提交 `modelSourceId`、多语言 `displayName`、`baseUrl=<受控 Mock 推理入口>/mocker/<编号>`、`has_placeholder=false`。`protocols` 填 `protocolId=openai/chat_completions`、`modality=text`、`endpoint=/v1/chat/completions`、`isConfigured=true`、`isAsync=false`。用 `GET /model-source/endpoint/list?modelSourceId=…` 回查三个 Endpoint。 |
| 4. 上游凭据和绑定 | Provider `POST /model-source/credentials` | `displayName=Model Tester Fixed Mock Credential`、`modelSourceId`、`type=0`、独立测试 `apiKey`、`bindings=[{"endpointId":"…"},…]`。固定地址的 Binding 不填 `workspace`。用 `GET /model-source/credentials/{id}` 按 Endpoint 读回每个 Binding ID 及启用状态。 |
| 5. 三个直连模型 | Provider `POST /v2/models/publish?submitForReview=true` | 使用下表平台 ID、`providerModelId`、元模型 ID、`modelSourceId`、`endpointId`、`credentialEndpointBindingId`；`apiBase` 与对应 Endpoint 的有效地址一致，协议路径不重复拼进 `apiBase`。使用同样的 LLM 能力配置，`agioneSourceType=0`、`isAsync=0`、`publishType=1`、`isPublic=0`、`isFree=1`（收费）、`billingRuleType=1`（TOKEN），`billConfig` 使用该直连模型的输入和输出单价。 |
| 6. 五个聚合模型 | Provider `POST /v2/models/saveOrExamineAggregate?submitForReview=true` | 沿用同一个元模型，使用同租户私有、收费 LLM 配置；`billConfig` 使用该聚合模型自己的输入和输出单价。`hybridModelConfig.routeStrategy` 按下表填写；三个 `subModelConfigs[].modelId` 用已生效的直连模型 **Models 根 ID**，不是 `platformModelId` 或版本 ID。三项 `enable=true`、`concurrencyLimit=100`、`successRate=80`、`maxModelLen=32768`。价格/随机的输入、输出权重分别取 A=`1/1`、B=`4/4`、C=`8/8`；其他三种策略统一 `1/1`。聚合不绑定直连 Endpoint。 |
| 7. 确认上架 | Provider `GET /v2/models/detail/{modelsId}` | 步骤 5 的三个模型全部生效后再做步骤 6。每个模型须同时为 `modelStatus=3`、`auditStatus=1`、`revisionRole=CURRENT`，回读实际策略编号。保存或提交 `200` 不是已上架。如果自动审核未完成，只能在明确授权后由 Operator 对本轮修订调用 `POST /v2/models/audit`；没有授权、权限或许可时停止，不扩大可见范围。 |

### 3.3 初始化资源清单

| 资源 | 基线清单 |
|---|---|
| 元模型 | `model-tester-agg-chat-v1` / `Model Tester Aggregate Chat` |
| 模型源 | `model-tester-mocker` / `Model Tester Mocker` |
| 三个实际使用的 Endpoint | `Model Tester 91001`、`Model Tester 91002`、`Model Tester 91003` |
| Provider 上游 Credential | `Model Tester Fixed Mock Credential`，对应上面 3 个启用的 Binding |

| 候选 | 单模型 `platformModelId` | `providerModelId` | Endpoint |
|---|---|---|---|
| A | `model-tester-91001` | `agg-fast` | `…/mocker/91001` |
| B | `model-tester-91002` | `agg-slow-first` | `…/mocker/91002` |
| C | `model-tester-91003` | `agg-slow-generation` | `…/mocker/91003` |

| 手工聚合 `platformModelId` | 策略 |
|---|---|
| `model-tester-route-price` | `1` 价格优先 |
| `model-tester-route-success` | `2` 成功率优先 |
| `model-tester-route-experience` | `3` 体验优先 |
| `model-tester-route-random` | `4` 加权随机 |
| `model-tester-route-round-robin` | `5` 轮巡 |

以上五个是 Provider 所属租户的**私有手工聚合**，从 Provider 的「我的模型」查，不从公共模型广场查。专项体验跑测还会新建 `model-tester-route-exp-warm-<run-tag>`；它不是基线初始化必需项，也不覆盖原体验聚合。当前环境读回的具体平台主键保存在 `.local`；新 Compose QA 不依赖这些 ID，而通过稳定业务标识重新查找。平台自动生成的默认聚合、历史泛用 Endpoint 和未发布为子模型的故障夹具，均不计入上表。

### 3.4 每个模型单独定价

把 [`.env.example`](../.env.example) 的 16 个 `AGIONE_PRICE_*_PER_MTOK` 值复制进本地 `.env`（保留现有密钥，不要覆盖整个文件）。每个模型分别设置 `_INPUT_PER_MTOK` 和 `_OUTPUT_PER_MTOK`。这里是**目标平台计价单位 / 每百万 token**；建议值只用于隔离测试，不是生产报价。

| `.env` 变量中的模型段 | 输入建议价 | 输出建议价 |
|---|---:|---:|
| `91001` | 0.10 | 0.20 |
| `91002` | 0.15 | 0.30 |
| `91003` | 0.25 | 0.45 |
| `PRICE` | 0.35 | 0.65 |
| `SUCCESS` | 0.40 | 0.75 |
| `EXPERIENCE` | 0.45 | 0.85 |
| `RANDOM` | 0.38 | 0.68 |
| `ROUND_ROBIN` | 0.39 | 0.69 |

例如 `AGIONE_PRICE_91001_INPUT_PER_MTOK=0.10`。全部价格必须是正数，最多 6 位小数；漏填或格式无效会在平台写入前停止。发布时写入 `token_billing.price_matrix[0].prices.input.unit_price` 和 `.output.unit_price`，不启用阶梯、缓存计费或原价对比。体验专项临时聚合沿用 `EXPERIENCE` 这组价格；切换路由策略不改价。

**计费单价不改变路由权重。** 同标识的既有免费模型、调价或额外计价规则都视为冲突，不自动改价，也不调用该模型。若要保留旧资源并测试收费模型，选择新的 `AGIONE_FIXTURE_NAMESPACE`，例如 `model-tester-paid`；确认测试租户余额、权限和测试范围后再发调用。`--verify-existing` 不写模型配置，但加了 `--allow-paid-inference` 后仍可能消耗测试额度。

## 4. 使用脚本测试

### 独立 Python 脚本入口（推荐，宿主机与容器通用）

项目已将「数据与平台资源初始化」和「5 个聚合模型策略测试 + Excel 报告生成」拆分为两个独立封装、带完整中文注释的 Python 脚本（默认读取根目录 `.env` 与 `.local`，默认输出报告至 `reports/<run-id>/`，并在终端打印 5 个策略结论概述与报告路径）：

```bash
# 1. 数据初始化（初始化 Model Tester 5 个夹具 + 自动在 AGIOne 平台创建/复用全部 15 个资源）
python3 scripts/aggregate-fixtures/init_platform_data.py
# 如仅初始化本地 Mock：python3 scripts/aggregate-fixtures/init_platform_data.py --mock-only

# 2. 单独执行 5 个聚合模型策略测试并生成 Excel 报告（默认输出到 reports/<run-id>/）
python3 scripts/aggregate-fixtures/run_aggregate_strategy_test.py --allow-paid-inference
# 在隔离环境（AGIONE_ISOLATED_TEST=1）执行含故障对照与体验预热的完整测试：
python3 scripts/aggregate-fixtures/run_aggregate_strategy_test.py --allow-paid-inference --failure-contrast --experience-contrast

# 如宿主机未安装 Python/xlsxwriter，也可直接通过 qa 容器运行上述两个脚本：
docker-compose --env-file .local --profile qa run --rm --entrypoint python3 qa init_platform_data.py
docker-compose --env-file .local --profile qa run --rm --entrypoint python3 qa run_aggregate_strategy_test.py --allow-paid-inference --failure-contrast --experience-contrast
```

### Docker-only 兼容入口

```bash
# 仅当本地修改 QA 源码且未使用预构建镜像时，先执行构建（docker-compose 1.29 不支持 run --build）
# docker-compose --env-file .local --profile qa build qa
# 只初始化、发布或复用模型，不发推理请求
docker-compose --env-file .local --profile qa run --rm qa provision
# 经实际 Gateway 跑测；确认授权及测试额度后显式允许收费调用
docker-compose --env-file .local --profile qa run --rm qa run --allow-paid-inference
# 不写 SQLite 或平台配置，复用已发布且价格一致的模型发推理请求
docker-compose --env-file .local --profile qa run --rm qa run --verify-existing --allow-paid-inference
# 只在 .local 设置 AGIONE_ISOLATED_TEST=1 的隔离环境执行完整对照
docker-compose --env-file .local --profile qa run --rm qa run --allow-paid-inference --failure-contrast --experience-contrast
```

- `qa run` 比对并复用 SQLite、元模型、模型源、Endpoint、绑定、直连及聚合配置。完全匹配输出 `SKIPPED_EXISTING` 和 ID；同标识但配置不等输出 `CONFLICT` 并列出字段。只阻塞依赖该资源的步骤；命令不会更新存量、补发相同待审对象或覆盖冲突。匹配的上游 Credential 复用启用、归属和有效地址，不读取或比较密钥明文；本夹具是 `ANY` 认证。超时后重跑，先回查再处理。初始化全量重跑不会创建新基线模型。
- 默认执行五种策略的 Gateway 调用；成功率只有健康请求，没有启用故障对照时该策略断言标记 `NOT_RUN`。要实际验证成功率差异，用 `--failure-contrast` 串行注入单次 B 故障并恢复。体验基线默认只做现有聚合的冒烟；`--experience-contrast` 改为均衡预热后再切换体验优先进行主测断言。体验专项每轮创建新的实验聚合，这是用途明确的例外，不修改五个基线模型。
- 故障对照仅在隔离实例且没有其他流量时可信；如果任务被强制终止留下恢复标记，确认无其他任务后运行 `docker-compose --env-file .local --profile qa run --rm qa recover`，脚本按原夹具配置比对并恢复，不强改第三方设置。启用跨机代理后，应同时防止其他测试任务直接写这批夹具。
- Excel 与 JSON 默认输出到宿主机 `reports/<run-id>/`（容器内通过 `./reports:/reports` 挂载），包括配置冲突、前置缺失和部分失败的报告（镜像构建或容器启动之前的故障只能看 Compose 输出），脚本结束时会在终端打印 5 个策略的结论概述及详细报告路径。出口 `0` 表示已执行项无失败或阻塞，仍需检查 `NOT_RUN`；`1` 表示失败，`2` 表示阻塞或配置冲突。

## 5. 查看测试结果

1. **Excel**：每轮生成 `reports/<run-id>/report.xlsx` 和同目录 `report.json`，终端输出 5 个策略结论概述及报告路径。任选一个工作簿，第一张「策略总览」显示 5 种策略的结论、主测请求数、A/B/C 命中、失败或未确认数和覆盖说明。点击策略名跳到对应工作表查看实际请求模型、命中子模型、HTTP、首内容时延、总耗时、输出 token 和断言。预热和故障注入列为辅助样本，不混入主测计数。「基础检查」记录部署验收、Mock 造数、发布价格、复用与冲突。即使没有发出请求，也能看到阻塞或未执行，不把 0 次调用当作通过。JSON 用于机器核对。
2. **Model Tester**：在管理界面查看 Mock 列表和模拟器监控；`--mock-only` 通过只说明夹具及协议响应正常，不代表 AGIOne 聚合策略通过。
3. **AGIOne**：用 Provider 查「我的模型」确认当前修订；通过 `GET /model-observation/provider/calls` 按 `requestedModelId` 和整点时间范围看 `requestedPlatformModelId`、`actualPlatformModelId`、`resultStatus`、`ttftMs`、`e2eMs`、`generationThroughput`。聚合报告以 Gateway 和 Provider 调用明细对账为准；有内部换线时还需区分初选、上游实际尝试和最终成功子模型，不能只看客户端 `200`。公开调用明细不提供 XAPI 实例 ID，无法确认单实例亲和时单独记为未验。
4. **历史基线**：当前联调已完成价格、成功率对照、体验优先均衡预热、加权随机、轮巡五项策略验证；当前实测工作簿索引见 `.local` 的 `*_REPORT` 变量。

通用脚本退出码 `0`=通过、`1`=失败、`2`=前置阻塞。是否覆盖全部策略还要查看「策略总览」的 `NOT_RUN` 项，例如只发健康请求不能验证成功率偏好。所有报告应脱敏、留在受控本地目录。
