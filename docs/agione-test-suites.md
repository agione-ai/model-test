# AGIOne 三类测试场景总览

当前 Model Tester 提供三类测试。它们都可以通过脚本执行，但验证目标、数据夹具、判定标准和自动化程度不同。**路由命中正确不代表网关开销合格，HTTP 200 也不代表参数原样透传。**

| 场景 | 要回答的问题 | 测试夹具 | 执行与报告现状 |
|---|---|---|---|
| 1. AGIOne 网关平台参数兼容性测试 | 客户端请求到达上游时哪些字段保留、改写或缺失？成功与失败是否符合协议？ | `93001`–`93003`，命名空间 `gw-tool-contract` | 同协议直连/网关核心用例与可选能力对照，生成 HTML 与逐项证据。 |
| 2. AGIOne 网关平台聚合模型测试 | 请求是否按照指定策略命中正确的子模型？故障发生后是否按预期转移或恢复？ | `91001`–`91005`，独立聚合测试命名空间 | 有初始化、完整五策略执行和自动 Excel/JSON 报告，可串联。 |
| 3. AGIOne 网关平台耗时压测 | 同样的 Mock 请求走网关后，首包、总耗时和流式帧间隔增加多少？并发上升后尾延迟和吞吐如何变化？ | `92xxx`，默认命名空间 `gw-static` | 有初始化、直连/网关压测、三方观测对账和自动 HTML/Excel/JSON 报告，可串联。 |

## 1. AGIOne 网关平台参数兼容性测试

- **验收主线**：OpenAI Chat Completions、OpenAI Responses、Anthropic Messages；对照同一 Mock 的直连与网关请求体、响应体和双向 Header，覆盖 JSON/SSE、错误定位与截断终态。
- **按使用选测**：工具调用与回填、思考模式、结构化输出、内联 PNG。未选择的能力，以及发布审核、缓存专项、真实权限、后台资源、聚合和跨协议转换，不计入本次接口验收。
- **档位和入口**：[一键接口对照](../scripts/static-latency/run_interface_contract.sh)默认执行核心档；`--profile full` 补齐旧参数、错误和内容边界，在 HTML 中合并分栏显示，并生成逐条覆盖映射。详见[运行手册](protocol-compatibility/interface-contract-runbook.md)及[历史专项](protocol-compatibility/tool-contract-runbook.md)。

**产物**：`reports/tool-contract/<run-id>/report.html` 和 `report.json`。按直连与网关逐用例配对，保留请求 ID 或 nonce；Mock 结果不代替真实模型认证。

## 2. AGIOne 网关平台聚合模型测试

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

## 3. AGIOne 网关平台耗时压测

- **覆盖**：固定延时 Mock，直连与经网关对照；覆盖非流式、SSE、长短报文、帧数、并发阶梯。`quick/core/full` 按各自配置运行，三者覆盖范围不同。
- **判定**：分别看首包/首内容耗时、端到端耗时、流式帧间隔、P50/P99、吞吐及成功率；对照客户端、Mock `Server-Timing` 和 AGIOne 调用观测。直连与网关的差值包含路径差异，扣除 RTT 是估算，不等于实测网关纯 CPU 耗时，也不等于真实模型速度。
- **入口**：[初始化](../scripts/static-latency/init_static_models.py) · [压测](../scripts/static-latency/run_static_latency_test.py) · [运行手册](static-latency-benchmark.md)。

```bash
# 已有夹具：执行 core 档位。首次在获准环境运行可追加 --init-first。
python3 scripts/static-latency/run_static_latency_test.py \
  --allow-paid-inference --profile core --samples 50 --fixed-samples 10 --concurrency 1,10,30
```

**产物**：`reports/static-latency/<run-id>/report.html`、`report.xlsx` 和 `report.json`；包括各并发档位、直连与网关对比、耗时分位数和对账信息。

## 使用时的通用边界

1. 在获准的隔离环境准备 `.env`、`.local` 和测试额度。先回读目标资源，再按需初始化或做变更；发布、推理和故障注入按各脚本的明确开关执行。
2. 三类测试不共用夹具编号。若需要对比性能，避免与路由故障注入或其他高并发用例同时执行，以免污染结果。
3. 区分通过、失败、阻塞、未验证及预期负例；报告或脚本退出不能替代按用例检查证据。
