#!/bin/sh
# Runs once when the Postgres volume is first initialised.
# One database, one schema per service, one least-privilege login role per service.
# The `audit` schema is owned by auth_svc (it runs the audit migration); the other
# services may only INSERT/SELECT there. An UPDATE/DELETE trigger (see the auth
# migration) makes audit rows append-only for everyone.
set -eu

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
  CREATE ROLE auth_svc       LOGIN PASSWORD '${AUTH_DB_PASSWORD}';
  CREATE ROLE session_svc    LOGIN PASSWORD '${SESSION_DB_PASSWORD}';
  CREATE ROLE attendance_svc LOGIN PASSWORD '${ATTENDANCE_DB_PASSWORD}';
  CREATE ROLE academic_svc   LOGIN PASSWORD '${ACADEMIC_DB_PASSWORD}';

  REVOKE ALL ON SCHEMA public FROM PUBLIC;

  CREATE SCHEMA auth       AUTHORIZATION auth_svc;
  CREATE SCHEMA session    AUTHORIZATION session_svc;
  CREATE SCHEMA attendance AUTHORIZATION attendance_svc;
  CREATE SCHEMA academic   AUTHORIZATION academic_svc;
  CREATE SCHEMA audit      AUTHORIZATION auth_svc;

  GRANT USAGE ON SCHEMA audit TO session_svc, attendance_svc, academic_svc;
  ALTER DEFAULT PRIVILEGES FOR ROLE auth_svc IN SCHEMA audit
    GRANT SELECT, INSERT ON TABLES TO session_svc, attendance_svc, academic_svc;
EOSQL
