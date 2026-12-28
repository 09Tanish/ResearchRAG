# Production release

Use GitHub Actions, Vercel, Render and one Supabase project per environment.
The public Next.js application calls Render and Supabase from its server.
Only the API holds runtime database credentials. No production account is needed
to run pull request checks. Check provider limits and Vercel Hobby eligibility
before use. A sleeping Render instance can exceed the web request timeout.
Warm it through readiness before demos. Free services offer no uptime guarantee.

## Prepare Supabase

Use a new project. Enable pgvector and ensure both database roles can resolve
the extension schema. Keep rr outside the exposed Data API schemas. Follow
[database prerequisites](../apps/backend/migrations/README) and
[session requirements](architecture/identity.md). Provision these roles with
separate randomly generated passwords through secure administration.

- researchrag is the LOGIN runtime role without elevated privileges, ownership,
  inherited application roles or BYPASSRLS.
- rr_migrator is NOLOGIN and owns schema rr.
  Before Alembic, provision the private predicate from
  [session_guard.sql](../apps/backend/session_guard.sql) as postgres in a transaction.
  Use a fresh private rr_auth schema. Revoke schema and function access from
  anon, authenticated, service_role, researchrag and rr_release before commit.
  Only rr_migrator should have USAGE and EXECUTE among these application roles.
  Keep rr_auth outside the Data API. Never change policies on auth.sessions.
  If already provisioned, verify owner, search path and permissions instead of rerunning.
- rr_release is a dedicated LOGIN with permission to SET ROLE rr_migrator.
  Use a direct connection or session pooler. Check the active role, TLS certificate
  verification and extension visibility before running Alembic. Stop if provider
  ownership rules prevent the required grants or policy.

Use ES256 signing with the matching P-256 public PEM, a publishable key and
confirmation and recovery email templates containing {{ .Token }}. Configure the
canonical HTTPS site URL and SMTP. Never send a private signing key to either app.

## Configure hosts

Import render.yaml as a Blueprint in Render. Keep automatic deployments off.
The first provisioning build can precede migrations and fail readiness. Apply
the initial schema with the release role before exposing traffic. Set values
through the dashboard. RESEARCHRAG_DATABASE_URL uses postgresql+asyncpg,
the researchrag login, URL-encoded password and ?ssl=verify-full. Set both
RESEARCHRAG_AUTH_URL and RESEARCHRAG_JWT_ISSUER to the project's HTTPS origin
plus /auth/v1. Set RESEARCHRAG_AUTH_API_KEY to the sb_publishable_ key and
RESEARCHRAG_JWT_PUBLIC_KEY to the multiline public PEM. The readiness probe
checks PostgreSQL, pgvector, audit table access and the Auth gateway.

Link Vercel to this repository with project root apps/web, files outside root
enabled for workspace resolution and Node 24. Use pnpm from the root packageManager
field. Confirm Git auto-deploy is disabled per vercel.json. Set APP_ORIGIN to
the canonical web origin and API_URL to Render's origin, both HTTPS without
trailing slashes. AUTH_URL and AUTH_API_KEY match the API's Auth URL and publishable
key. Keep these server-side. Never prefix credentials with NEXT_PUBLIC_.

## Release and recovery

1. Require the verify job on main. Create a GitHub production environment restricted
   to main with required reviewers and prevent self-review. Protect workflow edits.
   Store secrets MIGRATION_DATABASE_URL, RENDER_TOKEN and VERCEL_TOKEN only there.
   Use a postgresql+psycopg URL for rr_release ending in
   ?sslmode=verify-full&sslrootcert=system with a publicly trusted server certificate.
   Set environment variables RENDER_SERVICE_ID, VERCEL_TEAM_ID, VERCEL_PROJECT_ID,
   API_URL and APP_ORIGIN. Scope provider access to the intended projects.
2. Confirm a restorable database backup and backward-compatible migrations.
   Dispatch ResearchRAG on main. Verify reruns all checks. Approve the exact SHA.
   The release checks inputs, upgrades Alembic, requests that commit on Render,
   waits for readiness, then deploys the same source to Vercel and checks the home page.
   Provider builds use the selected source commit. They rebuild dependencies from locks.
3. Confirm provider commit IDs, /health/ready, anonymous 401 on /api/v1/me,
   OTP login, Secure HttpOnly cookies, two-account isolation and logout using
   dedicated test identities. Never run the local Mailpit suite against production.
4. On failure inspect provider status before retrying. Restore the previous Vercel
   production deployment and Render release as needed. Keep additive migrations
   in place. Use a reviewed forward fix or tested backup restore for data changes.
   Rotate exposed secrets at their source and update the affected environment.

## Local rehearsal

Run make setup, make security, make dev and make test-browser. Run
`python -m unittest discover -s scripts -p 'test_*.py'` for mocked provider tests.
Run `bash scripts/build-images.sh` then `bash scripts/smoke-images.sh` for
non-root production container startup with disposable configuration. The standalone
web container provides a local packaging check. Vercel uses its native Next.js build.

## Read-only Supabase verification before migration

In GitHub Settings → Environments, create `supabase-check` and restrict deployments
to the selected branch `main`. Save the raw passwords as environment secrets
`RR_RUNTIME_PASSWORD` (researchrag) and `RR_RELEASE_PASSWORD` (rr_release).
Use separate passwords. Never use the postgres login. The checker targets the
tan09 session pooler in Ireland. Review the destination before changing projects.

In Actions choose **Verify Supabase logins**, then **Run workflow** on main.
Each step gets only its own password. The script checks TLS identity, PostgreSQL
privileges, pgvector and the private session predicate in read-only transactions.
No schema is applied. Remove the two temporary secrets after verification.
The separate ResearchRAG release workflow can deploy production services.

The session pooler check uses verify-full and the public Supabase Root 2021 CA
from [Supabase CLI v2.39.2](https://github.com/supabase/cli/blob/v2.39.2/internal/db/diff/templates/prod-ca-2021.crt).
Its SHA-256 fingerprint is
`807025AD50D4ED219D2C9C7D299C004F824EB00CF7F65AFEF607D07B72E6CAFA`.
Check the dashboard certificate before rotation or expiry on 26 April 2031.

## Installation through revision 0011

Run **Install Supabase schema 0011** manually on main with the same two
supabase-check secrets before retiring them. Restrict that environment to main.
This workflow targets the configured Ireland pooler and never calls Render or Vercel.
Both read-only role checks must pass. An unversioned rr schema must be empty.
Alembic runs inside one transaction with a migration lock. The job verifies the
revision, table ownership, policies, RLS and invalid session rejection before
commit and again through a new transaction. Revision 0010 upgrades to 0011. Revision 0011 is
verified without replaying migrations. Other versioned states stop for review.

The next step uses two randomly generated synthetic rr.users profiles visible
to the separate runtime connection. It never creates Supabase Auth accounts.
Workspace and document writes roll back. The release role deletes only the
two matching profile ID and subject pairs and checks cleanup. If the runner
is forcibly terminated after profile creation, inspect orphaned profiles
named "isolation probe" before retrying. Do not delete by display name.
A failed runtime check after commit leaves the schema installed. Stop before
deployment and investigate. Run the login and isolation checks again after fixes.

## Verify authentication before Render

The Verify Supabase logins workflow validates the public JWKS and displays the
PEM in its summary. Check the active key in Supabase before configuring the API.
For an end-to-end check, use a fresh team mailbox, enable confirmation, and set
both email templates to include the numeric OTP. Run in a private terminal from
the repository root with uv installed.

    uv run --project apps/backend --locked python scripts/live_auth.py

This creates one test user, sends two emails, waits one minute between flows
and verifies tokens with the same code as the API. It checks the live session
predicate before and after logout, rolling back profile writes. Enter values
only at the local prompts. Never share credentials or codes in chat. Remove the
test account in Supabase Auth after the test, including on failure. A successful
public-key check alone does not authorize a release.

### Staged Auth verification in Actions

Restrict the supabase-check environment to main and use the manual Verify
Supabase Auth workflow on main. Keep RR_RUNTIME_PASSWORD in that environment.
Set SUPABASE_PUBLISHABLE_KEY, RR_TEST_EMAIL (a fresh, authorized test inbox)
and RR_TEST_PASSWORD (unique random 24+ characters). Use only environment
secrets, never workflow inputs, for these values and the short-lived codes.

1. Run check to validate configuration without sending email.
2. Run signup once. Save the emailed numeric code as RR_TEST_OTP.
3. Run confirm. After confirmation, refresh, logout and sign-in checks, this
   requests the recovery email. Replace RR_TEST_OTP with its code.
4. Run reset to check the original login, recovery, password change, old
   password rejection and session revocation. The new password is discarded.
5. Delete the test user in Supabase and remove the temporary secrets.
   If a stage fails, inspect the Auth logs before repeating an email request.
