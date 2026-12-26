# AGIOne 三类测试场景总览

当前 Model Tester 提供三类测试。它们都可以通过脚本执行，但验证目标、数据夹具、判定标准和自动化程度不同。**路由命中正确不代表网关开销合格，HTTP 200 也不代表参数原样透传。**

| 场景 | 要回答的问题 | 测试夹具 | 执行与报告现状 |
|---|---|---|---|
| 1. 聚合模型测试 | 请求是否按照指定策略命中正确的子模型？故障发生后是否按预期转移或恢复？ | `91001`–`91005`，独立聚合测试命名空间 | 有初始化、完整五策略执行和自动 Excel/JSON 报告，可串联。 |
| 2. AGIOne 网关平台耗时压测 | 同样的 Mock 请求走网关后，首包、总耗时和流式帧间隔增加多少？并发上升后尾延迟和吞吐如何变化？ | `92xxx`，默认命名空间 `gw-static` | 有初始化、直连/网关压测、三方观测对账和自动 HTML/Excel/JSON 报告，可串联。 |
| 3. AGIOne 网关平台参数兼容性测试 | 客户端请求到达上游时哪些字段保留、改写或缺失？成功与失败是否符合协议？ | `93001`–`93003`，命名空间 `gw-tool-contract`；缓存声明组单独保留 | 有基础路由初始化、双向 Header、参数、JSON/SSE 工具、四类功能、缓存对照和全量 HTML 汇总。 |

## 1. 聚合模型测试

- **覆盖**：价格优先、成功率优先、体验优先、加权随机、轮巡。成功率故障对照和体验优先预热是显式专项，不把普通冒烟当作专项通过。
- **判定**：结合策略规则判断实际命中分布、次序或故障转移；对照网关结果与 AGIOne Provider 调用记录中的实际子模型。不是只统计 HTTP 成功率。
- **入口**：[初始化](../scripts/aggregate-fixtures/init_platform_data.py) · [跑测](../scripts/aggregate-fixtures/run_aggregate_strategy_test.py) · [运行手册](model-tester-runbook.md)。

```bash
# 已有夹具：默认只读核对，不主动改写已有平台资源。
python3 scripts/aggregate-fixtures/run_aggregate_strategy_test.py --allow-paid-inference

# 经授权的新隔离环境：初始化、五策略与两个专项一次执行。
# 故障/预热专项需要 AGIONE_ISOLATED_TEST=1。
python3 scripts/aggregate-fixtures/run_aggregate_strategy_test.py \
  --init-first --allow-paid-inference --failure-contrast --experience-contrast
```

**产物**：`reports/<run-id>/report.xlsx` 和 `report.json`；包括策略结论、样本数、命中子模型、调用对账与失败记录。

## 2. AGIOne 网关平台耗时压测

- **覆盖**：固定延时 Mock，直连与经网关对照；覆盖非流式、SSE、长短报文、帧数、并发阶梯。`quick/core/full` 按各自配置运行，三者覆盖范围不同。
- **判定**：分别看首包/首内容耗时、端到端耗时、流式帧间隔、P50/P99、吞吐及成功率；对照客户端、Mock `Server-Timing` 和 AGIOne 调用观测。直连与网关的差值包含路径差异，扣除 RTT 是估算，不等于实测网关纯 CPU 耗时，也不等于真实模型速度。
- **入口**：[初始化](../scripts/static-latency/init_static_models.py) · [压测](../scripts/static-latency/run_static_latency_test.py) · [运行手册](static-latency-benchmark.md)。

```bash
# 已有夹具：执行 core 档位。首次在获准环境运行可追加 --init-first。
python3 scripts/static-latency/run_static_latency_test.py \
  --allow-paid-inference --profile core --samples 50 --fixed-samples 10 --concurrency 1,10,30
```

**产物**：`reports/static-latency/<run-id>/report.html`、`report.xlsx` 和 `report.json`；包括各并发档位、直连与网关对比、耗时分位数和对账信息。

## 3. AGIOne 网关平台参数兼容性测试

- **覆盖**：OpenAI Chat Completions、OpenAI Responses、Anthropic Messages。验证已纳入用例的请求/响应 Header、参数值、缺失与显式 `null`、JSON/SSE 工具调用及结果回填、错误映射、结构化输出、图片输入、状态续接和缓存。全量入口只执行隔离 Mock；真实模型专项须独立跑。
- **判定**：分别记录客户端请求、Mock/上游实际入参、对客响应及行为断言。`prompt_cache_key` 的口径是**默认透传**：确认上游收到原值并明确拒绝后才考虑协议配置；上游没收到键属于透传失败。Mock 的缓存、状态和输出行为不能当成真实供应商能力。按请求 ID 关联；缺少 ID 时注明 nonce 或报告位置，缺证据标记为未验证。
- **入口**：[场景 3 全量回归](../scripts/static-latency/run_protocol_contract_full.sh) · [Header 专项](../scripts/static-latency/run_header_contract.py) · [初始化与 JSON 工具测试](../scripts/static-latency/run_tool_contract.py) · [四类功能与缓存策略测试](../scripts/static-latency/run_feature_contract.py) · [运行手册](protocol-compatibility/tool-contract-runbook.md)。

```bash
# 获准后创建或复用三个基础隔离直连并提交审核；不自动审核。
python3 scripts/static-latency/run_tool_contract.py --mock-base-url http://PRIVATE_IP:APP_PORT --apply

# 路由生效后，分别执行所需套件；报告路径必须是新文件。
python3 scripts/static-latency/run_tool_contract.py --mock-base-url http://PRIVATE_IP:APP_PORT \
  --run --report reports/tool-contract/tools-unique.json
python3 scripts/static-latency/run_feature_contract.py --mock-base-url http://PRIVATE_IP:APP_PORT \
  --run --report reports/tool-contract/features-unique.json
python3 scripts/static-latency/run_feature_contract.py --mock-base-url http://PRIVATE_IP:APP_PORT \
  --cache-policy-only --run --report reports/tool-contract/cache-policy-unique.json
```

**产物和限制**：`reports/tool-contract/` 下生成请求结果 JSON；用 [工具对账](../scripts/static-latency/compare_tool_contract_evidence.py) 和 [功能对账](../scripts/static-latency/compare_feature_contract_evidence.py) 关联脱敏日志。初始化只负责三个基础路由，**缓存 A/B 的两条声明组路由须事先发布**。使用全量入口时，另生成 `report.html` 和 `report.json`，按请求 ID 或 nonce 回查异常。真实路由须另行核对权限、协议、能力、预算与缓存前缀长度。

## 使用时的通用边界

1. 在获准的隔离环境准备 `.env`、`.local` 和测试额度。先回读目标资源，再按需初始化或做变更；发布、推理和故障注入按各脚本的明确开关执行。
2. 三类测试不共用夹具编号。若需要对比性能，避免与路由故障注入或其他高并发用例同时执行，以免污染结果。
3. 区分通过、失败、阻塞、未验证及预期负例；报告或脚本退出不能替代按用例检查证据。
