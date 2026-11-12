-- 0007. Balance reconciliation and views for the application (FT-6, FT-7,
-- FT-10, FT-12, FT-14, FT-19).
SET search_path = mai;

-- Movement with its student and kind, derived from the basis. UNION ALL of
-- the two bases (not a COALESCE of two LEFT JOINs), so that a filter
-- «student_id = X» is pushed into both branches and uses the student indexes
-- of attendances and orders instead of scanning all movements.
CREATE VIEW v_movements AS
SELECT m.id, m.amount, m.created_at, m.cancelled_at, m.attendance_id, m.order_id, m.compensates_id,
       a.student_id,
       CASE WHEN m.compensates_id IS NOT NULL THEN 'correction' ELSE 'attendance' END AS kind
  FROM point_movements m JOIN attendances a ON a.id = m.attendance_id
UNION ALL
SELECT m.id, m.amount, m.created_at, m.cancelled_at, m.attendance_id, m.order_id, m.compensates_id,
       o.student_id, 'order' AS kind
  FROM point_movements m JOIN orders o ON o.id = m.order_id;

-- Reconciliation (FT-6). Called by the server job every 5 minutes, each call
-- in its own transaction. Candidates are found without locks; every candidate
-- is re-checked under the balance row lock (the same lock purchase and
-- accrual take), so a concurrent movement is never mistaken for a mismatch.
-- The correction is audited by the audit trigger with _reason = reconcile.
CREATE FUNCTION reconcile_balances()
RETURNS TABLE (student_id bigint, was integer, should_be integer)
LANGUAGE plpgsql SECURITY DEFINER SET search_path = mai, pg_temp AS $$
DECLARE
    r       record;
    v_value integer;
    v_sum   integer;
BEGIN
    PERFORM set_config('app.reason', 'reconcile', true);
    FOR r IN
        SELECT b.student_id
          FROM balances b
          LEFT JOIN (SELECT vm.student_id, sum(vm.amount) AS total
                       FROM v_movements vm WHERE vm.cancelled_at IS NULL
                      GROUP BY vm.student_id) s ON s.student_id = b.student_id
         WHERE b.value <> coalesce(s.total, 0)
    LOOP
        SELECT value INTO v_value FROM balances b WHERE b.student_id = r.student_id FOR UPDATE;
        SELECT coalesce(sum(amount), 0) INTO v_sum
          FROM v_movements vm WHERE vm.student_id = r.student_id AND vm.cancelled_at IS NULL;
        IF v_value <> v_sum THEN
            UPDATE balances b SET value = v_sum, updated_at = now(), checked_at = now()
             WHERE b.student_id = r.student_id;
            student_id := r.student_id; was := v_value; should_be := v_sum;
            RETURN NEXT;
        END IF;
    END LOOP;
    PERFORM set_config('app.reason', '', true);
END $$;

-- Lesson with derived marking status (FT-12).
CREATE VIEW v_lessons AS
SELECT le.id, le.lesson_date, le.slot_no, ts.starts_at, ts.ends_at, le.kind, le.room,
       le.teacher_id, t.user_id AS teacher_user_id, le.subject_id, s.name AS subject_name,
       (SELECT string_agg(g.number, ', ' ORDER BY g.number)
          FROM lesson_groups lg JOIN groups g ON g.id = lg.group_id
         WHERE lg.lesson_id = le.id) AS group_numbers,
       CASE WHEN now() >= lock_at(le.lesson_date) THEN 'locked'
            WHEN EXISTS (SELECT 1 FROM attendances a WHERE a.lesson_id = le.id) THEN 'marked'
            ELSE 'not_marked' END AS mark_status
  FROM lessons le
  JOIN time_slots ts ON ts.slot_no = le.slot_no
  JOIN teachers   t  ON t.id = le.teacher_id
  JOIN subjects   s  ON s.id = le.subject_id;

-- Current order status = last event (FT-18, FT-19).
CREATE VIEW v_orders AS
SELECT o.id, o.pickup_code, o.purchase_price, o.student_id, o.product_id,
       p.name AS product_name, u.full_name AS student_name, g.number AS group_number,
       placed.occurred_at AS placed_at,
       last.event_type    AS status,
       last.occurred_at   AS status_at
  FROM orders o
  JOIN products p ON p.id = o.product_id
  JOIN users    u ON u.id = o.student_id
  JOIN students st ON st.id = o.student_id
  JOIN groups   g ON g.id = st.group_id
  JOIN order_events placed ON placed.order_id = o.id AND placed.event_type = 'placed'
  JOIN LATERAL (SELECT e.event_type, e.occurred_at FROM order_events e
                 WHERE e.order_id = o.id ORDER BY e.occurred_at DESC, e.id DESC LIMIT 1) last ON true;

-- Points history with explanations (FT-7).
CREATE VIEW v_point_history AS
SELECT vm.id, vm.student_id, vm.amount, vm.created_at, vm.cancelled_at, vm.kind,
       CASE vm.kind
         WHEN 'attendance' THEN format('Посещение: %s, %s, %s-я пара', s.name, to_char(le.lesson_date, 'DD.MM'), le.slot_no)
         WHEN 'correction' THEN format('Исправление отметки: %s, %s', s.name, to_char(le.lesson_date, 'DD.MM'))
         ELSE format('Покупка: %s, код %s', p.name, o.pickup_code)
       END AS description,
       CASE WHEN vm.cancelled_at IS NULL THEN NULL
            WHEN vm.kind <> 'order' THEN 'отметка исправлена'
            WHEN EXISTS (SELECT 1 FROM order_events e WHERE e.order_id = o.id AND e.event_type = 'returned')
                 THEN 'товар возвращён'
            ELSE 'заказ отменён' END AS cancel_reason
  FROM v_movements vm
  LEFT JOIN attendances a ON a.id = vm.attendance_id
  LEFT JOIN lessons    le ON le.id = a.lesson_id
  LEFT JOIN subjects    s ON s.id = le.subject_id
  LEFT JOIN orders      o ON o.id = vm.order_id
  LEFT JOIN products    p ON p.id = o.product_id;

-- Student's attendance with points (FT-14).
CREATE VIEW v_student_attendance AS
SELECT a.id, a.student_id, le.lesson_date, academic_term(le.lesson_date) AS term,
       le.slot_no, s.name AS subject_name, le.kind, a.status,
       coalesce((SELECT sum(m.amount) FROM point_movements m
                  WHERE m.attendance_id = a.id AND m.cancelled_at IS NULL), 0) AS points
  FROM attendances a
  JOIN lessons  le ON le.id = a.lesson_id
  JOIN subjects s  ON s.id = le.subject_id;

-- Teacher accounts without a schedule record, for manual linking (FT-10).
CREATE VIEW v_unlinked_teacher_accounts AS
SELECT u.id AS user_id, u.full_name, u.email, ur.assigned_at,
       (SELECT count(*) FROM teachers t
         WHERE normalize_fio(t.full_name) = normalize_fio(u.full_name)) AS same_name_records
  FROM users u
  JOIN user_roles ur ON ur.user_id = u.id
  JOIN roles r ON r.id = ur.role_id AND r.code = 'teacher'
 WHERE NOT EXISTS (SELECT 1 FROM teachers t WHERE t.user_id = u.id);
