#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.."

patterns=(
    'sk-[A-Za-z0-9_-]{16,}'
    'ak-[A-Za-z0-9_-]{16,}'
    'AIza[0-9A-Za-z_-]{20,}'
    'gh[pousr]_[A-Za-z0-9]{20,}'
    'xox[baprs]-[A-Za-z0-9-]{20,}'
    '-----BEGIN (RSA|OPENSSH|EC|DSA|PRIVATE) KEY-----'
    'master-key:[[:space:]]*\$\{[^:}]+:[^}]+\}'
)

pattern="$(IFS='|'; echo "${patterns[*]}")"
matches="$(mktemp)"
trap 'rm -f "$matches"' EXIT

if git grep -n -I -E "$pattern" -- . >"$matches"; then
    echo "Potential secrets found in tracked files:" >&2
    sed -E 's/(sk-[A-Za-z0-9_-]{4})[A-Za-z0-9_-]+/\1…/g; s/(ak-[A-Za-z0-9_-]{4})[A-Za-z0-9_-]+/\1…/g' "$matches" >&2
    exit 1
fi

echo "No high-confidence secret patterns found in tracked files."
