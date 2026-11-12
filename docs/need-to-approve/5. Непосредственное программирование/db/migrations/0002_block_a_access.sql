-- 0002. Block A: access and service tables (FT-1..FT-4, FT-9).
SET search_path = mai;

-- 3. Parameter (created first: users read P-2 on insert) --------------------
CREATE TABLE parameters (
    code  varchar(50)  PRIMARY KEY,
    value varchar(255) NOT NULL,
    CONSTRAINT parameters_code_known CHECK (code IN
        ('points_per_lesson', 'email_domains', 'return_days', 'code_window_minutes')),
    CONSTRAINT parameters_value_format CHECK (CASE code
        WHEN 'points_per_lesson'   THEN value ~ '^[1-9][0-9]{0,3}$'            -- P-1: 1..9999
        WHEN 'email_domains'       THEN value ~ '^[a-z0-9.-]+(,[a-z0-9.-]+)*$' -- P-2: non-empty list
        WHEN 'return_days'         THEN value ~ '^[0-9]{1,3}$'                 -- P-3: 0..999
        WHEN 'code_window_minutes' THEN value ~ '^([1-9]|[1-5][0-9]|60)$'      -- P-4: 1..60
    END)
);

CREATE FUNCTION param_int(p_code text) RETURNS integer
LANGUAGE sql STABLE AS $$
    SELECT value::integer FROM mai.parameters WHERE code = p_code
$$;

CREATE FUNCTION param_domains() RETURNS text[]
LANGUAGE sql STABLE AS $$
    SELECT string_to_array(value, ',') FROM mai.parameters WHERE code = 'email_domains'
$$;

-- 1. User -------------------------------------------------------------------
CREATE TABLE users (
    id            bigint       GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email         varchar(255) NOT NULL,
    password_hash varchar(255) NOT NULL,
    full_name     varchar(150) NOT NULL,
    is_active     boolean      NOT NULL DEFAULT true,
    created_at    timestamptz  NOT NULL DEFAULT now(),
    consent_at      timestamptz NOT NULL DEFAULT now(),  -- consent to personal data processing (152-FZ)
    consent_version varchar(20) NOT NULL,                -- version of the consent text shown
    CONSTRAINT users_email_key UNIQUE (email),
    CONSTRAINT users_email_format CHECK (email = lower(email) AND email ~ '^[^@\s]+@[a-z0-9.-]+$'),
    CONSTRAINT users_full_name_format CHECK (
        char_length(full_name) BETWEEN 2 AND 150
        AND full_name ~ '^[А-Яа-яЁёA-Za-z -]+$')
);

CREATE FUNCTION users_check_domain() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    -- 'anonymized.invalid' is the placeholder domain of anonymize_user().
    IF split_part(NEW.email, '@', 2) <> ALL (param_domains() || 'anonymized.invalid'::text) THEN
        RAISE EXCEPTION 'email domain % is not allowed', split_part(NEW.email, '@', 2)
            USING ERRCODE = 'MA001';
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER users_check_domain BEFORE INSERT OR UPDATE OF email ON users
    FOR EACH ROW EXECUTE FUNCTION users_check_domain();

-- 2. Role and «has role» ----------------------------------------------------
CREATE TABLE roles (
    id   smallint     GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code varchar(20)  NOT NULL,
    name varchar(100) NOT NULL,
    CONSTRAINT roles_code_key UNIQUE (code),
    CONSTRAINT roles_code_known CHECK (code IN ('teacher', 'shop'))
);

CREATE TABLE user_roles (
    user_id     bigint      NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    role_id     smallint    NOT NULL REFERENCES roles (id) ON DELETE RESTRICT,
    assigned_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, role_id)
);
CREATE INDEX user_roles_role_id_idx ON user_roles (role_id);

CREATE FUNCTION has_role(p_user bigint, p_code text) RETURNS boolean
LANGUAGE sql STABLE AS $$
    SELECT EXISTS (SELECT 1 FROM mai.user_roles ur JOIN mai.roles r ON r.id = ur.role_id
                   WHERE ur.user_id = p_user AND r.code = p_code)
$$;

-- 4. Audit log --------------------------------------------------------------
CREATE TABLE audit_log (
    id         bigint       GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    table_name varchar(63)  NOT NULL,
    record_id  varchar(100) NOT NULL,
    old_value  jsonb,
    new_value  jsonb,
    changed_at timestamptz  NOT NULL DEFAULT now(),
    user_id    bigint       REFERENCES users (id) ON DELETE RESTRICT,
    CONSTRAINT audit_log_has_value CHECK (old_value IS NOT NULL OR new_value IS NOT NULL)
);
CREATE INDEX audit_log_record_idx  ON audit_log (table_name, record_id, changed_at);
CREATE INDEX audit_log_changed_brin ON audit_log USING brin (changed_at);

CREATE TRIGGER audit_log_append_only BEFORE UPDATE OR DELETE ON audit_log
    FOR EACH ROW EXECUTE FUNCTION deny_modification();

-- Generic audit trigger. Arguments: names of the key columns of the table.
-- Runs as owner (SECURITY DEFINER): the app login has no INSERT on audit_log,
-- so nobody can forge or skip a record.
CREATE FUNCTION audit_row() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = mai, pg_temp AS $$
DECLARE
    o   jsonb;
    n   jsonb;
    k   text;
    rid text := '';
    reason text := NULLIF(current_setting('app.reason', true), '');
BEGIN
    -- Balance changes made by the point-movement trigger are already audited
    -- as movements; log only direct changes (reconciliation, manual SQL).
    IF TG_TABLE_NAME = 'balances' AND pg_trigger_depth() > 1 THEN
        RETURN NULL;
    END IF;
    IF TG_OP <> 'INSERT' THEN o := to_jsonb(OLD); END IF;
    IF TG_OP <> 'DELETE' THEN n := to_jsonb(NEW); END IF;
    IF TG_OP = 'UPDATE' AND o = n THEN
        RETURN NULL;                         -- no-op update, nothing to log
    END IF;
    -- Never store password hashes in the log; record only that it changed.
    IF o ? 'password_hash' THEN o := o || '{"password_hash":"***"}'; END IF;
    IF n ? 'password_hash' THEN n := n || '{"password_hash":"***"}'; END IF;
    IF reason IS NOT NULL AND n IS NOT NULL THEN
        n := n || jsonb_build_object('_reason', reason);
    END IF;
    FOREACH k IN ARRAY TG_ARGV LOOP
        rid := rid || CASE WHEN rid = '' THEN '' ELSE ':' END || (coalesce(n, o) ->> k);
    END LOOP;
    INSERT INTO audit_log (table_name, record_id, old_value, new_value, user_id)
    VALUES (TG_TABLE_NAME, rid, o, n, app_user_id());
    RETURN NULL;
END $$;

CREATE TRIGGER audit AFTER INSERT OR UPDATE OR DELETE ON parameters
    FOR EACH ROW EXECUTE FUNCTION audit_row('code');
CREATE TRIGGER audit AFTER INSERT OR UPDATE OR DELETE ON users
    FOR EACH ROW EXECUTE FUNCTION audit_row('id');
CREATE TRIGGER audit AFTER INSERT OR UPDATE OR DELETE ON roles
    FOR EACH ROW EXECUTE FUNCTION audit_row('id');
CREATE TRIGGER audit AFTER INSERT OR UPDATE OR DELETE ON user_roles
    FOR EACH ROW EXECUTE FUNCTION audit_row('user_id', 'role_id');
