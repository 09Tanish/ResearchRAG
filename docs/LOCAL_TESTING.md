# Test on your own machine

| Command | |
| --- | --- |
| `make ci-local` | **Level 1**, before every commit: lint, types, tests without a database, build, tests of the scripts |
| `make ci-full` | **Level 2**, before a merge: the job `verify` of GitHub |

Both stop at the first failure and end with a code other than 0. You need Node.js 24 with pnpm, uv, Docker and Chromium. On Windows use WSL, because the scripts are written for bash.

`make ci-full` runs in this order: search for secrets, audit of the packages, lint, types, tests, build, PostgreSQL authorization tests, tests of the scripts, production images with a
start of each, the development stack, five browser journeys. It has a Compose project of its own, `researchrag-ci`, so the data of `make dev` stays. Both use the same ports, so run `make down` first.
At the end its containers stop. Its volumes with invented accounts stay until you remove them:

```bash
COMPOSE_PROJECT_NAME=researchrag-ci docker compose --env-file .local.env down --volumes
```

## Different from GitHub
- GitHub starts with an empty database every time. Here the volumes of the last run are used again.
- `make test` alone skips the database tests. `make test-db` and `make ci-full` run them.
- The deployment and the check of the Supabase logins need passwords that only GitHub has. Never repeat them on your own machine.

## On GitHub
The repository is public, so its runs cost no minutes of the account. In December they would have been 23 minutes (measured, each job rounded up), and nothing was checked twice.
One change: a newer commit of a pull request stops the older run. Runs of `main` are never stopped, because they may deploy.

**Still needs a check there:** one run of the changed workflow for a pull request. **Not yet run on GitHub.**

## Results of 27 December 2026
On a Linux machine, commit `a60f6a0`: `main` of 27 December (`20ce6e1`) with these files. `make ci-full` ended without an error:

| Check | Result |
| --- | --- |
| Secrets in files and history, known vulnerabilities | None found |
| Lint, format, types, web build | Passed |
| Backend tests without a database | 21 passed. The other 22 need the database and are in the next line |
| The same 22 with PostgreSQL 16 and row-level security | 22 passed |
| Web tests | 9 passed |
| Production images | Built, start, and pass their checks |
| Browser suites in Chromium | All passed |

Not checked: the versions of Node.js that GitHub uses. This machine had 22, and the project asks for 24. The web image was built with 24.
