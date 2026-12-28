# Service boundaries

The pnpm workspace contains the Next.js App Router frontend in `apps/web`.
The Python project in `apps/backend` uses uv and exposes `researchrag.main:app`.
The preview renders independently of API availability. Liveness checks only the API process.

## Infrastructure

Docker Compose runs the two apps with a shared PostgreSQL 16 cluster and GoTrue. The application login has no privileges on the auth schema. GoTrue owns that schema. The API pool permits five steady connections and two overflow connections per process, with pre-ping for recovery. Budget connections across replicas before deployment.

## Planned increments

1. Alembic now manages the rr schema. The runtime login uses transaction-scoped policies and composite foreign keys.
2. Validate Supabase access tokens in FastAPI. Resolve membership and document permissions from current database state. Generate the TypeScript client from OpenAPI as resource contracts appear.
3. Share Python domain services with a separate ingestion worker once file processing begins. Store files privately and publish only fully indexed versions.
4. Filter vector and lexical retrieval by permission before ranking. Resolve citations from immutable source spans and recheck access before disclosure.

Keeping domain logic in one backend reduces distributed coordination. Separate workers will isolate expensive parsing from interactive requests.

See [identity](identity.md) for the implemented authentication boundary.

See [workspace management](workspaces.md) for membership policies and API contracts.

See [library management](library.md) for draft access, sharing and collection contracts.

See [evidence retrieval](retrieval.md) for indexing, ranking and citations.
