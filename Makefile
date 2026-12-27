.PHONY: setup web api lint typecheck test build check

backend = cd apps/backend && uv run --locked
web = pnpm -C apps/web

setup:
	pnpm install --frozen-lockfile
	uv sync --directory apps/backend --locked

web:
	$(web) dev

api:
	$(backend) uvicorn researchrag.main:app --no-access-log --no-proxy-headers --reload

lint:
	$(backend) ruff check .
	$(backend) ruff format --check .
	$(web) lint

typecheck:
	$(backend) mypy src tests
	$(web) typecheck

test:
	$(backend) pytest -q
	$(web) test

build:
	$(web) build

check: lint typecheck test build

compose = docker compose --env-file .local.env
.PHONY: dev down status
.local.env:
	@umask 077; python3 -c 'import secrets; print("\n".join(k+"="+secrets.token_hex(32) for k in ("APP_PASSWORD","ADMIN_PASSWORD","AUTH_PASSWORD","JWT_SECRET")))' > $@

dev: migrate
	$(compose) up --build --wait

down:
	$(compose) down

status:
	$(compose) ps

.PHONY: migrate test-db
migrate test-db: .local.env
	$(compose) up -d --wait postgres mail auth
	$(backend) python local_db.py $(if $(filter test-db,$@),test,migrate)

.PHONY: scan-secrets audit-deps security
scan-secrets:
	bash scripts/scan-secrets.sh

audit-deps:
	bash scripts/audit-dependencies.sh

security: scan-secrets audit-deps check test-db

.PHONY: test-browser
test-browser:
	@set -e; for suite in security auth workspace library frontend; do \
		echo "Running $$suite"; \
		uv run --with playwright python scripts/$${suite}_browser.py; \
	done

# The checks of GitHub on your own machine: docs/LOCAL_TESTING.md
.PHONY: test-scripts images ci-local ci-full
test-scripts:
	python3 -m unittest discover -s scripts -p 'test_*.py'

images:
	bash scripts/build-images.sh
	bash scripts/smoke-images.sh

ci-local: check test-scripts

# A Compose project of its own, so the data of "make dev" stays. Same ports: run "make down" first.
ci-full: export COMPOSE_PROJECT_NAME = researchrag-ci
ci-full:
	$(MAKE) security
	$(MAKE) test-scripts
	$(MAKE) images
	$(MAKE) dev
	$(MAKE) test-browser
	$(MAKE) down
