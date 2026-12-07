-- +goose Up
SET search_path = mai, pg_catalog;
-- PostgreSQL requires an UPDATE privilege for SELECT FOR UPDATE.
-- The immutable trigger still rejects all attempts to change an order.
GRANT UPDATE(id) ON orders TO mai_app;
GRANT INSERT, UPDATE(starts_at, ends_at) ON time_slots TO mai_app;

-- The installer records the data set once. Later starts keep server data intact.
CREATE TABLE installation (
    singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
    dataset text NOT NULL CHECK (dataset IN ('empty','demo')),
    installed_at timestamptz NOT NULL DEFAULT now()
);
-- goose creates its version table only when migrations are applied by goose.
-- +goose StatementBegin
DO $$ BEGIN
    IF to_regclass('mai.goose_db_version') IS NOT NULL THEN
        GRANT SELECT ON goose_db_version TO mai_app;
    END IF;
END $$;
-- +goose StatementEnd
