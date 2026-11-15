-- 0005. Block D: point movements, balance maintenance, accrual for attendance
-- (FT-6, FT-7, FT-8, FT-16). The order basis is added by 0006.
SET search_path = mai;

-- 15. Point movement ----------------------------------------------------------
CREATE TABLE point_movements (
    id             bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    amount         integer     NOT NULL,
    created_at     timestamptz NOT NULL DEFAULT now(),
    cancelled_at   timestamptz,
    attendance_id  bigint      REFERENCES attendances (id)     ON DELETE RESTRICT,
    compensates_id bigint      REFERENCES point_movements (id) ON DELETE RESTRICT,
    CONSTRAINT point_movements_amount_non_zero CHECK (amount <> 0),
    CONSTRAINT point_movements_cancel_after_create CHECK (cancelled_at >= created_at),
    CONSTRAINT point_movements_compensation_basis CHECK (compensates_id IS NULL OR attendance_id IS NOT NULL),
    CONSTRAINT point_movements_compensates_once UNIQUE (compensates_id),
    -- At most one active movement per attendance. Deferred to COMMIT, because a
    -- correction inserts the compensation BEFORE cancelling the accrual
    -- (the balance CHECK is checked after every statement, FT-16 step 4).
    -- A partial UNIQUE index cannot be deferred; an exclusion constraint can.
    CONSTRAINT point_movements_one_active_per_attendance
        EXCLUDE USING btree (attendance_id WITH =) WHERE (cancelled_at IS NULL)
        DEFERRABLE INITIALLY DEFERRED
);
-- All movements of an attendance, including cancelled (history, corrections).
CREATE INDEX point_movements_attendance_idx ON point_movements (attendance_id);

CREATE TRIGGER point_movements_no_delete BEFORE DELETE ON point_movements
    FOR EACH ROW EXECUTE FUNCTION deny_modification();

-- Balance change by delta; the balance CHECK rejects a negative result (BP-10, BP-22).
CREATE FUNCTION apply_balance(p_student bigint, p_delta integer, p_at timestamptz) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = mai, pg_temp AS $$
BEGIN
    UPDATE balances SET value = value + p_delta, updated_at = p_at
     WHERE student_id = p_student;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'student % has no balance', p_student USING ERRCODE = 'MA020';
    END IF;
END $$;

-- Movement rules (BP-1, BP-9, BP-19, BP-23):
--  * insert: never already cancelled; attendance basis: positive amount, not
--    to the lesson's own teacher; a compensation refers to an accrual of the
--    same attendance; order basis: amount = -purchase price;
--  * update: only cancelled_at, only from NULL to a time.
CREATE FUNCTION point_movements_guard() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    v_teacher_user bigint;
    v_student      bigint;
    c              point_movements%ROWTYPE;
BEGIN
    IF TG_OP = 'UPDATE' THEN
        IF (NEW.id, NEW.amount, NEW.created_at, NEW.attendance_id, NEW.compensates_id, to_jsonb(NEW) -> 'order_id')
               IS DISTINCT FROM
           (OLD.id, OLD.amount, OLD.created_at, OLD.attendance_id, OLD.compensates_id, to_jsonb(OLD) -> 'order_id') THEN
            RAISE EXCEPTION 'only cancelled_at of a movement can change' USING ERRCODE = 'MA090';
        END IF;
        IF OLD.cancelled_at IS NOT NULL THEN
            RAISE EXCEPTION 'a cancelled movement cannot be restored or re-cancelled' USING ERRCODE = 'MA021';
        END IF;
        RETURN NEW;
    END IF;

    IF NEW.cancelled_at IS NOT NULL THEN
        RAISE EXCEPTION 'a movement cannot be inserted already cancelled' USING ERRCODE = 'MA021';
    END IF;
    IF NOT is_privileged() AND pg_trigger_depth() = 1 THEN
        NEW.created_at := now();
    END IF;

    IF NEW.attendance_id IS NOT NULL THEN
        IF NEW.amount <= 0 THEN
            RAISE EXCEPTION 'accrual for attendance must be positive (no penalties)' USING ERRCODE = 'MA022';
        END IF;
        SELECT t.user_id, a.student_id INTO v_teacher_user, v_student
          FROM attendances a
          JOIN lessons le ON le.id = a.lesson_id
          JOIN teachers t ON t.id = le.teacher_id
         WHERE a.id = NEW.attendance_id;
        IF v_teacher_user = v_student THEN
            RAISE EXCEPTION 'nobody can award points to himself' USING ERRCODE = 'MA014';
        END IF;
        IF NEW.compensates_id IS NOT NULL THEN
            SELECT * INTO c FROM point_movements WHERE id = NEW.compensates_id;
            IF c.attendance_id IS DISTINCT FROM NEW.attendance_id OR c.compensates_id IS NOT NULL THEN
                RAISE EXCEPTION 'a compensation must refer to an accrual of the same attendance' USING ERRCODE = 'MA023';
            END IF;
        END IF;
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER point_movements_guard BEFORE INSERT OR UPDATE ON point_movements
    FOR EACH ROW EXECUTE FUNCTION point_movements_guard();

-- Student of a movement, taken from its basis (3NF: no student column).
-- Redefined in 0006 when the order basis appears.
CREATE FUNCTION movement_student(m point_movements) RETURNS bigint
LANGUAGE sql STABLE AS $$
    SELECT student_id FROM mai.attendances WHERE id = m.attendance_id
$$;

-- The balance changes in the same transaction as the movement (FT-6).
CREATE FUNCTION point_movements_apply() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = mai, pg_temp AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        PERFORM apply_balance(movement_student(NEW), NEW.amount, NEW.created_at);
    ELSIF OLD.cancelled_at IS NULL AND NEW.cancelled_at IS NOT NULL THEN
        PERFORM apply_balance(movement_student(NEW), -NEW.amount, NEW.cancelled_at);
    END IF;
    RETURN NULL;
END $$;

CREATE TRIGGER point_movements_apply AFTER INSERT OR UPDATE OF cancelled_at ON point_movements
    FOR EACH ROW EXECUTE FUNCTION point_movements_apply();

-- Accrual for attendance (FT-16). Lives in the DB, so a correction by an
-- administrator after midnight recalculates points by the same rules (FT-15).
CREATE FUNCTION attendances_accrue() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = mai, pg_temp AS $$
DECLARE
    v_p1      integer := param_int('points_per_lesson');
    v_new_id  bigint;
    v_balance integer;
    acc       point_movements%ROWTYPE;
BEGIN
    IF TG_OP = 'INSERT' THEN
        IF NEW.status = 'present' THEN                                   -- step 1
            INSERT INTO point_movements (amount, created_at, attendance_id)
            VALUES (v_p1, NEW.marked_at, NEW.id);
        END IF;                                                          -- step 2: nothing
        RETURN NULL;
    END IF;

    IF NEW.status = OLD.status THEN                                      -- step 5
        RETURN NULL;
    END IF;

    IF NEW.status = 'present' THEN                                       -- step 3
        INSERT INTO point_movements (amount, created_at, attendance_id)
        VALUES (v_p1, NEW.marked_at, NEW.id)
        RETURNING id INTO v_new_id;
        -- then cancel the active compensation, if any
        UPDATE point_movements SET cancelled_at = NEW.marked_at
         WHERE attendance_id = NEW.id AND cancelled_at IS NULL AND id <> v_new_id;
    ELSE                                                                 -- step 4
        SELECT * INTO acc FROM point_movements
         WHERE attendance_id = NEW.id AND cancelled_at IS NULL AND compensates_id IS NULL;
        IF FOUND THEN
            SELECT value INTO v_balance FROM balances
             WHERE student_id = NEW.student_id FOR UPDATE;
            IF v_balance < acc.amount THEN
                INSERT INTO point_movements (amount, created_at, attendance_id, compensates_id)
                VALUES (acc.amount - v_balance, NEW.marked_at, NEW.id, acc.id);
            END IF;
            UPDATE point_movements SET cancelled_at = NEW.marked_at WHERE id = acc.id;
        END IF;
    END IF;
    RETURN NULL;
END $$;

CREATE TRIGGER attendances_accrue AFTER INSERT OR UPDATE OF status ON attendances
    FOR EACH ROW EXECUTE FUNCTION attendances_accrue();

CREATE TRIGGER audit AFTER INSERT OR UPDATE OR DELETE ON point_movements
    FOR EACH ROW EXECUTE FUNCTION audit_row('id');
