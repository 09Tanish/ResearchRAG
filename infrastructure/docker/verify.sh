#!/bin/sh
# Only run on an isolated local development stack. Stops services briefly.
set -eu
compose() { docker compose --env-file .local.env "$@"; }
probe() {
    curl -sS -o /dev/null -w '%{http_code}' "http://127.0.0.1:8000/health/$1"
}
check() {
    test "$(probe live)" = 200
    test "$(probe ready)" = "$1"
}
database_id() {
    compose exec -T postgres psql -U postgres -Atc 'SELECT system_identifier FROM pg_control_system()'
}

compose up --wait --no-build
check 200
id=$(database_id)
test -n "$id"
distance=$(compose exec -T postgres sh -c 'PGPASSWORD=$APP_PASSWORD psql -h 127.0.0.1 -U researchrag -At' <<'SQL'
SELECT '[1,0]'::vector <=> '[0,1]'::vector;
SQL
)
test "$distance" = 1
echo "Authenticated vector distance passed"
trap 'compose up --no-build --wait' EXIT
for service in auth postgres; do
    compose stop "$service"
    check 503
    compose up --no-build --wait
    check 200
    echo "$service outage and recovery passed"
done
compose down
compose up --no-build --wait
test "$id" = "$(database_id)"
check 200
curl -fsS http://127.0.0.1:3000/ | grep -q ResearchRAG
trap - EXIT
echo "Recreation and persistence passed"
