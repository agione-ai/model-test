# Model Tester 部署

## 测试导航

部署完成后，按目标选择测试场景。初始化、跑测和报告说明见各自手册。

| 测试场景 | 入口 |
|---|---|
| 场景 1：AGIOne 网关平台参数兼容性测试 | [三协议输入、输出与 Header 对照](docs/protocol-compatibility/interface-contract-runbook.md) |
| 场景 2：AGIOne 网关平台聚合模型测试 | [五种路由策略、测试数据初始化与跑测](docs/model-tester-runbook.md) |
| 场景 3：AGIOne 网关平台耗时压测 | [直连与网关对照、并发压测与耗时报告](docs/static-latency-benchmark.md) |

[三类测试对照总览](docs/agione-test-suites.md) · [Model Mocker 接入参考](docs/model-mocker.md)

## 1. 准备环境

目标机需要 **Docker Engine** 和 **Docker Compose**（插件版或 `docker-compose` 1.29+）。通过容器运行不需要在宿主机安装 Java、Maven、Node.js 或 Python。

在仓库或交付包根目录执行，保留已有配置：

```bash
[ -e .local ] || cp config-examples/local.env .local
chmod 600 .local
```

- 默认绑定 `127.0.0.1:8081`；如需修改，在 `.local` 中设置 `MODEL_TESTER_BIND_IP` 和 `MODEL_TESTER_PORT`。
- 跨机管理时，设置独立的 `MODEL_TESTER_ADMIN_TOKEN`，管理 API 通过 `X-Model-Tester-Admin-Token` 传入。优先保留回环监听，通过 SSH 转发或受控反向代理访问。
- **只部署应用不需要 `.env` 或 AGIOne 凭据。** 测试时再根据对应手册准备 [`.env`](.env.example)；`.local` 和 `.env` 均不要提交。为兼容 Compose 1.29，变量值不要加引号或行内注释。

## 2. 启动应用

首次从源码部署，在能够拉取基础镜像及构建依赖的环境执行：

```bash
bash deploy.sh --build
```

已有预构建镜像时，先导入交付包或从批准的镜像仓库拉取；镜像标签与 `.local` 中的 `MODEL_TESTER_APP_IMAGE` 一致（默认 `model-tester-app:local`），再执行：

```bash
bash deploy.sh
```

`deploy.sh` 只启动本机 Compose 项目的 `model-tester` 服务。SQLite 和首次自动生成的主密钥保存在同一个命名卷；更新镜像应保留该卷。停机请使用 `bash scripts/compose.sh stop model-tester`，**不要执行 `down -v`**。

## 3. 确认部署成功

```bash
bash scripts/compose.sh ps model-tester
curl -fsS -o /dev/null http://127.0.0.1:8081/
```

应用就绪后，在部署机访问 `http://127.0.0.1:8081/`。如果修改了监听地址或端口，请用实际配置检查；启动失败时查看 `bash scripts/compose.sh logs --tail=100 model-tester`。

## 可选：部署受控 Mock 代理

只有所选测试手册要求使用专用代理时才启动。默认端口为 `8082`，代理仅放行来源白名单内的 `91001`–`91005` Chat Completions 推理请求，**不是通用 Mock 入口，也不提供管理 API**。启动前在 `.local` 中按测试环境设置代理监听地址和 `MODEL_TESTER_MOCK_ALLOWED_SOURCE`，不要放开公网访问。

```bash
# 未导入 model-tester-qa:local 等预构建镜像时，先构建共享镜像：
# bash scripts/compose.sh --profile ingress build mock-ingress
bash scripts/compose.sh --profile ingress up -d --no-build mock-ingress
bash scripts/compose.sh --profile ingress ps mock-ingress
```
