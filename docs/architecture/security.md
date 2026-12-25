# Security controls and verification

## Request boundaries

The browser submits URL-encoded forms to Next.js. Each handler checks the configured
origin and exact media type before reading at most 16 KiB of encoded data.
Production requires a secure origin. Keep GoTrue sign-in throttling enabled.
The web content security policy restricts framing, base URLs, objects and form
destinations. It does not enforce script nonces.

FastAPI accepts bearer tokens. The API contract test checks both the OpenAPI
security declaration and anonymous rejection for every business operation.
CORS defaults to no allowed origins. Set `RESEARCHRAG_CORS_ORIGINS` to a JSON
array of exact origins only for direct browser clients. Credentialed CORS is disabled.
Authentication, current membership and document grants remain mandatory regardless
of origin. Workspace selection in a browser or header grants no privileges.

The API buffers up to `RESEARCHRAG_MAX_REQUEST_BYTES` (65536 by default) before
routing. This limit covers declared and streamed bodies. Keep file uploads separate.
The process accepts `RESEARCHRAG_REQUESTS_PER_MINUTE` (600 by default) per socket
peer in fixed minute windows, excluding health checks. Forwarding headers are
untrusted. Next.js traffic shares one peer quota and replicas have independent
counters. Before scaling, configure client-aware limits, body limits, timeouts and
TLS at the trusted ingress. Keep internal services private.

## Sensitive information

The API generates request identifiers and logs route templates and status codes.
Unexpected failures log the exception class. Avoid logging exception values,
request bodies, URLs, cookies or authorization headers in infrastructure too.
SQL parameter hiding and disabled access logs reduce accidental disclosure.
Use managed secrets in deployment and keep local credentials in ignored files.

## Release checks

- Run `make scan-secrets` from a complete checkout. A synthetic detection test
  precedes Gitleaks scans of tracked working files, non-ignored new files and
  available Git history. Ignored local configuration and unstored history are
  outside coverage. Review the exact staged content before committing. If a real
  credential is detected, revoke and rotate it before cleanup.
- Run `make audit-deps` with registry access. pip-audit checks the locked Python
  export and pnpm audits workspace dependencies. Check container images separately.
- Run `make check` and `make test-db` together. The latter validates migrations,
  RLS, membership changes, cross-workspace IDs, role boundaries, document
  permissions and transaction rollback against a disposable PostgreSQL database.
- Run `make test-browser` against local Compose. It probes form rejections, headers
  and sensitive marker handling in API and web logs, then runs authentication,
  workspace, library and responsive frontend journeys. Use local test data only.
