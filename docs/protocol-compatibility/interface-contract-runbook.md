# 场景 1：同协议接口兼容性验收

只回答一个问题：同一个上游、同一个协议，经过 AGIOne 后，客户端看到的请求体处理、响应体与 Header 是否有额外变化。复用已发布的私有 `gw-tool-contract-*` 隔离直连模型。思考模式选测使用已发布并回读为 `supportReasoning=1` 的 `gw-scene3-reason-*` 对照路线。脚本不发布或改写模型，不使用真实付费模型。

场景编号只用于文档和新报告展示；既有 `gw-scene3-*` 路由标识与历史报告不改名。

## 运行

在 Model Tester 部署主机加载测试身份与专用上游凭据，确保同一 Mock 可由该主机直连。同一套用例分别发送给直连 Mock 和 AGIOne，报告按协议、版本和用例配对；入参和回复的运行 nonce 可以各自不同。默认核心档未附带 `--capability` 时只跑必测用例；完整档自动启用全部四项接口选测能力。

```bash
# 仅核心：请求体、JSON/SSE 响应、错误/截断、双向 Header。
bash scripts/static-latency/run_interface_contract.sh --run http://PRIVATE_IP:APP_PORT \
  MODEL_TESTER_CONTAINER reports/tool-contract/interface-unique

# 只选目标调用实际依赖的能力；输出目录必须为新目录。
bash scripts/static-latency/run_interface_contract.sh --run http://PRIVATE_IP:APP_PORT \
  MODEL_TESTER_CONTAINER reports/tool-contract/interface-selected-unique \
  --capability tools --capability reasoning --capability structured --capability png

# 完整接口档：核心 + 四项能力 + 旧参数、错误和内容边界。
bash scripts/static-latency/run_interface_contract.sh --run http://PRIVATE_IP:APP_PORT \
  MODEL_TESTER_CONTAINER reports/tool-contract/interface-full-unique --profile full
```

**核心**校验三协议代表性请求参数、省略/显式 null、标准 JSON/SSE、可归因错误和 Responses 截断终态，以及请求头、鉴权隔离、对客请求 ID、媒体类型、重试提示。网关替换凭据、生成请求 ID 和路由别名是约定变换；限流额度头仅观测，未冻结为产品验收规则。

**选测**只跑代表性用例：工具调用与回填（含 Chat assistant `content:null` 的出站形态）、思考参数与不透明项回填、结构化输出正反例、内联 PNG 的 MIME/摘要。模拟工具不执行真实动作，不透明项不解密、不验证真实签名，PNG 不用于推断模型理解质量。

**完整档**补回旧 Header 的拒绝和 503，对照冻结的采样/工具选择值、token 上限、缺省和 null、JSON/SSE 错误回填画像，另覆盖基本 Schema、错误 MIME 和 Chat/Messages 原样重发客户端历史。只合并协议、版本、轮次和规范化请求相同的旧项；不同错误画像或请求形态分别执行。原版每条记录在 `coverage.json` 说明是保留、合并还是排除，并关联目标用例。报告按 `headers / json-tools / parameters / sse / features` 分栏。旧记录数、双方请求数和本轮配对数不是同一口径。

**不在主验收（包括完整档）**：发布/草稿/审核、默认值后台配置流程、缓存专项与 `store`、T079、后台/服务端会话资源管理、托管工具、真实 Beta、聚合/跨协议转换、文件/音频及真实模型能力认证。这些不算失败或未验证。旧 [历史专项运行手册](tool-contract-runbook.md) 与证据原样保留。

输出 `report.html`、`report.json` 和脱敏双方证据。只有直连基线有效时，才将网关额外变化判为“接口差异”；缺少任何一方的必要证据标为“未验证”。退出非零时仍生成报告，不把已知差异改判为通过。仅验证已选用例在相同 Mock 上的兼容性；如果要给真实路线下同样结论，需另做获准的真实上游直连/网关对照。

## 现行判定口径（interface-acceptance-v3）

- 通用文本请求拒绝的对客预期是 `400 provider_invalid_request`，不再用过往 502 作基线；Header、SSE 握手前拒绝等断言不变。
- 请求省略 `stream`，且客户端实际收到正常非流式 JSON 时，网关出站将它补为布尔 `false` 是设计行为，不计差异，也不单列观测；原始上游收包证据仍保留。显式传入的值或异常流式响应不放宽。
- 已有兼容探针中的 Chat `parallel_tool_calls: null` 和两版 Messages `temperature: null`，若出站只省略该字段，也单列观测。这不是声明协议支持这些形态，不放宽 Responses 或其他已要求保留的显式空值，也不允许将 null 改写成其他值。
- 只有收包证据和其余断言有效才可以进入观测；任何错误参数路径缺失、SSE 原生终态被改写等仍保留“接口差异”，不会因同一用例包含观测而被抵消。旧报告按原口径保留，不覆盖。
- 仅调整口径时，可将旧跑测目录的证据文件复制到新目录（不复制旧 `report.*`），执行 `python3 scripts/static-latency/render_interface_contract_report.py NEW_REPORT_DIR --reclassified`；报告会注明未重新发包。
