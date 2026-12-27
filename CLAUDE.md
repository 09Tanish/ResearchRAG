# ResearchRAG: working notes

`docs/architecture/README.md` explains the services, `docs/deployment.md` the release.

- `release.yml` deploys only when it is started by hand on `main`. Never start it without the owner's approval.
- `supabase-install.yml` changes the schema of the real database. It starts by hand only, and only the owner starts it.
- Row-level security decides who sees what. A change of a table needs a migration and a test in `make test-db`.
- `scripts/scan-secrets.sh` never prints what it finds. Keep it so.

## Test locally first (since 27 December 2026)
The owner has used up the GitHub minutes of the account and paused hosted checks for all projects. **Until the owner says that they may run again:**
- Start, repeat or trigger no GitHub Actions run. Before every push, read the triggers in `.github/workflows/`. If the push would start a run, keep the
  commit here and give the owner a git bundle. Never use `[skip ci]` to get around a check.
- Do not merge, force-push, change billing or branch protection, register runners, or deploy.
- Test with `make ci-local` before a commit, and `make ci-full` before you call work finished. The database tests skip themselves without
  `make test-db`: say so, and never report them as passed.
- Never remove or weaken a test to save time. How it works, and what is not covered: `docs/LOCAL_TESTING.md`.
