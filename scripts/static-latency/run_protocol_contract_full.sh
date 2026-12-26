#!/usr/bin/env bash
# 在部署 Model Tester 的主机上运行；只读检查发布路由，不创建或修改网关资源。
set -euo pipefail
if (( $# != 4 )) || [[ "$1" != --run ]]; then
    echo 'Usage: bash run_protocol_contract_full.sh --run MOCK_ORIGIN MODEL_TESTER_CONTAINER NEW_REPORT_DIR' >&2
    exit 2
fi
base=$2 container=$3 out=$4
scripts=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
# 先检查日志入口与发布路由；没通过不产生推理流量。
[[ $(docker inspect --type container --format '{{.State.Running}}' "$container") = true ]]
python3 "$scripts/run_header_contract.py" --mock-base-url "$base"
umask 077
mkdir -- "$out"
start=$(date -u +%Y-%m-%dT%H:%M:%SZ)
run() {
    local name=$1 rc=0
    shift
    "$@" > "$out/$name.log" 2>&1 || rc=$?
    printf '%s\n' "$rc" > "$out/$name.exit"
    printf '%s: %s\n' "$name" "$rc"
}
run headers-final python3 "$scripts/run_header_contract.py" --mock-base-url "$base" --run --report "$out/headers-final.json"
run json-tools python3 "$scripts/run_tool_contract.py" --mock-base-url "$base" --run --report "$out/json-tools.json"
run replay python3 "$scripts/run_tool_contract_replay.py" --mock-base-url "$base" --suite parameters --run --report "$out/replay.jsonl"
run sse-final python3 "$scripts/run_tool_contract_replay.py" --mock-base-url "$base" --suite sse --run --report "$out/sse-final.jsonl"
run features python3 "$scripts/run_feature_contract.py" --mock-base-url "$base" --run --report "$out/features.json"
run cache python3 "$scripts/run_feature_contract.py" --mock-base-url "$base" --cache-policy-only --run --report "$out/cache.json"
# 仅保存已由夹具生成的脱敏日志；对账按本轮 nonce 二次过滤。
(docker logs --since "$start" "$container" 2>&1 | awk '/ (HEADER|TOOL|FEATURE)_FIXTURE_EVIDENCE /') > "$out/mock-evidence.log" || echo 'Mock evidence unavailable' >&2
ln "$out/mock-evidence.log" "$out/final-mock-evidence.log"
if [[ -s "$out/headers-final.json" ]]; then
    run headers-checked python3 "$scripts/compare_header_contract_evidence.py" "$out/headers-final.json" \
        --report "$out/headers-final-checked.json" < "$out/mock-evidence.log"
fi
python3 "$scripts/render_protocol_contract_report.py" "$out" --html "$out/report.html" --json "$out/report.json"
