-- +goose Up
-- Who and when last changed a parameter (П-1…П-4).
-- updated_by is NULL for values written by the reference seed or technical SQL.
SET search_path = mai, pg_catalog;

ALTER TABLE parameters
    ADD COLUMN updated_by bigint REFERENCES users (id),
    ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now();

COMMENT ON COLUMN parameters.updated_by IS 'Administrator who last changed the value via /api/v1/admin/parameters; NULL for seed';
COMMENT ON COLUMN parameters.updated_at IS 'Time of the last change';
