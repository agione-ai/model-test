#!/usr/bin/env bash
set -euo pipefail

# 统一封装 Compose 调用：兼容最低 docker-compose 1.29，优先使用 docker-compose，
# 避免脚本直接硬编码 docker compose；同时为 1.29 的 env_file 必选校验兜底。
root_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd -- "$root_dir"

compose_version_supported() {
    local raw="$1"
    local major minor
    # 提取首个主次版本号（兼容 1.29.2、v2.24.5、2.29.0 等输出格式）
    if [[ "$raw" =~ ([0-9]+)\.([0-9]+) ]]; then
        major="${BASH_REMATCH[1]}"
        minor="${BASH_REMATCH[2]}"
        if (( 10#$major > 1 || (10#$major == 1 && 10#$minor >= 29) )); then
            return 0
        fi
    fi
    return 1
}

resolve_compose_cmd() {
    local ver_out=""
    local low_ver=""

    if [[ -n "${MODEL_TESTER_COMPOSE_BIN:-}" ]]; then
        if ! command -v "$MODEL_TESTER_COMPOSE_BIN" >/dev/null 2>&1; then
            echo "Configured MODEL_TESTER_COMPOSE_BIN not found: $MODEL_TESTER_COMPOSE_BIN" >&2
            exit 2
        fi
        ver_out="$("$MODEL_TESTER_COMPOSE_BIN" --version 2>&1 || true)"
        if ! compose_version_supported "$ver_out"; then
            echo "Docker Compose 1.29+ is required (found: ${ver_out:-unknown})." >&2
            exit 2
        fi
        compose_cmd=("$MODEL_TESTER_COMPOSE_BIN")
        return 0
    fi

    # 优先使用 docker-compose，仅在缺失或低于 1.29 时回退到 docker compose 插件
    if command -v docker-compose >/dev/null 2>&1; then
        ver_out="$(docker-compose --version 2>&1 || true)"
        if compose_version_supported "$ver_out"; then
            compose_cmd=(docker-compose)
            return 0
        fi
        low_ver="$ver_out"
    fi

    if command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1; then
        ver_out="$(docker compose version 2>&1 || true)"
        if compose_version_supported "$ver_out"; then
            compose_cmd=(docker compose)
            return 0
        fi
        [[ -n "$low_ver" ]] || low_ver="$ver_out"
    fi

    if [[ -n "$low_ver" ]]; then
        echo "Docker Compose 1.29+ is required (found: $low_ver)." >&2
    else
        echo "docker-compose 1.29+ is required but was not found in PATH." >&2
    fi
    exit 2
}

local_config="${MODEL_TESTER_LOCAL_CONFIG:-.local}"
[[ -f "$local_config" ]] || { echo 'Create .local from config-examples/local.env first.' >&2; exit 2; }

tmp_env=""
cleanup() {
    if [[ -n "$tmp_env" && -f "$tmp_env" ]]; then
        rm -f -- "$tmp_env"
    fi
}
trap cleanup EXIT

# docker-compose 1.29 不支持 env_file.required: false，解析配置时会强校验 qa.env_file 存在；
# 未显式指定 MODEL_TESTER_ENV_FILE 且默认 .env 不存在时，用临时空文件占位，避免阻塞仅部署应用或 --mock-only。
if [[ -z "${MODEL_TESTER_ENV_FILE:-}" ]]; then
    if [[ -f .env ]]; then
        export MODEL_TESTER_ENV_FILE=".env"
    else
        tmp_env="$(umask 077 && mktemp "${TMPDIR:-/tmp}/model-tester-empty-env.XXXXXX")"
        export MODEL_TESTER_ENV_FILE="$tmp_env"
    fi
elif [[ ! -f "$MODEL_TESTER_ENV_FILE" ]]; then
    echo "Configured MODEL_TESTER_ENV_FILE not found: $MODEL_TESTER_ENV_FILE" >&2
    exit 2
fi

export MODEL_TESTER_LOCAL_CONFIG="$local_config"

compose_cmd=()
resolve_compose_cmd

if (( $# > 0 )); then
    "${compose_cmd[@]}" --env-file "$local_config" "$@"
else
    "${compose_cmd[@]}" --env-file "$local_config"
fi
