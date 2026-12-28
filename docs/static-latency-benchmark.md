# 场景 3：AGIOne 网关静态耗时及占比评估手册（方案 B）

本测试套件位于 [`scripts/static-latency/`](../scripts/static-latency/)，**与[场景 2：AGIOne 网关平台聚合模型测试](model-tester-runbook.md)（`scripts/aggregate-fixtures/`、`91001`–`91005`）完全独立**，使用独立编号段 `92xxx`、独立 AGIOne 命名空间（默认 `gw-static`）与独立报告目录（默认 `reports/static-latency/`）。

---

## 一、测量原理（双基线 Mock + 三点对齐拆解）

为了彻底剥离真实大模型推理耗时和随机抖动，仅评估 AGIOne 平台网关自身开销：

1. **双基线确定性 Mock（零随机性）**：
   - **0ms 静态基线（`92001`–`92012`、`92031`–`92033`）**：配置 `firstTokenLatency=0ms`、`completionLatency=0ms`、流式模式 `FIXED_CHUNKS`（即使延迟为 0ms 也突发输出 32 或 200 个真实 SSE 帧），直接测出网关绝对下限开销 $\Delta T$。
   - **固定常数基线（`92021`/`92023`=`200ms/1000ms`、`92022`=`1000ms/5000ms`）**：模型耗时锁定为常数，用于直接实测网关耗时占比与持续流式过程中的尾包/逐帧增量。
2. **三点时间对齐拆解**：
   - **客户端 Keep-Alive 精确计时**：区分连接复用率、建连耗时、首包 TTFT、端到端 E2E 与流式帧间隔 ITL P99；
   - **Mocker 服务端 `Server-Timing` 响应头**：精确返回 `mocker_plan` / `mocker_render` / `mocker_total`（ms），剥离模拟器自身 CPU/序列化时间；
   - **AGIOne 调用观测对账**：拉取 `/model-observation/provider/calls` 中的 `ttftMs`、`e2eMs` 与 `actualPlatformModelId`，与客户端实测交叉验证。
3. **核心计算公式**：
   - 网关净开销：$\Delta T = T_{\text{via-gateway}} - T_{\text{direct-mocker}}$
   - 扣除内网多跳基线后的纯网关开销：$\Delta T_{\text{pure}} = \max(0, \Delta T - (\text{RTT}_{\text{client}\to\text{gw}} + \text{RTT}_{\text{gw}\to\text{mocker}} - \text{RTT}_{\text{client}\to\text{mocker}}))$
   - 流式单帧增量开销：$\Delta T_{\text{per-chunk}} = \frac{(T_{\text{gw, E2E}} - T_{\text{gw, TTFT}}) - (T_{\text{direct, E2E}} - T_{\text{direct, TTFT}})}{N_{\text{chunks}}}$
   - 实测占比：$\frac{\Delta T}{T_{\text{via-gateway}}} \times 100\%$；同时自动基于 0ms $\Delta T$ 映射出 4 档典型真实大模型（极速 0.8s / 常规 3s / 长输出 8s / 推理 20s）的等效耗时占比。

---

## 二、测试模型矩阵（独立 `92xxx` 号段）

### 1. Mocker 静态基准模型
| 编号 | 模型标识 | 协议 | 延迟 (TTFT / E2E) | 流式分片 | 用途 |
|---|---|---|---|---|---|
| `92001` | `static-chat-0ms` | OpenAI Chat | `0 / 0 ms` | `FIXED_CHUNKS=32` | Chat 0ms 核心基准 & 聚合子模型 A |
| `92002` | `static-responses-0ms` | OpenAI Responses | `0 / 0 ms` | `FIXED_CHUNKS=32` | Responses 多事件流 0ms 基准 |
| `92003` | `static-anthropic-0ms` | Anthropic Messages | `0 / 0 ms` | `FIXED_CHUNKS=32` | Anthropic 协议 0ms 基准 |
| `92004`–`92008` | 图片 / 视频 / 语音 0ms | Volc / Ali / MiniMax | `0 / 0 ms` | 同步 / 异步 / 流式 | `full` 档位多模态 0ms 基准 |
| `92011` | `static-chat-burst200` | OpenAI Chat | `0 / 0 ms` | `FIXED_CHUNKS=200` | 高频多帧 SSE 转发增量基准 |
| `92012` | `static-chat-tools-0ms` | OpenAI Chat | `0 / 0 ms` | `FIXED_CHUNKS=16` | Tool/Function Call 解析基准 |
| `92021` / `92023` | `static-chat-fixed-1s-a/b` | OpenAI Chat | `200 / 1000 ms` | `FIXED_CHUNKS=40` | 固定 1s 实测占比基准（单模型 & 聚合） |
| `92022` | `static-chat-fixed-5s` | OpenAI Chat | `1000 / 5000 ms` | `FIXED_CHUNKS=100` | 固定 5s 长连接实测占比基准（`full`） |
| `92031` | `static-chat-fail-0ms` | OpenAI Chat | `0 / 0 ms (ERROR)` | `1` | 聚合 Failover 瞬时故障注入成员 |
| `92032` / `92033` | `static-chat-0ms-b/c` | OpenAI Chat | `0 / 0 ms` | `FIXED_CHUNKS=32` | 聚合模型对称 0ms 成员 B / C |

### 2. AGIOne 单模型与聚合模型（默认命名空间 `gw-static`）
- **直连单模型**：`<ns>-chat-0ms`（Token 计费主基准）、`<ns>-chat-0ms-free`（免费对照组）、`<ns>-responses-0ms`、`<ns>-anthropic-0ms`、`<ns>-chat-burst200`、`<ns>-chat-tools`、`<ns>-chat-fixed-1s-a/b`、`<ns>-chat-fixed-5s`、`<ns>-chat-0ms-b/c`、`<ns>-chat-fail-0ms`。
- **聚合模型**：`<ns>-agg-price-0ms`（策略 1）、`<ns>-agg-success-0ms`（策略 2）、`<ns>-agg-exp-0ms`（策略 3）、`<ns>-agg-random-0ms`（策略 4）、`<ns>-agg-rr-0ms`（策略 5）、`<ns>-agg-failover-0ms`（主选 `92031` 必败切换 `92001`）、`<ns>-agg-fixed-1s`（固定 1s 双成员轮巡聚合）。

> **抗噪建议**：静态耗时测试请通过 `STATIC_BENCH_MOCK_BASE_URL` 将 AGIOne 指向高性能内网入口（如内网直连受控 8081 或 Nginx），避免经过 Python 单进程 `mock-ingress` 代理引入额外延迟。

---

## 三、快速执行命令

### 1. 初始化独立测试模型（92xxx Mock + AGIOne 单模型与聚合模型）
```bash
# 仅初始化本地 92xxx 静态 Mock（不访问 AGIOne）
python3 scripts/static-latency/init_static_models.py --mock-only --profile core

# 初始化本地 92xxx Mock + 在 AGIOne 自动创建全部单模型与聚合模型
python3 scripts/static-latency/init_static_models.py --profile core

# 通过 Docker qa 容器执行
docker-compose --env-file .local --profile qa run --rm --entrypoint python3 qa \
  static-latency/init_static_models.py --profile core
```

### 2. 执行静态耗时及占比评估测试
```bash
# 1) 本地直连基准自检（无需 AGIOne 凭据）
python3 scripts/static-latency/run_static_latency_test.py \
  --direct-only --init-first --profile quick --samples 20 --concurrency 1,5

# 2) 完整 AGIOne 网关静态耗时及占比评估（core 档位，每场景 50 样本，并发阶梯 1/10/30）
python3 scripts/static-latency/run_static_latency_test.py \
  --allow-paid-inference --profile core --samples 50 --fixed-samples 10 --concurrency 1,10,30

# 3) 通过 Docker qa 容器运行（自动输出 6-Sheet report.xlsx 至宿主机 reports/static-latency/）
docker-compose --env-file .local --profile qa run --rm --entrypoint python3 qa \
  static-latency/run_static_latency_test.py --allow-paid-inference --profile core --samples 50 --concurrency 1,10,30
```

### 3. 停测清理 92xxx 本地 Mock
```bash
python3 scripts/static-latency/init_static_models.py \
  --action rollback --confirm-unused-mockers --mock-only --profile full
```

---

## 四、报告解读

报告默认输出至 `reports/static-latency/<run-id>/`，同时生成 **`report.html`**（自包含离线单文件可视化报告，支持筛选、深浅色切换与打印/导出 PDF）、**`report.json`** 与 6 工作表 **`report.xlsx`**：
- 如需将历史 `report.json` 单独转换为 HTML，可执行：`python3 scripts/static-latency/slbench/html_report.py reports/static-latency/<run-id>/report.json`
1. **总览结论**：各场景直连/网关 TTFT & E2E P50/P99、净增 $\Delta T$、纯网关计算开销、流式单帧增量、实测占比、成功率与连接复用率。
2. **真实模型占比推算**：基于 0ms $\Delta T$ 映射至 4 档典型真实模型的 TTFT/E2E 等效占比。
3. **聚合与特性增量**：5 种聚合策略与 Failover 相对单模型的额外静态开销、收费 vs 免费计费开销。
4. **并发拐点分析**：各并发档位下的 QPS、$\Delta\text{E2E}$ P50/P99 与 P99 膨胀倍率。
5. **三点对账与校准**：网络基线 RTT、Mocker `Server-Timing` P50、AGIOne 平台观测 P50 与冷启动首包对比。
6. **初始化与检查**：前置校验与幂等造数记录。
