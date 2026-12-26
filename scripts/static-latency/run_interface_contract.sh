#!/usr/bin/env bash
# 在 Model Tester 部署机运行，按本轮 nonce 对账，无发布和路由配置写入。
set -euo pipefail
if (( $# < 4 )) || [[ "$1" != --run ]]; then
    echo 'Usage: bash run_interface_contract.sh --run MOCK_ORIGIN MODEL_TESTER_CONTAINER NEW_REPORT_DIR [--profile core|full] [--capability NAME ...]' >&2
    exit 2
fi
base=$2 container=$3 out=$4
shift 4
# 只允许向入口转交能力开关，避免覆盖已检查的参数。
extra=()
while (( $# )); do
    if (( $# < 2 )) || [[ "$1" != --capability && "$1" != --profile ]]; then
        echo 'Optional arguments must be --capability NAME or --profile PROFILE' >&2
        exit 2
    fi
    extra+=("$1" "$2")
    shift 2
done
scripts=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
[[ $(docker inspect --type container --format '{{.State.Running}}' "$container") = true ]]
umask 077
start=$(date -u +%Y-%m-%dT%H:%M:%SZ)
python3 "$scripts/run_interface_contract.py" --mock-base-url "$base" --output "$out" --run ${extra[@]+"${extra[@]}"}
(docker logs --since "$start" "$container" 2>&1 | awk '/ (HEADER|EXPANDED|TOOL)_FIXTURE_EVIDENCE /') > "$out/mock-evidence.log" \
    || echo 'Mock evidence unavailable; the report will mark absence as unverified' >&2
python3 "$scripts/render_interface_contract_report.py" "$out"
