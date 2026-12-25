#!/bin/sh
set -eu
psql -v ON_ERROR_STOP=1 --username postgres --dbname researchrag <<'SQL'
\getenv api_password APP_PASSWORD
\getenv auth_password AUTH_PASSWORD
CREATE EXTENSION vector;
CREATE ROLE researchrag LOGIN PASSWORD :'api_password';
CREATE ROLE auth_admin LOGIN PASSWORD :'auth_password';
CREATE SCHEMA auth AUTHORIZATION auth_admin;
ALTER ROLE auth_admin SET search_path TO auth;
SQL
