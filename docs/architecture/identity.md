# Identity boundary

The web server handles POST /session. Form requests must match APP_ORIGIN.
Configure APP_ORIGIN as the exact HTTPS origin without a trailing slash in
production. HTTPS uses Secure cookies with the __Host- prefix. API_URL and
AUTH_URL are server-side destinations. Use TLS for remote services and configure
AUTH_API_KEY only for a gateway that requires a publishable key. Configure
confirmation and recovery templates to send {{ .Token }} for OTP verification.
The local Compose profile uses the web server's /code-template and Mailpit.

FastAPI accepts Bearer tokens on GET and PATCH /api/v1/me. The response contains
id (the internal UUID) and display_name. PATCH accepts only display_name (1–80
trimmed characters). Invalid credentials return 401, validation failures 422
and missing verification configuration 503. Profile responses disable caching.

Configure RESEARCHRAG_JWT_ISSUER exactly as issued. Production requires
RESEARCHRAG_JWT_ALGORITHM set to ES256 or RS256 and the matching trusted PEM
in RESEARCHRAG_JWT_PUBLIC_KEY. Rotate this static key through deployment
configuration. Only one verification key is supported at a time. Local Compose
uses HS256 with a generated secret. The token header never selects the algorithm.
Do not switch identity providers in an existing database without migrating
profile subjects. The database assumes one trusted issuer.

Revision 0010 replaces the original direct session query with the private
rr_auth.session_is_active(subject_id, sid) predicate. Provision it before upgrading.
Only rr_migrator needs execution rights. Keep both application roles away from
auth.sessions. Downgrading to 0009 restores a query that requires direct access
and will break authentication on managed Supabase.
rr.resolve_actor checks the session ID, subject and session end before creating
or returning a profile. The API sets the actor transaction-locally with no
workspace selected. Future workspace endpoints must bind a workspace inside
that transaction and enforce active membership. Sign-out is checked on the next
request. Requests already in progress can finish.
