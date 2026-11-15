-- 0010. Sessions and personal data (TS-5, 152-FZ). Technical table: user sessions. Not an entity of ER v2.0:
-- it holds no business facts, only proof of login. Not audited (a write per
-- request would bloat the log); the only table where rows are deleted.
SET search_path = mai;

CREATE TABLE sessions (
    token_hash   bytea       PRIMARY KEY,                -- SHA-256 of the random token
    user_id      bigint      NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    created_at   timestamptz NOT NULL DEFAULT now(),
    expires_at   timestamptz NOT NULL,
    last_seen_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT sessions_token_hash_len CHECK (octet_length(token_hash) = 32),
    CONSTRAINT sessions_expiry CHECK (expires_at > created_at)
);
CREATE INDEX sessions_user_idx ON sessions (user_id);       -- end all sessions of a user
CREATE INDEX sessions_expires_idx ON sessions (expires_at); -- cleanup of expired

-- Deactivation ends all sessions of the user (FT-2).
CREATE FUNCTION users_end_sessions() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = mai, pg_temp AS $$
BEGIN
    DELETE FROM sessions WHERE user_id = NEW.id;
    RETURN NULL;
END $$;

CREATE TRIGGER users_end_sessions AFTER UPDATE OF is_active ON users
    FOR EACH ROW WHEN (OLD.is_active AND NOT NEW.is_active)
    EXECUTE FUNCTION users_end_sessions();

GRANT SELECT, INSERT, DELETE, UPDATE (last_seen_at, expires_at) ON sessions TO mai_app;
GRANT SELECT, DELETE ON sessions TO mai_admin;

-- Anonymisation of a deactivated user (152-FZ): 3 years after deactivation
-- or on withdrawal of consent. History of points, attendance and orders stays;
-- the change is audited by the users trigger. Run by a DB administrator.
CREATE FUNCTION anonymize_user(p_user bigint) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = mai, pg_temp AS $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM users WHERE id = p_user AND NOT is_active) THEN
        RAISE EXCEPTION 'only a deactivated user can be anonymised' USING ERRCODE = 'MA050';
    END IF;
    UPDATE users
       SET full_name = 'Удалённый пользователь',
           email = md5(email || clock_timestamp()::text) || '@anonymized.invalid',
           password_hash = '!'                     -- matches no hash: login impossible
     WHERE id = p_user;
    UPDATE teachers SET user_id = NULL WHERE user_id = p_user;
    DELETE FROM user_roles WHERE user_id = p_user;
END $$;

GRANT EXECUTE ON FUNCTION anonymize_user(bigint) TO mai_admin;
