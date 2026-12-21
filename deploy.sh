#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
# 只部署当前主机的 Compose 项目；不读取远程部署坐标，也不覆盖数据卷。
# 默认使用 --no-build 快速启动预构建镜像；仅在显式传入 --build 时才在本地重新构建。
build_flag="--no-build"
if (( $# > 1 )); then
    echo "Usage: bash deploy.sh [--build]" >&2
    exit 2
elif (( $# == 1 )); then
    case "$1" in
        --build)
            build_flag="--build"
            ;;
        -h|--help)
            echo "Usage: bash deploy.sh [--build]"
            exit 0
            ;;
        *)
            echo "Unknown option: $1 (supported: --build)" >&2
            exit 2
            ;;
    esac
fi

# 通过 scripts/compose.sh 兼容 docker-compose 1.29+ 并避免直接硬编码 docker compose。
bash scripts/compose.sh config -q
exec bash scripts/compose.sh up -d "$build_flag" model-tester
