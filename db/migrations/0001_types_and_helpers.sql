-- 0001. Enumerated types and helper functions used by every block.
SET search_path = mai;

CREATE TYPE lesson_kind       AS ENUM ('lecture', 'practice', 'lab');
CREATE TYPE attendance_status AS ENUM ('present', 'absent');
CREATE TYPE order_event_type  AS ENUM ('placed', 'issued', 'cancelled', 'returned');

-- Id of the application user on whose behalf the current transaction runs.
-- The server calls set_config('app.user_id', '<id>', true) at the start of
-- every transaction; NULL means a direct change by a DB administrator.
CREATE FUNCTION app_user_id() RETURNS bigint
LANGUAGE sql STABLE AS $$
    SELECT NULLIF(current_setting('app.user_id', true), '')::bigint
$$;

-- True for DB administrators and the migrator: they may bypass time windows
-- (corrections after midnight, historical test data). The application login
-- mai_app is never privileged.
CREATE FUNCTION is_privileged() RETURNS boolean
LANGUAGE sql STABLE AS $$
    SELECT pg_has_role(session_user, 'mai_admin', 'MEMBER')
        OR pg_has_role(session_user, 'mai_owner', 'MEMBER')
$$;

-- Full name normalised for comparison: case, extra spaces, «е/ё» (FT-10).
CREATE FUNCTION normalize_fio(t text) RETURNS text
LANGUAGE sql IMMUTABLE PARALLEL SAFE AS $$
    SELECT lower(regexp_replace(btrim(translate(t, 'Ёё', 'Ее')), '\s+', ' ', 'g'))
$$;

-- Moscow time helpers. Lesson dates and slot times are local Moscow values.
CREATE FUNCTION msk(d date, t time) RETURNS timestamptz
LANGUAGE sql IMMUTABLE PARALLEL SAFE AS $$
    SELECT (d + t) AT TIME ZONE 'Europe/Moscow'
$$;

-- «Midnight of the lesson day» = 00:00 of the next day in Moscow (FT-13, FT-15).
CREATE FUNCTION lock_at(d date) RETURNS timestamptz
LANGUAGE sql IMMUTABLE PARALLEL SAFE AS $$
    SELECT ((d + 1)::timestamp) AT TIME ZONE 'Europe/Moscow'
$$;

-- Academic term label: September–January = autumn, February–August = spring.
CREATE FUNCTION academic_term(d date) RETURNS text
LANGUAGE sql IMMUTABLE PARALLEL SAFE AS $$
    SELECT CASE
        WHEN extract(month FROM d) >= 9 THEN extract(year FROM d)::int || '-autumn'
        WHEN extract(month FROM d) = 1  THEN (extract(year FROM d)::int - 1) || '-autumn'
        ELSE extract(year FROM d)::int || '-spring'
    END
$$;

-- Generic guard for append-only tables: UPDATE/DELETE only by the owner role
-- (emergency maintenance by the migrator), never by the app or administrators.
CREATE FUNCTION deny_modification() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF pg_has_role(session_user, 'mai_owner', 'MEMBER') THEN
        RETURN CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
    END IF;
    RAISE EXCEPTION '% on % is not allowed', TG_OP, TG_TABLE_NAME
        USING ERRCODE = 'MA090';
END $$;
