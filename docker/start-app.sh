#!/bin/sh
set -eu
umask 077
if [ -z "${BENCHMARK_MASTER_KEY:-}" ]; then
    # 首次启动生成持久化密钥；后续重建容器沿用同一份，避免无法解密历史数据。
    key=/data/.master-key
    if [ ! -e "$key" ]; then
        if [ -s /data/benchmark.db ]; then
            echo 'Existing database requires its original BENCHMARK_MASTER_KEY.' >&2
            exit 1
        fi
        (set -C; od -An -N32 -tx1 /dev/urandom | tr -d ' \n' > "$key")
    fi
    BENCHMARK_MASTER_KEY=$(cat "$key")
    [ "${#BENCHMARK_MASTER_KEY}" -eq 64 ] || { echo 'Invalid persisted master key.' >&2; exit 1; }
    export BENCHMARK_MASTER_KEY
fi
exec java -jar /app/model-tester-1.0-SNAPSHOT.jar
