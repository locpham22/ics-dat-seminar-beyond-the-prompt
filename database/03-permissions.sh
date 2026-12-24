#!/bin/sh
set -eu
# Runs only during initialization. Password is passed to psql as a quoted variable.
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  --set=reader_password="$AGENT_DB_PASSWORD" <<'SQL'
CREATE ROLE lab_reader LOGIN PASSWORD :'reader_password' NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
REVOKE TEMP ON DATABASE :"DBNAME" FROM PUBLIC;
GRANT USAGE ON SCHEMA demo TO lab_reader;
GRANT SELECT ON demo.orders, demo.refunds TO lab_reader;
ALTER ROLE lab_reader SET search_path = demo, pg_catalog;
ALTER ROLE lab_reader SET default_transaction_read_only = on;
ALTER ROLE lab_reader SET statement_timeout = '3s';
SQL
