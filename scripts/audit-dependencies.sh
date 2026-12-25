#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
uv export --directory apps/backend --locked --no-emit-project > "$scratch/requirements.txt"
uvx pip-audit==2.10.1 --cache-dir "$scratch/cache" --require-hashes --disable-pip -r "$scratch/requirements.txt"
pnpm audit --audit-level low
