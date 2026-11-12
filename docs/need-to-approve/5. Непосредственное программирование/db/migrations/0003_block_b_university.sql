-- 0003. Block B: university (FT-5, FT-6).
SET search_path = mai;

-- 5. Faculty ----------------------------------------------------------------
CREATE TABLE faculties (
    id       integer      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name     varchar(255) NOT NULL,
    mai_code varchar(50),
    CONSTRAINT faculties_name_key UNIQUE (name),
    CONSTRAINT faculties_mai_code_key UNIQUE (mai_code)
);

-- 6. Group ------------------------------------------------------------------
CREATE TABLE groups (
    id         integer     GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    number     varchar(30) NOT NULL,
    course     smallint    NOT NULL,
    faculty_id integer     NOT NULL REFERENCES faculties (id) ON DELETE RESTRICT,
    CONSTRAINT groups_number_key UNIQUE (number),
    CONSTRAINT groups_course_range CHECK (course BETWEEN 1 AND 6)
);
-- Group selection: faculty -> course -> group (FT-5).
CREATE INDEX groups_faculty_course_idx ON groups (faculty_id, course);

-- 7. Student ----------------------------------------------------------------
CREATE TABLE students (
    id       bigint  PRIMARY KEY REFERENCES users (id) ON DELETE RESTRICT,
    group_id integer NOT NULL REFERENCES groups (id) ON DELETE RESTRICT
);
-- Marking list: all students of the lesson groups (FT-13).
CREATE INDEX students_group_id_idx ON students (group_id);

-- 8. Balance ----------------------------------------------------------------
CREATE TABLE balances (
    student_id bigint      PRIMARY KEY REFERENCES students (id) ON DELETE RESTRICT,
    value      integer     NOT NULL DEFAULT 0,
    updated_at timestamptz NOT NULL DEFAULT now(),
    checked_at timestamptz,
    CONSTRAINT balances_value_non_negative CHECK (value >= 0)
);

-- Student rules: only a user with the student e-mail domain, only for
-- himself; the group is changed only by an administrator (FT-5).
CREATE FUNCTION students_guard() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    v_email text;
BEGIN
    IF TG_OP = 'INSERT' THEN
        IF NOT is_privileged() THEN
            IF NEW.id IS DISTINCT FROM app_user_id() THEN
                RAISE EXCEPTION 'a user can select a group only for himself' USING ERRCODE = 'MA002';
            END IF;
            SELECT email INTO v_email FROM users WHERE id = NEW.id;
            IF split_part(v_email, '@', 2) <> (param_domains())[1] THEN
                RAISE EXCEPTION 'only the student e-mail domain may select a group' USING ERRCODE = 'MA003';
            END IF;
        END IF;
    ELSIF NEW.id <> OLD.id THEN
        RAISE EXCEPTION 'students.id is immutable' USING ERRCODE = 'MA090';
    ELSIF NEW.group_id <> OLD.group_id AND NOT is_privileged() THEN
        RAISE EXCEPTION 'only an administrator can change the group' USING ERRCODE = 'MA004';
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER students_guard BEFORE INSERT OR UPDATE ON students
    FOR EACH ROW EXECUTE FUNCTION students_guard();

-- Balance is created with zero in the same transaction as the student (FT-6).
CREATE FUNCTION students_create_balance() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = mai, pg_temp AS $$
BEGIN
    INSERT INTO balances (student_id) VALUES (NEW.id);
    RETURN NULL;
END $$;

CREATE TRIGGER students_create_balance AFTER INSERT ON students
    FOR EACH ROW EXECUTE FUNCTION students_create_balance();

CREATE TRIGGER audit AFTER INSERT OR UPDATE OR DELETE ON faculties
    FOR EACH ROW EXECUTE FUNCTION audit_row('id');
CREATE TRIGGER audit AFTER INSERT OR UPDATE OR DELETE ON groups
    FOR EACH ROW EXECUTE FUNCTION audit_row('id');
CREATE TRIGGER audit AFTER INSERT OR UPDATE OR DELETE ON students
    FOR EACH ROW EXECUTE FUNCTION audit_row('id');
CREATE TRIGGER audit AFTER INSERT OR UPDATE OR DELETE ON balances
    FOR EACH ROW EXECUTE FUNCTION audit_row('student_id');
