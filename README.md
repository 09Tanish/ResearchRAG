# ResearchRAG

ResearchRAG will help teams search private documents and verify answers against cited passages.
Phase 1 includes a permission-aware dashboard, workspace settings, profiles and a library of document drafts.

## Host-only development

Use Node.js 24, pnpm 11.25.0, Python 3.12, uv 0.13.x and GNU Make.
Run commands from the repository root. The preview and liveness checks work without credentials. For sign-in use Docker development.

1. Run `make setup` to install both applications from their lockfiles.
2. Run `RESEARCHRAG_ENVIRONMENT=development make api` in one terminal.
3. Run `make web` in another terminal.
4. Open the preview on port 3000. Run `curl -fsS http://127.0.0.1:8000/health/live` and expect `{"status":"ok"}`.

The API reads exported process variables. See `.env.example` for a sample.
Valid environment names are development, test and production. Production is the default
and disables the OpenAPI schema and documentation routes. Other values fail at startup.
Keep local secrets out of version control and browser bundles.

## Verification

`make ci-full` runs everything that GitHub runs: [testing on your own machine](docs/LOCAL_TESTING.md).
Run `make check` for linting, Python formatting checks, strict types, pytest, Vitest
and a production Next.js build. Individual targets are `lint`, `typecheck`, `test` and `build`.
After building, run `pnpm -C apps/web start` with the dev server stopped.

See [architecture](docs/architecture/README.md) for service boundaries and rollout.

## Docker development (recommended)

Use Docker Engine with BuildKit, Compose v2.40+, GNU Make, Python 3.12 and uv 0.13.x.
On Linux the build reads the public CA bundle from /etc/ssl/certs/ca-certificates.crt.
Set BUILD_CA_BUNDLE to the host path of your trusted PEM bundle if different.
BuildKit mounts it only during package installation.

Run `make dev` from the root. It creates a private ignored .local.env once,
applies local migrations, builds from the lockfiles, and waits for all five services. Use `make status`
and `make down` to inspect and stop the stack. Stop host servers first.
Source mounts enable reload. Rebuild after changing dependencies.
Ensure source files and the database init script are readable by container users.

| Loopback port | Service |
|---|---|
| 3000 | Next.js |
| 8000 | FastAPI with /health/live and /health/ready |
| 9999 | Local Supabase Auth (GoTrue), direct API without gateway |
| 8025 | Mailpit development inbox |
| 5432 | PostgreSQL 16 with pgvector, database and login researchrag |

Local verification emails stay in Mailpit. Never expose these ports
publicly. Keep .local.env with the named pgdata volume across restarts.
PostgreSQL only reads initialization credentials on first boot. Losing the file
requires credential recovery or a fresh volume. Avoid printing resolved Compose
configuration or sharing container environments.

Run `sh infrastructure/docker/verify.sh` after startup on a disposable local stack.
It deliberately interrupts services and recreates containers, retaining database
data. Readiness requires both a successful pooled vector and application schema query and GoTrue health.
Host-only mode returns 503 until RESEARCHRAG_DATABASE_URL (postgresql+asyncpg)
and RESEARCHRAG_AUTH_URL are configured. Liveness remains independent.

### Restrictive checkout permissions

If the host uses umask 077, a local copy can give only the host account
access to the bind mounts. The non-root containers need to traverse source
directories and read public code. Use a checkout with normal Git permissions
(umask 022). For an existing checkout, adjust only the public source files
and manifests below, keeping .local.env private. Do this before first boot.

```sh
find apps/backend/src apps/web/src -type d -exec chmod a+rx {} +
find apps/backend/src apps/web/src -type f \( -name '*.py' -o -name '*.tsx' -o -name '*.css' \) -exec chmod a+r {} +
chmod a+r package.json pnpm-lock.yaml pnpm-workspace.yaml apps/web/package.json apps/web/tsconfig.json
chmod a+rx infrastructure/docker/init.sh
```

If PostgreSQL initialization failed before role creation, a restart skips
initialization on the partially initialized volume. For a fresh isolated
stack use a new Compose project name (e.g. `COMPOSE_PROJECT_NAME=rrdev make dev`)
after stopping the previous stack. Use the same project name for subsequent commands.

## Database foundation

- `make migrate` starts local PostgreSQL and applies Alembic through head. This runs before `make dev`.
- `make test-db` creates an isolated database on that server, checks migration compatibility and runs real PostgreSQL authorization tests. The temporary database is dropped in cleanup.
- Run both `make check` and `make test-db`. The host-only test command skips the database suite.

See [database security and migrations](apps/backend/migrations/README).

## Authentication

Use `make dev` and open http://localhost:3000 with the exact host name.
Choose Create account, enter a test email and a password of at least 12 characters,
then use the six-digit code from http://localhost:8025. Mailpit captures all local
email, including password recovery codes. Anyone with access to this development
inbox can read those codes. Keep the stack isolated and use synthetic data.

The Next.js server posts to GoTrue. The browser receives HttpOnly, SameSite=Strict
cookies. On the protected /account page a missing or rejected access token triggers
a same-origin refresh POST when a refresh cookie is available. Access tokens last
10 minutes locally. The rotating refresh cookie has a seven-day sliding lifetime.
Logout clears cookies and requests local session revocation. If the provider is
unreachable the UI warns that remote revocation is unconfirmed.

Run `uv run --with playwright python scripts/auth_browser.py` with system Chromium
on PATH after startup. The test creates a random local user and two emails. It
checks origin enforcement, account protection, signup, OTP, refresh rotation,
logout replay, recovery and password replacement. It leaves the test user in the
local database. Never point this script at a shared deployment.

For the API contract and deployment prerequisites see [identity](docs/architecture/identity.md).

## Workspaces

Sign in and create a workspace on the account page. Select a workspace in
My workspaces to switch. To add someone, ask them to sign in and share the
member ID shown above their workspace list. Use that UUID and select a role.
Each workspace can contain members with different roles. Email invitations and
ownership transfer are outside this milestone.

Run `uv run --with playwright python scripts/workspace_browser.py` after
`make dev` with Chromium installed. It creates two local accounts, exercises
membership and stale access across independent sessions, and leaves one active
test workspace and one soft-deleted workspace. See the [permissions and API
reference](docs/architecture/workspaces.md).

## Document library

Choose **Open document library** on the active workspace. Create a collection,
create a draft and assign it to the collection. Drafts start private.
For individual sharing, change visibility to restricted and grant a member
read or edit access. Changing visibility removes existing grants.

See the [library API and permission rules](docs/architecture/library.md).
This milestone manages metadata only. Uploads and ingestion begin in Phase 2.

Run `make test-db` for the PostgreSQL and API authorization suite.
With the local stack running, use `uv run --with playwright python scripts/library_browser.py`
to check two users in Chromium. This leaves synthetic accounts, captured local
mail, a workspace and a soft-deleted draft in the development environment.

## Frontend application

Sign in, create a workspace in Workspace settings and open Dashboard.
Use the workspace selector and arrow button to switch. On mobile open Navigation
first. Switching starts a fresh request without the previous workspace's item
or search parameters. The profile page updates your display name across workspaces.

Run `make setup` to install the locked frontend packages, including axe-core.
With Compose running and Chromium on PATH, run
`uv run --with playwright python scripts/frontend_browser.py`. This creates a
local test account, two workspaces, a collection and a private draft. It exercises
keyboard navigation, themes, profile updates, workspace changes, session refresh
and layout widths from 320 to 1440 CSS pixels. See [frontend](docs/architecture/frontend.md).

## Milestone 8 security checks

After setup, run `make security` for secret detection, dependency audits, lint,
type checks, unit and contract tests, a production web build and the PostgreSQL suite.
Then run `make dev` and `make test-browser` with Chromium on PATH. These checks create
local test accounts and exercise the running development stack.
See [security controls and verification](docs/architecture/security.md).

## CI and cloud deployment

GitHub Actions verifies pull requests and pushes to main. A manually dispatched
release runs checks before deploying to Render and Vercel with Supabase.
See [production configuration and rollback](docs/deployment.md).
