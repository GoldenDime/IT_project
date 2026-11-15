-- +goose Up
-- PostgreSQL technical layer for Go business services.
-- Fresh installation under mai_owner. See db/README.md.
SET search_path = mai, pg_catalog;

CREATE TYPE lesson_kind AS ENUM ('lecture', 'practice', 'lab');
CREATE TYPE attendance_status AS ENUM ('present', 'absent');
CREATE TYPE order_event_type AS ENUM ('placed', 'issued', 'cancelled', 'returned');
CREATE TYPE operation_type AS ENUM (
    'attendance_award', 'attendance_reversal', 'order_purchase', 'order_cancel', 'order_refund'
);

CREATE TABLE parameters (
    code varchar(50) PRIMARY KEY,
    value varchar(255) NOT NULL,
    CHECK (CASE code
        WHEN 'points_per_lesson' THEN value ~ '^[1-9][0-9]{0,3}$'
        WHEN 'email_domains' THEN value ~ '^[a-z0-9.-]+(,[a-z0-9.-]+)*$'
        WHEN 'return_days' THEN value ~ '^[0-9]{1,3}$'
        WHEN 'code_window_minutes' THEN value ~ '^([1-9]|[1-5][0-9]|60)$'
        ELSE false END)
);
CREATE TABLE users (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email varchar(255) NOT NULL UNIQUE,
    password_hash varchar(255) NOT NULL,
    full_name varchar(150) NOT NULL,
    is_active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now(),
    must_change_password boolean NOT NULL DEFAULT false,
    consent_at timestamptz,
    consent_version varchar(20),
    CHECK (email = lower(email) AND email ~ '^[^@\s]+@[a-z0-9.-]+$'),
    CHECK (char_length(full_name) BETWEEN 2 AND 150),
    CHECK (full_name ~ '^[А-Яа-яЁёA-Za-z -]+$'),
    CHECK (btrim(password_hash) <> ''),
    CHECK ((consent_at IS NULL) = (consent_version IS NULL)),
    CHECK (consent_version IS NULL OR btrim(consent_version) <> ''),
    CHECK (must_change_password OR consent_at IS NOT NULL)
);
CREATE TABLE roles (
    id smallint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code varchar(20) NOT NULL UNIQUE CHECK (code IN ('teacher', 'shop', 'admin')),
    name varchar(100) NOT NULL
);
CREATE TABLE user_roles (
    user_id bigint NOT NULL REFERENCES users ON DELETE RESTRICT,
    role_id smallint NOT NULL REFERENCES roles ON DELETE RESTRICT,
    assigned_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, role_id)
);
CREATE INDEX user_roles_role_idx ON user_roles(role_id);
CREATE TABLE audit_log (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    table_name varchar(63) NOT NULL,
    record_id varchar(100) NOT NULL,
    old_value jsonb,
    new_value jsonb,
    changed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    user_id bigint REFERENCES users ON DELETE RESTRICT,
    db_user name NOT NULL DEFAULT session_user,
    CHECK (old_value IS NOT NULL OR new_value IS NOT NULL)
);
CREATE INDEX audit_log_record_idx ON audit_log(table_name, record_id, changed_at);
CREATE INDEX audit_log_changed_idx ON audit_log USING brin(changed_at);
CREATE TABLE faculties (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name varchar(255) NOT NULL UNIQUE,
    mai_code varchar(50) UNIQUE
);
CREATE TABLE groups (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    number varchar(30) NOT NULL UNIQUE,
    course smallint NOT NULL CHECK (course BETWEEN 1 AND 6),
    faculty_id integer NOT NULL REFERENCES faculties ON DELETE RESTRICT
);
CREATE INDEX groups_faculty_course_idx ON groups(faculty_id, course);
CREATE TABLE students (
    id bigint PRIMARY KEY REFERENCES users ON DELETE RESTRICT,
    group_id integer NOT NULL REFERENCES groups ON DELETE RESTRICT
);
CREATE INDEX students_group_idx ON students(group_id);
CREATE TABLE balances (
    student_id bigint PRIMARY KEY REFERENCES students ON DELETE RESTRICT,
    value bigint NOT NULL DEFAULT 0,
    updated_at timestamptz NOT NULL DEFAULT now(),
    checked_at timestamptz
);
CREATE TABLE teachers (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name varchar(255) NOT NULL,
    email varchar(255),
    mai_code varchar(50) UNIQUE,
    user_id bigint UNIQUE REFERENCES users ON DELETE RESTRICT,
    CHECK (email = lower(email))
);
CREATE TABLE subjects (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name varchar(255) NOT NULL UNIQUE
);
CREATE TABLE time_slots (
    slot_no smallint PRIMARY KEY CHECK (slot_no BETWEEN 1 AND 10),
    starts_at time NOT NULL UNIQUE,
    ends_at time NOT NULL,
    CHECK (ends_at > starts_at)
);
CREATE TABLE lessons (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    lesson_date date NOT NULL,
    kind lesson_kind NOT NULL,
    room varchar(30),
    mai_code varchar(50) UNIQUE,
    teacher_id integer NOT NULL REFERENCES teachers ON DELETE RESTRICT,
    subject_id integer NOT NULL REFERENCES subjects ON DELETE RESTRICT,
    slot_no smallint NOT NULL REFERENCES time_slots ON DELETE RESTRICT,
    attendance_submitted_at timestamptz,
    attendance_version bigint NOT NULL DEFAULT 0 CHECK (attendance_version >= 0),
    creation_xid xid8 NOT NULL DEFAULT pg_current_xact_id(),
    UNIQUE (teacher_id, lesson_date, slot_no)
);
CREATE INDEX lessons_date_idx ON lessons(lesson_date);
CREATE INDEX lessons_subject_idx ON lessons(subject_id);
CREATE TABLE lesson_groups (
    lesson_id bigint NOT NULL REFERENCES lessons ON DELETE CASCADE,
    group_id integer NOT NULL REFERENCES groups ON DELETE RESTRICT,
    PRIMARY KEY (lesson_id, group_id)
);
CREATE INDEX lesson_groups_group_idx ON lesson_groups(group_id, lesson_id);
CREATE TABLE attendances (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    status attendance_status NOT NULL,
    marked_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    lesson_id bigint NOT NULL,
    group_id integer NOT NULL,
    student_id bigint NOT NULL REFERENCES students ON DELETE RESTRICT,
    FOREIGN KEY (lesson_id, group_id) REFERENCES lesson_groups ON DELETE RESTRICT,
    UNIQUE (lesson_id, student_id)
);
CREATE INDEX attendances_student_idx ON attendances(student_id);
CREATE TABLE products (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name varchar(100) NOT NULL CHECK (btrim(name) <> ''),
    description varchar(2000) NOT NULL DEFAULT '',
    photo_path varchar(255) NOT NULL DEFAULT 'no-photo.png',
    price integer NOT NULL CHECK (price > 0),
    stock integer NOT NULL CHECK (stock >= 0),
    on_sale boolean NOT NULL DEFAULT true
);
CREATE TABLE orders (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    pickup_code char(6) NOT NULL UNIQUE CHECK (pickup_code ~ '^[A-HJKMNP-Z2-9]{6}$'),
    purchase_price integer NOT NULL CHECK (purchase_price > 0),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    student_id bigint NOT NULL REFERENCES students ON DELETE RESTRICT,
    product_id integer NOT NULL REFERENCES products ON DELETE RESTRICT
);
CREATE INDEX orders_student_idx ON orders(student_id, created_at DESC, id DESC);
CREATE INDEX orders_product_idx ON orders(product_id);
CREATE TABLE order_events (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id bigint NOT NULL REFERENCES orders ON DELETE RESTRICT,
    event_type order_event_type NOT NULL,
    revision integer NOT NULL CHECK (revision > 0),
    occurred_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    user_id bigint NOT NULL REFERENCES users ON DELETE RESTRICT,
    UNIQUE (order_id, event_type),
    UNIQUE (order_id, revision)
);
CREATE INDEX order_events_time_idx ON order_events(event_type, occurred_at);
CREATE TABLE operations (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    type operation_type NOT NULL,
    student_id bigint NOT NULL REFERENCES students ON DELETE RESTRICT,
    attendance_id bigint REFERENCES attendances ON DELETE RESTRICT,
    order_id bigint REFERENCES orders ON DELETE RESTRICT,
    user_id bigint REFERENCES users ON DELETE RESTRICT,
    db_user name NOT NULL DEFAULT session_user,
    idempotency_key uuid NOT NULL,
    original_operation_id bigint UNIQUE REFERENCES operations ON DELETE RESTRICT,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    creation_xid xid8 NOT NULL DEFAULT pg_current_xact_id(),
    UNIQUE (id, student_id),
    CHECK (num_nonnulls(attendance_id, order_id) = 1),
    CHECK ((type IN ('attendance_award', 'attendance_reversal')) = (attendance_id IS NOT NULL)),
    CHECK ((type IN ('attendance_reversal', 'order_cancel', 'order_refund')) = (original_operation_id IS NOT NULL))
);
CREATE UNIQUE INDEX operations_user_key ON operations(user_id, idempotency_key) WHERE user_id IS NOT NULL;
CREATE UNIQUE INDEX operations_db_key ON operations(db_user, idempotency_key) WHERE user_id IS NULL;
CREATE UNIQUE INDEX operations_order_purchase_key ON operations(order_id) WHERE type = 'order_purchase';
CREATE INDEX operations_attendance_idx ON operations(attendance_id);
CREATE INDEX operations_student_idx ON operations(student_id, created_at DESC, id DESC);
CREATE INDEX operations_order_idx ON operations(order_id);
CREATE TABLE ledger (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    operation_id bigint NOT NULL,
    student_id bigint NOT NULL REFERENCES students ON DELETE RESTRICT,
    amount bigint NOT NULL CHECK (amount <> 0),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    FOREIGN KEY (operation_id, student_id) REFERENCES operations(id, student_id) ON DELETE RESTRICT
);
CREATE INDEX ledger_operation_idx ON ledger(operation_id);
CREATE INDEX ledger_student_idx ON ledger(student_id, id);
CREATE TABLE sessions (
    token_hash bytea PRIMARY KEY CHECK (octet_length(token_hash) = 32),
    user_id bigint NOT NULL REFERENCES users ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL,
    last_seen_at timestamptz NOT NULL DEFAULT now(),
    CHECK (expires_at > created_at)
);
CREATE INDEX sessions_user_idx ON sessions(user_id);
CREATE INDEX sessions_expiry_idx ON sessions(expires_at);

-- One current code per address and purpose, including retained rate-limit state.
-- No users FK: registration codes exist before their accounts. No audit trigger.
CREATE TABLE auth_codes (
    email varchar(255) NOT NULL,
    purpose text NOT NULL CHECK (purpose IN ('registration', 'password_reset')),
    code_mac bytea NOT NULL CHECK (octet_length(code_mac) = 32),
    issued_at timestamptz NOT NULL,
    expires_at timestamptz NOT NULL,
    consumed_at timestamptz,
    code_failures smallint NOT NULL DEFAULT 0 CHECK (code_failures BETWEEN 0 AND 5),
    failure_window_start timestamptz,
    failure_window_end timestamptz,
    window_failures smallint NOT NULL DEFAULT 0 CHECK (window_failures BETWEEN 0 AND 5),
    PRIMARY KEY (email, purpose),
    CHECK (email = lower(email) AND email = btrim(email) AND email ~ '^[^@\s]+@[a-z0-9.-]+$'),
    CHECK (expires_at > issued_at),
    CHECK (consumed_at IS NULL OR consumed_at >= issued_at),
    CHECK (
        (failure_window_start IS NULL AND failure_window_end IS NULL AND window_failures = 0)
        OR
        (failure_window_start IS NOT NULL AND failure_window_end IS NOT NULL
         AND failure_window_end > failure_window_start AND window_failures BETWEEN 1 AND 5)
    )
);
