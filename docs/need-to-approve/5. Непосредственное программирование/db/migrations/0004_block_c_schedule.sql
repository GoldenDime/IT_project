-- 0004. Block C: schedule and attendance (FT-10..FT-15).
SET search_path = mai;

-- 9. Teacher ----------------------------------------------------------------
CREATE TABLE teachers (
    id        integer      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name varchar(255) NOT NULL,
    email     varchar(255),
    mai_code  varchar(50),
    user_id   bigint       REFERENCES users (id) ON DELETE RESTRICT,
    CONSTRAINT teachers_mai_code_key UNIQUE (mai_code),
    CONSTRAINT teachers_user_id_key  UNIQUE (user_id),
    CONSTRAINT teachers_email_lower  CHECK (email = lower(email))
);
-- Without a MAI code the normalised full name is the natural key of the
-- import; it also serves the link lookup (FT-10).
CREATE UNIQUE INDEX teachers_fio_without_code_key ON teachers (normalize_fio(full_name))
    WHERE mai_code IS NULL;
CREATE INDEX teachers_fio_idx ON teachers (normalize_fio(full_name));

-- A linked user must have the teacher role (FT-10).
CREATE FUNCTION teachers_check_user_role() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.user_id IS NOT NULL AND NOT has_role(NEW.user_id, 'teacher') THEN
        RAISE EXCEPTION 'user % has no teacher role', NEW.user_id USING ERRCODE = 'MA005';
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER teachers_check_user_role BEFORE INSERT OR UPDATE OF user_id ON teachers
    FOR EACH ROW EXECUTE FUNCTION teachers_check_user_role();

-- Link rule (FT-10, Patrick's decisions of 18.10 and 12.11.2026).
-- Returns the linked teacher id or NULL.
CREATE FUNCTION link_teacher(p_user bigint) RETURNS integer
LANGUAGE plpgsql SECURITY DEFINER SET search_path = mai, pg_temp AS $$
DECLARE
    u   users%ROWTYPE;
    tid integer;
    cnt integer;
BEGIN
    SELECT * INTO u FROM users WHERE id = p_user;
    IF NOT FOUND OR NOT has_role(p_user, 'teacher') THEN
        RETURN NULL;
    END IF;
    SELECT id INTO tid FROM teachers WHERE user_id = p_user;
    IF FOUND THEN
        RETURN tid;                                    -- already linked
    END IF;
    -- Rule 1: the schedule record has an e-mail; full name AND e-mail match.
    SELECT min(id), count(*) INTO tid, cnt FROM teachers
     WHERE user_id IS NULL AND email IS NOT NULL
       AND email = u.email
       AND normalize_fio(full_name) = normalize_fio(u.full_name);
    IF cnt <> 1 THEN
        tid := NULL;
        -- Rule 2: no e-mail; the full name is unique among ALL teacher records.
        SELECT min(id), count(*) INTO tid, cnt FROM teachers
         WHERE normalize_fio(full_name) = normalize_fio(u.full_name);
        IF cnt <> 1 OR EXISTS (SELECT 1 FROM teachers
                                WHERE id = tid AND (email IS NOT NULL OR user_id IS NOT NULL)) THEN
            RETURN NULL;                               -- rule 3: manual linking
        END IF;
    END IF;
    PERFORM set_config('app.reason', 'auto_link', true);   -- tells metrics it was automatic
    UPDATE teachers SET user_id = p_user WHERE id = tid;
    PERFORM set_config('app.reason', '', true);
    RETURN tid;
END $$;

-- Run after every schedule import (FT-11): tries all unlinked teacher accounts.
CREATE FUNCTION link_all_teachers() RETURNS integer
LANGUAGE plpgsql SECURITY DEFINER SET search_path = mai, pg_temp AS $$
DECLARE
    r      record;
    linked integer := 0;
BEGIN
    FOR r IN SELECT ur.user_id FROM user_roles ur JOIN roles ro ON ro.id = ur.role_id
              WHERE ro.code = 'teacher'
                AND NOT EXISTS (SELECT 1 FROM teachers t WHERE t.user_id = ur.user_id)
    LOOP
        IF link_teacher(r.user_id) IS NOT NULL THEN
            linked := linked + 1;
        END IF;
    END LOOP;
    RETURN linked;
END $$;

-- Granting the teacher role links the account; revoking it unlinks (FT-10).
CREATE FUNCTION user_roles_teacher_link() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = mai, pg_temp AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        IF (SELECT code FROM roles WHERE id = NEW.role_id) = 'teacher' THEN
            PERFORM link_teacher(NEW.user_id);
        END IF;
    ELSIF (SELECT code FROM roles WHERE id = OLD.role_id) = 'teacher' THEN
        UPDATE teachers SET user_id = NULL WHERE user_id = OLD.user_id;
    END IF;
    RETURN NULL;
END $$;

CREATE TRIGGER user_roles_teacher_link AFTER INSERT OR DELETE ON user_roles
    FOR EACH ROW EXECUTE FUNCTION user_roles_teacher_link();

-- 10. Subject ---------------------------------------------------------------
CREATE TABLE subjects (
    id   integer      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name varchar(255) NOT NULL,
    CONSTRAINT subjects_name_key UNIQUE (name)
);

-- 11. Time slot («Пара») ----------------------------------------------------
CREATE TABLE time_slots (
    slot_no   smallint PRIMARY KEY,
    starts_at time     NOT NULL,
    ends_at   time     NOT NULL,
    CONSTRAINT time_slots_no_range   CHECK (slot_no BETWEEN 1 AND 10),
    CONSTRAINT time_slots_order      CHECK (ends_at > starts_at),
    CONSTRAINT time_slots_starts_key UNIQUE (starts_at)  -- import maps site time by start
);

-- 12. Lesson ----------------------------------------------------------------
CREATE TABLE lessons (
    id          bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    lesson_date date        NOT NULL,
    kind        lesson_kind NOT NULL,
    room        varchar(30),
    mai_code    varchar(50),
    teacher_id  integer     NOT NULL REFERENCES teachers (id)        ON DELETE RESTRICT,
    subject_id  integer     NOT NULL REFERENCES subjects (id)        ON DELETE RESTRICT,
    slot_no     smallint    NOT NULL REFERENCES time_slots (slot_no) ON DELETE RESTRICT,
    CONSTRAINT lessons_mai_code_key UNIQUE (mai_code),
    -- also the index for «teacher's schedule for a day» (FT-12)
    CONSTRAINT lessons_teacher_date_slot_key UNIQUE (teacher_id, lesson_date, slot_no)
);
-- Import horizon and metrics by period.
CREATE INDEX lessons_date_idx ON lessons (lesson_date);
CREATE INDEX lessons_subject_id_idx ON lessons (subject_id);

-- 13. Group on lesson -------------------------------------------------------
CREATE TABLE lesson_groups (
    lesson_id bigint  NOT NULL REFERENCES lessons (id) ON DELETE CASCADE,
    group_id  integer NOT NULL REFERENCES groups (id)  ON DELETE RESTRICT,
    PRIMARY KEY (lesson_id, group_id)
);
-- Student's lessons, attendance by group (FT-14, metrics).
CREATE INDEX lesson_groups_group_idx ON lesson_groups (group_id, lesson_id);

-- Every lesson has at least one group: checked at COMMIT, because the import
-- inserts the lesson first and its groups next (FT-11).
CREATE FUNCTION lessons_check_has_group() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    v_lesson bigint;
BEGIN
    IF TG_TABLE_NAME = 'lessons' THEN
        v_lesson := NEW.id;
    ELSE
        v_lesson := OLD.lesson_id;
    END IF;
    IF EXISTS (SELECT 1 FROM lessons WHERE id = v_lesson)
       AND NOT EXISTS (SELECT 1 FROM lesson_groups WHERE lesson_id = v_lesson) THEN
        RAISE EXCEPTION 'lesson % has no groups', v_lesson USING ERRCODE = 'MA006';
    END IF;
    RETURN NULL;
END $$;

CREATE CONSTRAINT TRIGGER lessons_has_group AFTER INSERT ON lessons
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lessons_check_has_group();
CREATE CONSTRAINT TRIGGER lesson_groups_not_last AFTER DELETE ON lesson_groups
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lessons_check_has_group();

-- A marked lesson keeps teacher, date, slot and subject (FT-11).
CREATE FUNCTION lessons_guard_marked() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF (NEW.teacher_id, NEW.lesson_date, NEW.slot_no, NEW.subject_id)
           IS DISTINCT FROM (OLD.teacher_id, OLD.lesson_date, OLD.slot_no, OLD.subject_id)
       AND EXISTS (SELECT 1 FROM attendances WHERE lesson_id = OLD.id)
       AND NOT is_privileged() THEN
        RAISE EXCEPTION 'lesson % is already marked and cannot be moved', OLD.id USING ERRCODE = 'MA007';
    END IF;
    RETURN NEW;
END $$;

-- 14. Attendance ------------------------------------------------------------
CREATE TABLE attendances (
    id         bigint            GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    status     attendance_status NOT NULL,
    marked_at  timestamptz       NOT NULL DEFAULT now(),
    lesson_id  bigint            NOT NULL,
    group_id   integer           NOT NULL,
    student_id bigint            NOT NULL REFERENCES students (id) ON DELETE RESTRICT,
    CONSTRAINT attendances_lesson_group_fkey FOREIGN KEY (lesson_id, group_id)
        REFERENCES lesson_groups (lesson_id, group_id) ON DELETE RESTRICT,
    -- BP-8; also the marking-list index and the upsert arbiter (FT-13)
    CONSTRAINT attendances_lesson_student_key UNIQUE (lesson_id, student_id)
);
-- Student's attendance and history (FT-7, FT-14).
CREATE INDEX attendances_student_idx ON attendances (student_id);

CREATE TRIGGER lessons_guard_marked BEFORE UPDATE ON lessons
    FOR EACH ROW EXECUTE FUNCTION lessons_guard_marked();

-- Attendance guard (BP-1, BP-5, BP-7, FT-13, FT-15):
--  * only the lesson's teacher marks, from the slot start till midnight;
--    administrators may mark at any time;
--  * the group is the student's current group (checked on insert only);
--  * nobody marks himself, in any role;
--  * lesson, group and student never change; a status that did not change
--    is a no-op (repeated submission does not touch the row).
CREATE FUNCTION attendances_guard() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    l record;
BEGIN
    SELECT le.lesson_date, ts.starts_at, t.user_id AS teacher_user
      INTO l
      FROM lessons le
      JOIN time_slots ts ON ts.slot_no = le.slot_no
      JOIN teachers t    ON t.id = le.teacher_id
     WHERE le.id = NEW.lesson_id;

    IF TG_OP = 'UPDATE' THEN
        IF (NEW.lesson_id, NEW.group_id, NEW.student_id)
               IS DISTINCT FROM (OLD.lesson_id, OLD.group_id, OLD.student_id) THEN
            RAISE EXCEPTION 'lesson, group and student of an attendance are immutable' USING ERRCODE = 'MA090';
        END IF;
        IF NEW.status = OLD.status THEN
            RETURN NULL;                                -- nothing changed
        END IF;
    END IF;

    IF NOT is_privileged() THEN
        IF l.teacher_user IS DISTINCT FROM app_user_id() THEN
            RAISE EXCEPTION 'only the teacher of the lesson can mark it' USING ERRCODE = 'MA010';
        END IF;
        IF now() < msk(l.lesson_date, l.starts_at) THEN
            RAISE EXCEPTION 'the lesson has not started yet' USING ERRCODE = 'MA011';
        END IF;
        IF now() >= lock_at(l.lesson_date) THEN
            RAISE EXCEPTION 'attendance is locked after midnight of the lesson day' USING ERRCODE = 'MA012';
        END IF;
        NEW.marked_at := now();
    ELSIF TG_OP = 'UPDATE' AND NEW.marked_at = OLD.marked_at THEN
        NEW.marked_at := now();
    END IF;

    IF TG_OP = 'INSERT' THEN
        IF NEW.group_id IS DISTINCT FROM (SELECT group_id FROM students WHERE id = NEW.student_id) THEN
            RAISE EXCEPTION 'attendance group must be the current group of the student' USING ERRCODE = 'MA013';
        END IF;
        IF l.teacher_user = NEW.student_id THEN
            RAISE EXCEPTION 'nobody can mark himself' USING ERRCODE = 'MA014';
        END IF;
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER attendances_guard BEFORE INSERT OR UPDATE ON attendances
    FOR EACH ROW EXECUTE FUNCTION attendances_guard();

CREATE TRIGGER attendances_no_delete BEFORE DELETE ON attendances
    FOR EACH ROW EXECUTE FUNCTION deny_modification();

CREATE TRIGGER audit AFTER INSERT OR UPDATE OR DELETE ON teachers
    FOR EACH ROW EXECUTE FUNCTION audit_row('id');
CREATE TRIGGER audit AFTER INSERT OR UPDATE OR DELETE ON subjects
    FOR EACH ROW EXECUTE FUNCTION audit_row('id');
CREATE TRIGGER audit AFTER INSERT OR UPDATE OR DELETE ON time_slots
    FOR EACH ROW EXECUTE FUNCTION audit_row('slot_no');
CREATE TRIGGER audit AFTER INSERT OR UPDATE OR DELETE ON lessons
    FOR EACH ROW EXECUTE FUNCTION audit_row('id');
CREATE TRIGGER audit AFTER INSERT OR UPDATE OR DELETE ON lesson_groups
    FOR EACH ROW EXECUTE FUNCTION audit_row('lesson_id', 'group_id');
CREATE TRIGGER audit AFTER INSERT OR UPDATE OR DELETE ON attendances
    FOR EACH ROW EXECUTE FUNCTION audit_row('id');
