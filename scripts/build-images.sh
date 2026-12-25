#!/usr/bin/env bash
set -euo pipefail
for service in web backend; do
  docker build --secret "id=ca,src=${BUILD_CA_BUNDLE:-/etc/ssl/certs/ca-certificates.crt}" \
    --target production -t "researchrag-$service:production" -f "apps/$service/Dockerfile" .
done
