-- +goose Up
-- PostgreSQL technical layer for Go business services.
-- Fresh installation under mai_owner. See db/README.md.
SET search_path = mai, pg_catalog;

-- Technical immutability, independent of application roles and business states.
-- +goose StatementBegin
CREATE FUNCTION deny_modification() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'history is immutable' USING ERRCODE = '55000';
END $$;
-- +goose StatementEnd

-- +goose StatementBegin
CREATE FUNCTION protect_history() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    mutable_columns text[] := TG_ARGV;
BEGIN
    IF TG_TABLE_NAME = 'lesson_groups' AND TG_OP = 'INSERT' THEN
        IF NOT EXISTS (SELECT 1 FROM lessons WHERE id = NEW.lesson_id
                         AND creation_xid = pg_current_xact_id()) THEN
            RAISE EXCEPTION 'lesson groups are fixed by the creating transaction'
                USING ERRCODE = '55000';
        END IF;
        RETURN NEW;
    END IF;
    IF TG_OP = 'DELETE' OR
       (to_jsonb(OLD) - mutable_columns) IS DISTINCT FROM (to_jsonb(NEW) - mutable_columns) THEN
        RAISE EXCEPTION 'historical identity is immutable' USING ERRCODE = '55000';
    END IF;
    IF TG_TABLE_NAME = 'lessons' THEN
        IF OLD.attendance_submitted_at IS NOT NULL
           AND OLD.attendance_submitted_at IS DISTINCT FROM NEW.attendance_submitted_at THEN
            RAISE EXCEPTION 'first submission time is immutable' USING ERRCODE = '55000';
        END IF;
    END IF;
    RETURN NEW;
END $$;
-- +goose StatementEnd

-- Go locks balances before inserting ledger. No business amount/role checks here.
-- +goose StatementBegin
CREATE FUNCTION ledger_apply() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = mai, pg_temp AS $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM operations WHERE id = NEW.operation_id
                     AND creation_xid = pg_current_xact_id()) THEN
        RAISE EXCEPTION 'entries belong to the operation creating transaction'
            USING ERRCODE = '55000';
    END IF;
    UPDATE balances SET value = value + NEW.amount, updated_at = clock_timestamp()
     WHERE student_id = NEW.student_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'ledger requires an existing balance'
            USING ERRCODE = '23503', CONSTRAINT = 'ledger_balance_required';
    END IF;
    RETURN NULL;
END $$;
-- +goose StatementEnd

-- +goose StatementBegin
CREATE FUNCTION audit_row() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = mai, pg_temp AS $$
DECLARE
    old_data jsonb;
    new_data jsonb;
    changed_fields jsonb;
    row_key text := '';
    key_name text;
    actor bigint := nullif(current_setting('app.user_id', true), '')::bigint;
    reason text := nullif(current_setting('app.reason', true), '');
BEGIN
    IF TG_OP <> 'INSERT' THEN old_data := to_jsonb(OLD); END IF;
    IF TG_OP <> 'DELETE' THEN new_data := to_jsonb(NEW); END IF;
    IF TG_OP = 'UPDATE' AND old_data = new_data THEN RETURN NULL; END IF;
    -- Updating only the check timestamp does not represent a balance correction.
    IF TG_TABLE_NAME = 'balances' AND TG_OP = 'UPDATE'
       AND (old_data - 'checked_at') = (new_data - 'checked_at') THEN RETURN NULL; END IF;
    SELECT jsonb_agg(field ORDER BY field) INTO changed_fields
      FROM (SELECT jsonb_object_keys(coalesce(old_data, '{}'::jsonb)
                                   || coalesce(new_data, '{}'::jsonb)) AS field) fields
     WHERE (old_data -> field) IS DISTINCT FROM (new_data -> field);
    FOREACH key_name IN ARRAY TG_ARGV LOOP
        row_key := row_key || CASE WHEN row_key = '' THEN '' ELSE ':' END
                   || (coalesce(new_data, old_data) ->> key_name);
    END LOOP;
    -- Never store personal values, password material or internal transaction IDs.
    old_data := old_data - ARRAY['full_name', 'email', 'password_hash', 'creation_xid'];
    new_data := new_data - ARRAY['full_name', 'email', 'password_hash', 'creation_xid'];
    IF new_data IS NOT NULL THEN
        new_data := new_data || jsonb_build_object('_changed_fields', changed_fields);
        IF reason IS NOT NULL THEN new_data := new_data || jsonb_build_object('_reason', reason); END IF;
    ELSE
        old_data := old_data || jsonb_build_object('_changed_fields', changed_fields);
        IF reason IS NOT NULL THEN old_data := old_data || jsonb_build_object('_reason', reason); END IF;
    END IF;
    INSERT INTO audit_log(table_name, record_id, old_value, new_value, user_id, db_user)
    VALUES (TG_TABLE_NAME, row_key, old_data, new_data, actor, session_user);
    RETURN NULL;
END $$;
-- +goose StatementEnd

CREATE TRIGGER ledger_balance AFTER INSERT ON ledger
    FOR EACH ROW EXECUTE FUNCTION ledger_apply();
CREATE TRIGGER attendance_identity BEFORE UPDATE OR DELETE ON attendances
    FOR EACH ROW EXECUTE FUNCTION protect_history('status', 'marked_at');
CREATE TRIGGER lesson_history BEFORE UPDATE OR DELETE ON lessons
    FOR EACH ROW EXECUTE FUNCTION protect_history('attendance_submitted_at', 'attendance_version');
CREATE TRIGGER lesson_groups_history BEFORE INSERT OR UPDATE OR DELETE ON lesson_groups
    FOR EACH ROW EXECUTE FUNCTION protect_history();

-- +goose StatementBegin
DO $$
DECLARE table_name text;
BEGIN
    FOREACH table_name IN ARRAY ARRAY['audit_log', 'operations', 'ledger', 'orders', 'order_events'] LOOP
        EXECUTE format('CREATE TRIGGER immutable BEFORE UPDATE OR DELETE ON %I FOR EACH ROW EXECUTE FUNCTION deny_modification()', table_name);
    END LOOP;
    FOREACH table_name IN ARRAY ARRAY['users', 'roles', 'faculties', 'groups', 'students', 'teachers',
        'subjects', 'lessons', 'attendances', 'products', 'orders', 'order_events', 'operations', 'ledger'] LOOP
        EXECUTE format('CREATE TRIGGER audit AFTER INSERT OR UPDATE OR DELETE ON %I FOR EACH ROW EXECUTE FUNCTION audit_row(''id'')', table_name);
    END LOOP;
END $$;
-- +goose StatementEnd
CREATE TRIGGER audit AFTER INSERT OR UPDATE OR DELETE ON parameters FOR EACH ROW EXECUTE FUNCTION audit_row('code');
CREATE TRIGGER audit AFTER INSERT OR UPDATE OR DELETE ON user_roles FOR EACH ROW EXECUTE FUNCTION audit_row('user_id', 'role_id');
CREATE TRIGGER audit AFTER INSERT OR UPDATE OR DELETE ON balances FOR EACH ROW EXECUTE FUNCTION audit_row('student_id');
CREATE TRIGGER audit AFTER INSERT OR UPDATE OR DELETE ON time_slots FOR EACH ROW EXECUTE FUNCTION audit_row('slot_no');
CREATE TRIGGER audit AFTER INSERT OR UPDATE OR DELETE ON lesson_groups FOR EACH ROW EXECUTE FUNCTION audit_row('lesson_id', 'group_id');
