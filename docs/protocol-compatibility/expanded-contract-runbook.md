# 场景 3：P0–P2 增量兼容性回归

本套件补测现有三协议隔离 Mock 路由，不读取或发送真实用户数据。思考模式、`prompt_cache_key`、`store` 和 T079 不纳入本套件。先部署启用了专用夹具的 Model Tester，沿用已发布的 `gw-tool-contract` 私有直连、专用 Mock 凭据和原测试租户。origin 必须与既有模型当前修订回读一致。

## 执行与对账

```bash
# 已有发布模型回读 + 直连 Mock / 经网关对照，不写 AGIOne 配置。
start=$(date -u +%Y-%m-%dT%H:%M:%SZ)
python3 scripts/static-latency/run_expanded_contract.py --mock-base-url http://PRIVATE_IP:APP_PORT \
  --run --report reports/tool-contract/expanded-unique/client.jsonl
# 只采集本套件白名单日志；报告按 nonce、场景、夹具编号过滤。
docker logs --since "$start" MODEL_TESTER_CONTAINER 2>&1 | grep ' EXPANDED_FIXTURE_EVIDENCE ' \
  > reports/tool-contract/expanded-unique/mock-evidence.log
python3 scripts/static-latency/render_expanded_contract_report.py \
  reports/tool-contract/expanded-unique/client.jsonl reports/tool-contract/expanded-unique/mock-evidence.log \
  --html reports/tool-contract/expanded-unique/report.html --json reports/tool-contract/expanded-unique/report.json
```

- **P0 · 配置回读**：可另加 `--submit-publication`，要求 `AGIONE_ISOLATED_TEST=1`。只在缺失时提交 `gw-scene3-config-{chat,responses,messages}` 三个独立变体，不覆盖已有配置；脚本不审核，最终状态由平台决定。POST 不确定时先只读回查，不直接重发。待审标阻塞。发布后先对照 `CURRENT`、审核状态、修订号、协议 `inputConfig` 和目标绑定，再发「不传不隐式注入、条件开启并映射、条件关闭不映射」三条请求。v2 发布 DTO 不接收旧版模型运行时默认值的 `config`；默认值配置的完整链路单列阻塞，不用省略对照代替。尚未验证草稿隔离和重新发布修订。
- **P0 · 参数定位**：`top_p` 缺省、正确数值、错误类型、越界；Chat `stop`、`logprobs`/`top_logprobs`、`stream_options.include_usage` 和流组合；Responses `top_logprobs`/`include`；Messages 两版本 `stop_sequences` 和旧版 `top_k`。新版不把旧采样字段当成模型正例。Mock 只证明传输和合成拒绝：普通采样、真实用量、logprobs 生成质量不能由它证明。
- **P1 · 工具与续接**：三协议 JSON/SSE 同轮双工具，使用实际响应 ID 做倒序、重复和部分回填，并校验流的终止事件；工具从不真正执行。Responses 另测 `conversation`/`previous_response_id` 互斥请求。托管工具、后台任务、会话资源管理仍须独立验收。
- **P1 · 内容**：三协议嵌套 Schema 正向 SSE 拼接、错误 Schema、合成图像 URL、内联小文件，以及 Chat 固定 WAV。URL 使用 `.invalid`，只验证传输，不由 Mock 下载；不证明真实模型能解码或理解媒体。截断、拒答及真实模型行为尚未验证。
- **P2 · 版本与路线**：固定 Messages 两个版本，保留版本差异的用例。真实 Beta/权限、聚合和跨协议转换需要有独立可用路线，均不从当前隔离直连结果推断；响应限流额度头的对客规则未冻结。

报告将模型未发布、前置调用失败标作阻塞；没有能关联 Mock 收包的请求标为未验证，不直接推断为网关过滤或上游拒绝。预期负例只有当上游实收字段、拒绝路径和客户端结果都满足用例断言时，才计为通过。
