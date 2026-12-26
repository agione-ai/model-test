# 场景 3：同协议接口兼容性验收

只回答一个问题：同一个上游、同一个协议，经过 AGIOne 后，客户端看到的请求体处理、响应体与 Header 是否有额外变化。复用已发布的私有 `gw-tool-contract-*` 隔离直连模型。思考模式选测使用已发布并回读为 `supportReasoning=1` 的 `gw-scene3-reason-*` 对照路线。脚本不发布或改写模型，不使用真实付费模型。

## 运行

在 Model Tester 部署主机加载测试身份与专用上游凭据，确保同一 Mock 可由该主机直连。同一套用例分别发送给直连 Mock 和 AGIOne，报告按协议、版本和用例配对；入参和回复的运行 nonce 可以各自不同。主命令未附带 `--capability` 时只跑核心用例。

```bash
# 仅核心：请求体、JSON/SSE 响应、错误/截断、双向 Header。
bash scripts/static-latency/run_interface_contract.sh --run http://PRIVATE_IP:APP_PORT \
  MODEL_TESTER_CONTAINER reports/tool-contract/interface-unique

# 只选目标调用实际依赖的能力；输出目录必须为新目录。
bash scripts/static-latency/run_interface_contract.sh --run http://PRIVATE_IP:APP_PORT \
  MODEL_TESTER_CONTAINER reports/tool-contract/interface-selected-unique \
  --capability tools --capability reasoning --capability structured --capability png
```

**核心**校验三协议代表性请求参数、省略/显式 null、标准 JSON/SSE、可归因错误和 Responses 截断终态，以及请求头、鉴权隔离、对客请求 ID、媒体类型、重试提示。网关替换凭据、生成请求 ID 和路由别名是约定变换；限流额度头仅观测，未冻结为产品验收规则。

**选测**只跑代表性用例：工具调用与回填（含 Chat assistant `content:null` 的出站形态）、思考参数与不透明项回填、结构化输出正反例、内联 PNG 的 MIME/摘要。模拟工具不执行真实动作，不透明项不解密、不验证真实签名，PNG 不用于推断模型理解质量。

**不在主验收**：发布/草稿/审核、默认值后台配置流程、缓存专项与 `store`、T079、后台/会话资源管理、托管工具、真实 Beta、聚合/跨协议转换、文件/音频及真实模型能力认证。这些不算失败或未验证。旧 [历史专项运行手册](tool-contract-runbook.md) 与证据原样保留。

输出 `report.html`、`report.json` 和脱敏双方证据。只有直连基线有效时，才将网关额外变化判为“接口差异”；缺少任何一方的必要证据标为“未验证”。退出非零时仍生成报告，不把已知差异改判为通过。仅验证已选用例在相同 Mock 上的兼容性；如果要给真实路线下同样结论，需另做获准的真实上游直连/网关对照。
