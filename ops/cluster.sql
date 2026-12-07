\set ON_ERROR_STOP on
\getenv app_pass APP_PASS
\getenv migrator_pass MIGRATOR_PASS
\getenv operator_pass OPERATOR_PASS
\getenv report_pass REPORT_PASS
SELECT 'CREATE ROLE mai_owner NOLOGIN'
WHERE NOT EXISTS (
    SELECT FROM pg_roles WHERE rolname = 'mai_owner'
) \gexec
SELECT 'CREATE ROLE mai_admin NOLOGIN'
WHERE NOT EXISTS (
    SELECT FROM pg_roles WHERE rolname = 'mai_admin'
) \gexec
SELECT 'CREATE ROLE mai_report LOGIN'
WHERE NOT EXISTS (
    SELECT FROM pg_roles WHERE rolname = 'mai_report'
) \gexec
SELECT 'CREATE ROLE mai_app LOGIN'
WHERE NOT EXISTS (
    SELECT FROM pg_roles WHERE rolname = 'mai_app'
) \gexec
SELECT 'CREATE ROLE mai_migrator LOGIN IN ROLE mai_owner'
WHERE NOT EXISTS (
    SELECT FROM pg_roles WHERE rolname = 'mai_migrator'
) \gexec
SELECT 'CREATE ROLE local_operator LOGIN IN ROLE mai_admin'
WHERE NOT EXISTS (
    SELECT FROM pg_roles WHERE rolname = 'local_operator'
) \gexec
ALTER ROLE mai_report LOGIN PASSWORD :'report_pass';
ALTER ROLE mai_app PASSWORD :'app_pass';
ALTER ROLE mai_migrator PASSWORD :'migrator_pass';
ALTER ROLE local_operator PASSWORD :'operator_pass';
SELECT $$
    CREATE DATABASE mai_points
        OWNER mai_owner
        ENCODING 'UTF8'
        LOCALE_PROVIDER icu
        ICU_LOCALE 'ru-RU'
        TEMPLATE template0
$$
WHERE NOT EXISTS (
    SELECT FROM pg_database WHERE datname = 'mai_points'
) \gexec
\connect mai_points
BEGIN;
REVOKE ALL ON DATABASE mai_points FROM PUBLIC;
GRANT CONNECT ON DATABASE mai_points TO mai_migrator, mai_app, mai_admin, mai_report;
ALTER DATABASE mai_points SET timezone='Europe/Moscow';
ALTER DATABASE mai_points SET search_path=mai;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
CREATE SCHEMA IF NOT EXISTS mai AUTHORIZATION mai_owner;
COMMIT;
