-- Bootstrap: run once per PostgreSQL cluster by a superuser (not a migration:
-- roles are cluster-wide objects). Passwords are set separately from secrets,
-- never committed.

CREATE ROLE mai_owner    NOLOGIN;                       -- owns every schema object
CREATE ROLE mai_migrator LOGIN IN ROLE mai_owner;       -- runs migrations and seeds
CREATE ROLE mai_app      LOGIN;                         -- the Go server
CREATE ROLE mai_admin    NOLOGIN;                       -- group of DB administrators
CREATE ROLE mai_report   LOGIN;                         -- read-only access to metric views
CREATE ROLE mai_backup   LOGIN IN ROLE pg_read_all_data;   -- pg_dump only
-- A personal administrator login, one per person:
-- CREATE ROLE admin_ivanov LOGIN IN ROLE mai_admin;

CREATE DATABASE mai_points
    OWNER mai_owner
    ENCODING 'UTF8'
    LOCALE_PROVIDER icu
    ICU_LOCALE 'ru-RU'
    TEMPLATE template0;

\connect mai_points
REVOKE ALL ON DATABASE mai_points FROM PUBLIC;
GRANT CONNECT ON DATABASE mai_points TO mai_migrator, mai_app, mai_admin, mai_report, mai_backup;
ALTER DATABASE mai_points SET timezone = 'Europe/Moscow';
ALTER DATABASE mai_points SET search_path = mai;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
CREATE SCHEMA mai AUTHORIZATION mai_owner;
