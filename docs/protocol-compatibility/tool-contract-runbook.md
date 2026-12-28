# 场景 1 专项：三协议工具夹具运行手册

方案 B 扩展 Model Tester，使用专用 `93001`（Chat）、`93002`（Responses）、`93003`（Messages）与 AGIOne 私有命名空间 `gw-tool-contract`。只有在显式开启、编号和协议匹配、通过 Mock 专用上游凭据后，才处理夹具请求。既有 92xxx 不进入夹具或采集逻辑。

1. 先构建并在获准的测试环境使用 `deploy.sh` 部署，给服务环境传入 `MODEL_TESTER_TOOL_FIXTURE_ENABLED=true`。回归结束后可以关闭开关重新部署；开关默认关闭。检查是否有旧的同编号资源；遇到不一致，停止而不是覆盖。
2. 使用独立的高熵 `MODEL_TESTER_TOOL_FIXTURE_UPSTREAM_KEY`（由本机安全配置注入，不放命令参数、报告或提交中）。确认 AGIOne 可访问 **Model Tester 应用**的受控内网入口，旧的窄版 Chat 代理不能接收这三个路由。下方地址仅为占位符，按实际环境填写。
3. 发布和推理分开授权。`--apply` 只创建缺失资源并提交审核，不自动审核；已存在的资源必须匹配。`--run` 仅在三条已发布并通过回读的情况下发出少量推理，可能消耗隔离测试额度。

```bash
python3 scripts/static-latency/run_tool_contract.py --mock-base-url http://PRIVATE_IP:APP_PORT --apply
python3 scripts/static-latency/run_tool_contract.py --mock-base-url http://PRIVATE_IP:APP_PORT \
  --run --report reports/tool-contract/run-unique.json
# 在部署项目目录使用实际容器，限制日志时间窗；格式化后的输出只含本轮 nonce。
docker logs --since 10m MODEL_TESTER_CONTAINER 2>&1 | \
  python3 scripts/static-latency/compare_tool_contract_evidence.py reports/tool-contract/run-unique.json
```

每个协议验证一次强制合成工具调用、一条正确回填、一条错误 ID 以及一条错误结果；Messages 的两个请求版本分开记录。回填匹配合成 nonce、上轮调用 ID、入参和结果，**不会实际执行工具**。Responses 使用显式回填调用与结果的无状态模式，不声称验证 `previous_response_id` 或后台任务。当前脚本覆盖 JSON 两轮，不将现有 SSE 冒烟结果冒充 SSE 回填。本地 Mock 回归也不替代 AGIOne 验证。

日志只记录固定 JSON 字段和明确可识别的合成字符串；其余字符串以 `[redacted]` 替代，未列字段只累计数量。不会采集普通夹具、原始请求体或认证头；Messages 只记录 `anthropic-version`。参数比较区分缺失、`null`、`false` 和 `0`；上游模型名的预期映射单列。没有唯一匹配日志时记为 `missing_or_ambiguous`，不判参数被网关删除。报告和日志按照测试环境的保留策略清理。

## 错误类型对照与 Responses SSE

- 合成提示词使用 `tool-fixture:<nonce>` 时，保留 `invalid_tool_result` 旧错误。`tool-fixture-typed:<nonce>` 改用 `invalid_request_error`（OpenAI 的 `code` 为 `invalid_value`），不提供 `param`；`tool-fixture-parameter:<nonce>` 在相同错误上附加具体回填参数路径。Messages 的 `param` 仅为实验扩展，不属于 Anthropic 的标准错误字段。
- 对照应使用同一合成 nonce、同一错误回填，并分别记录直连 Mock 和经 AGIOne 的 HTTP 状态、错误码、公开参数。错误回填在 SSE 握手前拒绝时，应记录实际 JSON 错误，不能假设响应已进入 SSE。
- Responses 专用夹具开启 `stream: true` 后，按 `sequence_number` 校验顺序，使用 `output_index` 和 item ID 核对调用及文本的 `response.output_item.done`、文本的 `response.content_part.done`，并与 `response.completed` 最终内容对账。结果回填轮不应再出现工具调用。旧压测编号不改变事件数量或格式。

## 四类扩展功能（受控 Mock 阶段）

复用已核对的 `gw-tool-contract` 三条私有直连路由，不改模型元数据。执行前只读核对当前修订、直连模式、上游模型和 Mock origin；使用 `--run` 才发请求。

```bash
python3 scripts/static-latency/run_feature_contract.py --mock-base-url http://PRIVATE_IP:APP_PORT \
  --run --report reports/tool-contract/feature-unique.json
docker logs --since 10m MODEL_TESTER_CONTAINER 2>&1 | \
  python3 scripts/static-latency/compare_feature_contract_evidence.py reports/tool-contract/feature-unique.json
```

| 场景 | Mock 验收与限制 |
|---|---|
| 结构化输出 | 三协议分别核对请求中的 JSON Schema、返回符合固定 Schema 的合成 JSON；以更改 Schema 的反例验证确实读取配置。不是验证真实模型约束生成。 |
| 多模态 | 三协议分别传内联 1×1 PNG，对比 MIME 与解码后 SHA-256；反例改变声明的 MIME。日志不存图片原文。不表示图片理解、图像生成、音视频或文档输入已测试。 |
| 续接 | Responses 分开测 `previous_response_id` 和已预设格式的合成 `conversation` ID：后续请求不携带历史，使用已存状态恢复标记，未知 ID 不得通过。不覆盖真实 `/conversations` 管理端点、跨实例或进程重启。Chat/Messages 只测客户端重发历史。 |
| 缓存 | 同前缀首轮、重复、改前缀，对照模拟缓存用量；OpenAI 测 `prompt_cache_key`，Messages 测 system 文本块上的 `cache_control: ephemeral`。不证明供应商真实缓存命中、最小长度、TTL 或计费。 |

合成续接状态与缓存键仅写进单实例内存，各自上限 256，5 分钟后过期。`FEATURE_FIXTURE_EVIDENCE` 只记录合成 nonce、判定及特征摘要，不记录 payload、图片原文、任意前缀文本或鉴权头。缺失或无法唯一匹配的上游日志单独记，不当作字段被删除。

## OpenAI 缓存键默认透传与协议配置对照

产品验收规则：**未配置专门协议参数时也应先把调用者显式提供的有效 `prompt_cache_key` 原样送到上游。只有同一次请求确认上游已收到原值、又明确拒绝该字段，才进入协议配置适配。** 适配不等于一律加同名声明，也不能仅凭客户端的 502 或“缺少键”建议配置。

```bash
python3 scripts/static-latency/run_feature_contract.py --mock-base-url http://PRIVATE_IP:APP_PORT \
  --cache-policy-only --run --report reports/tool-contract/cache-policy-unique.json
docker logs --since 10m MODEL_TESTER_CONTAINER 2>&1 | \
  python3 scripts/static-latency/compare_feature_contract_evidence.py reports/tool-contract/cache-policy-unique.json
```

- 默认组使用不含 `prompt_cache_key` 声明的两条 OpenAI 私有路由；已有声明的 `-cache` 两条路由必须复用同一 Mock Endpoint 和凭据绑定。脚本只读回查，不自动配置、发布或切换路由。
- 对每种协议，两组都跑冷请求、原样重复、换前缀、换键；逐项对比 Mock 入口的缓存键与前缀摘要。缺键是 `key_missing_at_upstream`，不是“上游不接受”或成功的阴性对照。值不可观测、值被改写和明确拒绝分别记录；只看 HTTP 不判定透传。
- 声明组另有一条**合成上游拒绝**用例：Mock 先确认该键与前缀到达，再单独拒绝该缓存键，作为“何时进入协议配置适配”的证据判定对照，不代表真实厂商拒绝，也不触发配置写入。`configured_reference_pass` 不覆盖默认组的失败。
- 本节替代旧 A/B 报告对“未声明组 502 符合预期”的判定；旧记录仍保留当时实测 HTTP 与收包事实，不覆盖原证据。真实缓存命中仍须另行验证。

## 双向 Header 契约与历史全量回归

当前[场景 1 接口完整档](interface-contract-runbook.md)使用 `run_interface_contract.sh --profile full`；本节保留旧套件命令，便于按历史口径复现。

在 Model Tester 部署主机上运行，复用已发布的 `gw-tool-contract` 私有 Mock 路由与现有缓存声明组。`MOCK_ORIGIN` 须使用**模型当前发布修订回读到的 origin**，不一定等于 `.local` 中静态压测的 Mock 入口。预先加载专用 Mock 上游密钥和 AGIOne 测试身份配置；不要把密钥写进命令行或报告。

```bash
# 单独跑 Header 契约：三协议、Messages 两版本；直连/经网关各 28 次。
python3 scripts/static-latency/run_header_contract.py --mock-base-url http://PRIVATE_IP:APP_PORT \
  --run --report reports/tool-contract/headers-unique.json

# 跑历史全量套件。末尾参数必须是不存在的新目录；不自动创建或改写 AGIOne 路由。
bash scripts/static-latency/run_protocol_contract_full.sh --run http://PRIVATE_IP:APP_PORT \
  MODEL_TESTER_CONTAINER reports/tool-contract/regression-unique
```

- 请求方向：`Content-Type` 按媒体类型判断，`Accept`、Messages 的 `anthropic-version` / `anthropic-beta` 和合成自定义头按值核对；平台保留头应剥离。Mock 只记录收到预配置上游凭据与否、是否附带其他凭据的布尔值。任意头值和认证值不会被回显。
- 响应方向：覆盖 JSON/SSE 正例、握手前拒绝、429 和 503；检查媒体类型、网关生成的请求 ID、流式防缓存、`Retry-After` 与 `x-should-retry`。非 SSE 的 `Cache-Control` 和按协议选取的上游限流额度头仅观测，未冻结为客户访问契约。请求 ID 验证网关生成与可关联性，不等同于对照内部调用记录。
- SSE 握手前拒绝分三组独立判定：无法归因的 400 → `502 model_unavailable`，不复制上游 `x-should-retry`；可明确归因的参数错误 → `400 provider_invalid_request`，OpenAI 核对 `param`，Messages 核对安全错误说明；合成额度耗尽 → 429，Mock 不发送 `x-should-retry`，由网关生成 `false`，并不转发该分支的 `Retry-After`。普通临时 429 仍需保留有效的 `Retry-After`。
- 全量阶段使用版本化的合成参数和 SSE 请求模板，重新生成 nonce 并从当轮调用验证后回填。错误映射与透传独立判定；非 Chat 上追加的 `[DONE]` 单列观测，不当成带序号的 Responses 事件。历史用例的旧结果不会进入报告。
- `report.html` / `report.json` 按用例展示判定及关联请求 ID、nonce、异常字段和证据。退出非零包括未通过、阻塞或证据不足，报告仍会生成。真实模型专项不属于这轮隔离 Mock 回归；T079 暂挂，`store` 不参与比较，`null` 保留独立观察，不调整网关策略。

### 单独复测 `tool_choice` 枚举并更新旧报告

这 24 条只对比直连和经网关的枚举实际取值。允许观察 `/tool_choice`、`/tool_choice/type` 的 `auto`、`none`、`required`、`any`，不开放其他路径的日志。夹具仍只接受强制指定合成工具，400 负例通过不等于真实模型支持该模式。

```bash
mkdir reports/tool-contract/choice-retest-unique
start=$(date -u +%Y-%m-%dT%H:%M:%SZ)
python3 scripts/static-latency/run_tool_contract_replay.py --mock-base-url http://PRIVATE_IP:APP_PORT \
  --suite tool-choice-modes --run --report reports/tool-contract/choice-retest-unique/replay.jsonl
docker logs --since "$start" MODEL_TESTER_CONTAINER 2>&1 | grep ' TOOL_FIXTURE_EVIDENCE ' \
  > reports/tool-contract/choice-retest-unique/mock-evidence.log
python3 scripts/static-latency/render_protocol_contract_report.py ORIGINAL_REPORT_DIR \
  --parameter-retest reports/tool-contract/choice-retest-unique \
  --html reports/tool-contract/choice-retest-unique/report.html \
  --json reports/tool-contract/choice-retest-unique/report.json
```

更新报告时，24 条复测记录必须与旧报告中的未验证记录逐条匹配；Header 及其他套件保留旧证据，不重测也不覆盖。取证没有唯一匹配的请求仍标记为未验证。

P0–P2 扩展能力与隔离配置变体见 [增量兼容性回归手册](expanded-contract-runbook.md)。该套件独立出报告，不改变历史全量口径。
