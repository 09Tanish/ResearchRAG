#!/usr/bin/env bash
set -euo pipefail
scratch=$(mktemp -d)
containers=()
cleanup() {
  for id in "${containers[@]}"; do docker stop -t 2 "$id" >/dev/null; done
  rm -rf -- "$scratch"
}
trap cleanup EXIT
probe() {
  local image=$1 port=$2 path=$3 id host
  shift 3
  id=$(docker run --rm -d --cap-drop ALL --security-opt no-new-privileges \
    -p "127.0.0.1::$port" "$@" "researchrag-$image:production")
  containers+=("$id")
  host=$(docker port "$id" "$port/tcp")
  curl --retry 12 --retry-delay 2 --retry-all-errors --max-time 10 -fsS \
    "http://$host$path" > "$scratch/$image"
}
probe web 3000 /
grep -q ResearchRAG "$scratch/web"
if docker run --rm --network none researchrag-backend:production >"$scratch/error" 2>&1; then
  exit 1
fi
grep -qx 'Invalid production configuration' "$scratch/error"
key=$(openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 | openssl pkey -pubout)
probe backend 8000 /health/live \
  -e RESEARCHRAG_JWT_ALGORITHM=ES256 -e RESEARCHRAG_JWT_PUBLIC_KEY="$key" \
  -e RESEARCHRAG_AUTH_API_KEY=sb_publishable_fixture \
  -e RESEARCHRAG_AUTH_URL=https://auth.invalid/auth/v1 \
  -e RESEARCHRAG_JWT_ISSUER=https://auth.invalid/auth/v1 \
  -e 'RESEARCHRAG_DATABASE_URL=postgresql+asyncpg://researchrag:fixture@db.invalid/db?ssl=verify-full'
grep -q '"status":"ok"' "$scratch/backend"
echo 'Production images passed startup checks'
