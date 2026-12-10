-- Demo data set: CSV reference data plus history generated around current_date.
-- Runs in one transaction as mai_owner after db/seed/demo-staging.sql and COPY
-- of every db/seed/demo/*.csv file into the demo_* staging tables (demo.sql for
-- psql, bsserver init for the Go installer). Requires a fresh database.
-- Generated here: password hashes (demo.hash placeholder), account dates, zero
-- balances, lessons, marks, operations, ledger, orders. Balances are changed
-- only by the ledger_apply trigger; audit_log is written by the audit triggers.

-- 1. References between the CSV files. INSERT ... JOIN would silently drop a
--    row with an unknown key, so every unmatched key is reported at once.
DO $$
DECLARE
    problems text;
BEGIN
    SELECT string_agg(DISTINCT problem, E'\n' ORDER BY problem)
      INTO problems
      FROM (
        SELECT 'groups.csv: unknown faculty_code ' || g.faculty_code
          FROM demo_groups g
         WHERE NOT EXISTS (SELECT FROM demo_faculties f WHERE f.mai_code = g.faculty_code)
        UNION ALL
        SELECT 'students.csv: no users.csv row for ' || s.email
          FROM demo_students s
         WHERE NOT EXISTS (SELECT FROM demo_users u WHERE u.email = s.email)
        UNION ALL
        SELECT 'students.csv: unknown group_number ' || s.group_number
          FROM demo_students s
         WHERE NOT EXISTS (SELECT FROM demo_groups g WHERE g.number = s.group_number)
        UNION ALL
        SELECT 'teachers.csv: no users.csv row for ' || t.user_email
          FROM demo_teachers t
         WHERE t.user_email IS NOT NULL
           AND NOT EXISTS (SELECT FROM demo_users u WHERE u.email = t.user_email)
        UNION ALL
        SELECT 'teachers.csv: linked account without the teacher role ' || t.user_email
          FROM demo_teachers t
         WHERE t.user_email IS NOT NULL
           AND NOT EXISTS (SELECT FROM demo_user_roles r
                            WHERE r.email = t.user_email AND r.role_code = 'teacher')
        UNION ALL
        SELECT 'user_roles.csv: no users.csv row for ' || r.email
          FROM demo_user_roles r
         WHERE NOT EXISTS (SELECT FROM demo_users u WHERE u.email = r.email)
        UNION ALL
        -- The administrator role is assigned only by the technical bootstrap.
        SELECT 'user_roles.csv: role ' || r.role_code || ' cannot be assigned from CSV'
          FROM demo_user_roles r
         WHERE r.role_code NOT IN ('teacher', 'shop')
        UNION ALL
        SELECT 'products.csv: duplicate name ' || p.name
          FROM demo_products p
         GROUP BY p.name
        HAVING count(*) > 1
      ) checks(problem);
    IF problems IS NOT NULL THEN
        RAISE EXCEPTION 'demo CSV files are inconsistent:%', E'\n' || problems
            USING ERRCODE = '22023';
    END IF;
END $$;

-- 2. Reference data in foreign key order. Natural keys become generated IDs.
SELECT set_config('app.user_id', '', true);

INSERT INTO faculties(name, mai_code)
SELECT name, mai_code
  FROM demo_faculties;

INSERT INTO subjects(name)
SELECT name
  FROM demo_subjects;

INSERT INTO groups(number, course, faculty_id)
SELECT g.number, g.course, f.id
  FROM demo_groups g
  JOIN faculties f ON f.mai_code = g.faculty_code;

-- Accounts predate the demo window. A teacher awaiting the first login has
-- neither consent nor a usable session until the password change.
INSERT INTO users(email, password_hash, full_name, must_change_password,
                  created_at, consent_at, consent_version)
SELECT u.email, current_setting('demo.hash'), u.full_name, u.must_change_password,
       joined.moment,
       CASE WHEN NOT u.must_change_password THEN joined.moment END,
       CASE WHEN NOT u.must_change_password THEN 'v1' END
  FROM demo_users u
 CROSS JOIN LATERAL (SELECT now() - make_interval(days => 30 + (abs(hashtext(u.email)::bigint) % 60)::integer) AS moment) joined;

INSERT INTO students(id, group_id)
SELECT u.id, g.id
  FROM demo_students s
  JOIN users u ON u.email = s.email
  JOIN groups g ON g.number = s.group_number;

-- The Go service opens the zero balance together with the student record.
INSERT INTO balances(student_id)
SELECT id
  FROM students;

INSERT INTO teachers(mai_code, full_name, email, user_id)
SELECT t.mai_code, t.full_name, t.email, u.id
  FROM demo_teachers t
  LEFT JOIN users u ON u.email = t.user_email;

INSERT INTO user_roles(user_id, role_id, assigned_at)
SELECT u.id, r.id, u.created_at
  FROM demo_user_roles ur
  JOIN users u ON u.email = ur.email
  JOIN roles r ON r.code = ur.role_code;

-- Stock in products.csv is the stock before the generated orders below.
INSERT INTO products(name, description, price, stock, on_sale)
SELECT name, coalesce(description, ''), price, stock, on_sale
  FROM demo_products;

-- 3. Weekly timetable (weekday 1 = Monday) by natural keys of the CSV files.
--    Lessons are generated for the two weeks before and after current_date.
CREATE TEMP TABLE demo_timetable (weekday, slot_no, teacher_code, subject, kind, room, group_numbers)
ON COMMIT DROP AS
VALUES
    (1, 1, 'demo-t1', 'Базы данных', 'lecture', 'ГУК Б-311', ARRAY['М8О-101Б-26', 'М8О-102Б-26']),
    (1, 2, 'demo-t2', 'Математический анализ', 'practice', '3-414', ARRAY['М8О-101Б-26']),
    (1, 3, 'demo-t2', 'Математический анализ', 'practice', '3-414', ARRAY['М8О-102Б-26']),
    (1, 3, 'demo-t3', 'Алгоритмы и структуры данных', 'lecture', 'ГУК В-215', ARRAY['М8О-207Б-25']),
    (1, 4, 'demo-t3', 'Алгоритмы и структуры данных', 'lab', '24Б-117', ARRAY['М8О-207Б-25']),
    (1, 2, 'demo-t4', 'Теория автоматического управления', 'lecture', 'ГУК А-120', ARRAY['М3О-305Б-24']),
    (2, 1, 'demo-t1', 'Базы данных', 'practice', '24Б-205', ARRAY['М8О-101Б-26']),
    (2, 2, 'demo-t1', 'Базы данных', 'practice', '24Б-205', ARRAY['М8О-102Б-26']),
    (2, 4, 'demo-t1', 'Базы данных', 'lab', '24Б-117', ARRAY['М8О-207Б-25']),
    (2, 3, 'demo-t6', 'Физика', 'lecture', 'ГУК Б-311', ARRAY['М8О-101Б-26', 'М8О-102Б-26']),
    (2, 2, 'demo-t4', 'Теория автоматического управления', 'practice', '6-301', ARRAY['М3О-305Б-24']),
    (2, 3, 'demo-t5', 'Теория вероятностей и математическая статистика', 'practice', '6-302', ARRAY['М3О-305Б-24']),
    (3, 1, 'demo-t1', 'Базы данных', 'lab', '24Б-117', ARRAY['М8О-101Б-26']),
    (3, 4, 'demo-t1', 'Базы данных', 'lab', '24Б-117', ARRAY['М8О-102Б-26']),
    (3, 2, 'demo-t2', 'Математический анализ', 'lecture', 'ГУК Б-311', ARRAY['М8О-101Б-26', 'М8О-102Б-26']),
    (3, 3, 'demo-t5', 'Теория вероятностей и математическая статистика', 'lecture', 'ГУК В-215', ARRAY['М8О-207Б-25']),
    (3, 4, 'demo-t4', 'Теория автоматического управления', 'lab', '6-305', ARRAY['М3О-305Б-24']),
    (4, 1, 'demo-t1', 'Базы данных', 'practice', '24Б-205', ARRAY['М8О-101Б-26']),
    (4, 3, 'demo-t6', 'Физика', 'lab', '9-201', ARRAY['М8О-101Б-26']),
    (4, 4, 'demo-t6', 'Физика', 'lab', '9-201', ARRAY['М8О-102Б-26']),
    (4, 1, 'demo-t3', 'Алгоритмы и структуры данных', 'practice', '24Б-210', ARRAY['М8О-207Б-25']),
    (4, 2, 'demo-t5', 'Теория вероятностей и математическая статистика', 'practice', '3-417', ARRAY['М8О-207Б-25']),
    (4, 3, 'demo-t4', 'Теория автоматического управления', 'practice', '6-301', ARRAY['М3О-305Б-24']),
    (5, 1, 'demo-t1', 'Базы данных', 'lecture', 'ГУК Б-311', ARRAY['М8О-101Б-26', 'М8О-102Б-26']),
    (5, 2, 'demo-t2', 'Математический анализ', 'practice', '3-414', ARRAY['М8О-101Б-26']),
    (5, 3, 'demo-t2', 'Математический анализ', 'practice', '3-414', ARRAY['М8О-102Б-26']),
    (5, 4, 'demo-t3', 'Алгоритмы и структуры данных', 'lab', '24Б-117', ARRAY['М8О-207Б-25']),
    (5, 2, 'demo-t5', 'Теория вероятностей и математическая статистика', 'lecture', 'ГУК А-120', ARRAY['М3О-305Б-24']),
    (5, 5, 'demo-t4', 'Теория автоматического управления', 'lab', '6-305', ARRAY['М3О-305Б-24']),
    (6, 1, 'demo-t1', 'Базы данных', 'practice', '24Б-205', ARRAY['М8О-101Б-26']),
    (6, 2, 'demo-t1', 'Базы данных', 'practice', '24Б-205', ARRAY['М8О-102Б-26']),
    (6, 3, 'demo-t1', 'Базы данных', 'practice', '24Б-205', ARRAY['М8О-207Б-25']);

DO $$
DECLARE
    problems text;
BEGIN
    SELECT string_agg(DISTINCT problem, E'\n')
      INTO problems
      FROM (
        SELECT 'timetable: unknown teacher ' || tt.teacher_code
          FROM demo_timetable tt
         WHERE NOT EXISTS (SELECT FROM teachers t WHERE t.mai_code = tt.teacher_code)
        UNION ALL
        SELECT 'timetable: unknown subject ' || tt.subject
          FROM demo_timetable tt
         WHERE NOT EXISTS (SELECT FROM subjects s WHERE s.name = tt.subject)
        UNION ALL
        SELECT 'timetable: unknown group ' || n.number
          FROM demo_timetable tt, unnest(tt.group_numbers) n(number)
         WHERE NOT EXISTS (SELECT FROM groups g WHERE g.number = n.number)
      ) checks(problem);
    IF problems IS NOT NULL THEN
        RAISE EXCEPTION 'demo timetable does not match the CSV files:%', E'\n' || problems
            USING ERRCODE = '22023';
    END IF;
END $$;

INSERT INTO lessons(lesson_date, kind, room, teacher_id, subject_id, slot_no)
SELECT d.day, tt.kind::lesson_kind, tt.room, t.id, s.id, tt.slot_no
  FROM generate_series(-14, 13) shift
 CROSS JOIN LATERAL (SELECT current_date + shift AS day) d
  JOIN demo_timetable tt ON tt.weekday = extract(isodow FROM d.day)
  JOIN teachers t ON t.mai_code = tt.teacher_code
  JOIN subjects s ON s.name = tt.subject
 ORDER BY d.day, tt.slot_no, t.mai_code;

-- protect_history accepts lesson groups only in the transaction creating the lesson.
INSERT INTO lesson_groups(lesson_id, group_id)
SELECT l.id, g.id
  FROM lessons l
  JOIN teachers t ON t.id = l.teacher_id
  JOIN demo_timetable tt ON tt.weekday = extract(isodow FROM l.lesson_date)
                        AND tt.slot_no = l.slot_no AND tt.teacher_code = t.mai_code
  JOIN groups g ON g.number = ANY (tt.group_numbers);

-- 4. Posting helpers living only in this session. demo_post mirrors the Go
--    posting service: lock the balance, then operation and ledger entry; the
--    ledger_apply trigger updates the balance in the same transaction.
CREATE FUNCTION pg_temp.demo_post(kind operation_type, student bigint, actor bigint, moment timestamptz,
                                  amount bigint, for_mark bigint DEFAULT NULL, for_order bigint DEFAULT NULL,
                                  compensates bigint DEFAULT NULL)
RETURNS bigint LANGUAGE plpgsql AS $$
DECLARE
    operation bigint;
BEGIN
    PERFORM 1 FROM mai.balances WHERE student_id = student FOR UPDATE;
    INSERT INTO mai.operations(type, student_id, attendance_id, order_id, user_id,
                               idempotency_key, original_operation_id, created_at)
    VALUES (kind, student, for_mark, for_order, actor, gen_random_uuid(), compensates, moment)
    RETURNING id INTO operation;
    INSERT INTO mai.ledger(operation_id, student_id, amount, created_at)
    VALUES (operation, student, amount, moment);
    RETURN operation;
END $$;

-- Places an order with a deterministic pickup code and writes off price and stock.
CREATE FUNCTION pg_temp.demo_order(n integer, student bigint, product integer, moment timestamptz,
                                   OUT order_id bigint, OUT purchase bigint, OUT price integer)
LANGUAGE plpgsql AS $$
DECLARE
    code text;
BEGIN
    SELECT string_agg(substr('ABCDEFGHJKMNPQRSTUVWXYZ23456789', get_byte(h, i) % 31 + 1, 1), '' ORDER BY i)
      INTO code
      FROM (SELECT decode(md5('demo-order-' || n), 'hex') AS h) digest, generate_series(0, 5) i;
    SELECT p.price INTO price FROM mai.products p WHERE p.id = product FOR UPDATE;
    PERFORM set_config('app.user_id', student::text, true);
    INSERT INTO mai.orders(pickup_code, purchase_price, student_id, product_id, created_at)
    VALUES (code, price, student, product, moment)
    RETURNING id INTO order_id;
    INSERT INTO mai.order_events(order_id, event_type, revision, user_id, occurred_at)
    VALUES (order_id, 'placed', 1, student, moment);
    purchase := pg_temp.demo_post('order_purchase', student, student, moment, -price, for_order => order_id);
    UPDATE mai.products SET stock = stock - 1 WHERE id = product;
END $$;

-- 5. Attendance history. Only teachers with a linked account who completed the
--    first login submit sheets; lessons of the others stay unmarked.
DO $$
DECLARE
    rate constant bigint := (SELECT value::bigint FROM parameters WHERE code = 'points_per_lesson');
    lesson record;
    mark record;
    initial attendance_status;
    attendance bigint;
    award bigint;
    submitted timestamptz;
    corrected timestamptz;
    fixes jsonb;
    fix jsonb;
BEGIN
    FOR lesson IN
        SELECT l.id, l.lesson_date, l.slot_no, t.user_id AS actor,
               (l.lesson_date + ts.ends_at) AT TIME ZONE 'Europe/Moscow' AS ends_at
          FROM lessons l
          JOIN teachers t ON t.id = l.teacher_id
          JOIN users u ON u.id = t.user_id
          JOIN time_slots ts ON ts.slot_no = l.slot_no
         WHERE l.lesson_date < current_date
           AND u.is_active AND NOT u.must_change_password
         ORDER BY l.lesson_date, l.slot_no, l.id
    LOOP
        submitted := lesson.ends_at + make_interval(mins => 5 + (lesson.id % 20)::integer);
        corrected := submitted + interval '2 hours';
        fixes := '[]';
        PERFORM set_config('app.user_id', lesson.actor::text, true);
        FOR mark IN
            SELECT st.id AS student, st.group_id,
                   -- Attendance habit per student: about 8 % chronic absentees,
                   -- 25 % irregular, the rest regular.
                   abs(hashtext(u.email || ':' || lesson.lesson_date || ':' || lesson.slot_no)::bigint) % 100
                       < CASE WHEN abs(hashtext(u.email)::bigint) % 100 < 8 THEN 35
                              WHEN abs(hashtext(u.email)::bigint) % 100 < 33 THEN 75
                              ELSE 93 END AS present,
                   -- About 2 % of marks are corrected by the teacher later the same day.
                   abs(hashtext('fix:' || u.email || ':' || lesson.lesson_date || ':' || lesson.slot_no)::bigint)
                       % 100 < 2 AS fixed
              FROM lesson_groups lg
              JOIN students st ON st.group_id = lg.group_id
              JOIN users u ON u.id = st.id
             WHERE lg.lesson_id = lesson.id
             ORDER BY st.group_id, u.full_name
        LOOP
            initial := CASE WHEN mark.present <> mark.fixed THEN 'present' ELSE 'absent' END;
            INSERT INTO attendances(status, marked_at, lesson_id, group_id, student_id)
            VALUES (initial, submitted, lesson.id, mark.group_id, mark.student)
            RETURNING id INTO attendance;
            award := NULL;
            IF initial = 'present' THEN
                award := pg_temp.demo_post('attendance_award', mark.student, lesson.actor, submitted, rate,
                                           for_mark => attendance);
            END IF;
            IF mark.fixed THEN
                fixes := fixes || jsonb_build_object('attendance', attendance, 'student', mark.student,
                                                     'award', award);
            END IF;
        END LOOP;
        UPDATE lessons SET attendance_submitted_at = submitted, attendance_version = 1
         WHERE id = lesson.id;
        CONTINUE WHEN jsonb_array_length(fixes) = 0;
        -- Corrected sheet: present -> absent reverses the award in full,
        -- absent -> present posts a new award. The revision grows once.
        FOR fix IN SELECT * FROM jsonb_array_elements(fixes) LOOP
            UPDATE attendances
               SET status = CASE WHEN fix ->> 'award' IS NOT NULL
                                 THEN 'absent' ELSE 'present' END::attendance_status,
                   marked_at = corrected
             WHERE id = (fix ->> 'attendance')::bigint;
            IF fix ->> 'award' IS NOT NULL THEN
                PERFORM pg_temp.demo_post('attendance_reversal', (fix ->> 'student')::bigint, lesson.actor,
                                          corrected, -rate, for_mark => (fix ->> 'attendance')::bigint,
                                          compensates => (fix ->> 'award')::bigint);
            ELSE
                PERFORM pg_temp.demo_post('attendance_award', (fix ->> 'student')::bigint, lesson.actor,
                                          corrected, rate, for_mark => (fix ->> 'attendance')::bigint);
            END IF;
        END LOOP;
        UPDATE lessons SET attendance_version = attendance_version + 1 WHERE id = lesson.id;
    END LOOP;
END $$;

-- 6. Shop history: orders in every state. A buyer is chosen among students
--    who had the price plus a reserve of two points at that moment.
DO $$
DECLARE
    scenario record;
    product record;
    buyer bigint;
    staff bigint;
    placed timestamptz;
    issued timestamptz;
    closed timestamptz;
    purchase record;
BEGIN
    FOR scenario IN
        SELECT * FROM (VALUES
            (1, -11, time '13:20', 'returned'),
            (2, -10, time '14:10', 'issued'),
            (3, -9, time '12:40', 'cancelled'),
            (4, -8, time '15:00', 'issued'),
            (5, -7, time '13:30', 'returned'),
            (6, -6, time '12:15', 'issued'),
            (7, -5, time '14:45', 'cancelled'),
            (8, -4, time '13:05', 'issued'),
            (9, -3, time '12:30', 'issued'),
            (10, -2, time '13:40', 'placed'),
            (11, -1, time '12:20', 'placed'),
            (12, -1, time '15:10', 'placed')
        ) s(n, day_offset, placed_time, outcome)
        ORDER BY n
    LOOP
        placed := (current_date + scenario.day_offset + scenario.placed_time) AT TIME ZONE 'Europe/Moscow';
        buyer := NULL;
        FOR product IN
            SELECT id, price FROM products
             WHERE on_sale AND stock >= 5
             ORDER BY md5(name || scenario.n)
        LOOP
            SELECT s.id INTO buyer
              FROM students s
              JOIN users u ON u.id = s.id
             WHERE (SELECT coalesce(sum(l.amount), 0) FROM ledger l
                     WHERE l.student_id = s.id AND l.created_at <= placed) >= product.price + 2
             ORDER BY md5(u.email || scenario.n)
             LIMIT 1;
            EXIT WHEN buyer IS NOT NULL;
        END LOOP;
        IF buyer IS NULL THEN
            RAISE NOTICE 'demo order % skipped: no student had enough points', scenario.n;
            CONTINUE;
        END IF;
        SELECT * INTO purchase FROM pg_temp.demo_order(scenario.n, buyer, product.id, placed);
        IF scenario.outcome = 'cancelled' THEN
            closed := placed + interval '5 hours';
            INSERT INTO order_events(order_id, event_type, revision, user_id, occurred_at)
            VALUES (purchase.order_id, 'cancelled', 2, buyer, closed);
            PERFORM pg_temp.demo_post('order_cancel', buyer, buyer, closed, purchase.price,
                                      for_order => purchase.order_id, compensates => purchase.purchase);
            UPDATE products SET stock = stock + 1 WHERE id = product.id;
        ELSIF scenario.outcome IN ('issued', 'returned') THEN
            -- An employee never issues an own order, so a student with the shop
            -- role issues only orders of other students.
            SELECT ur.user_id INTO staff
              FROM user_roles ur
              JOIN roles r ON r.id = ur.role_id
             WHERE r.code = 'shop' AND ur.user_id <> buyer
             ORDER BY md5(ur.user_id || ':' || scenario.n)
             LIMIT 1;
            issued := (current_date + scenario.day_offset + 1 + time '11:30') AT TIME ZONE 'Europe/Moscow';
            PERFORM set_config('app.user_id', staff::text, true);
            INSERT INTO order_events(order_id, event_type, revision, user_id, occurred_at)
            VALUES (purchase.order_id, 'issued', 2, staff, issued);
            IF scenario.outcome = 'returned' THEN
                closed := issued + interval '2 days 4 hours';
                INSERT INTO order_events(order_id, event_type, revision, user_id, occurred_at)
                VALUES (purchase.order_id, 'returned', 3, staff, closed);
                PERFORM pg_temp.demo_post('order_refund', buyer, staff, closed, purchase.price,
                                          for_order => purchase.order_id, compensates => purchase.purchase);
                UPDATE products SET stock = stock + 1 WHERE id = product.id;
            END IF;
        END IF;
    END LOOP;
END $$;

-- 7. Debt (BP-22). A senior student without orders spends every point in the
--    evening of the last day with an award; afterwards the teacher reverses that
--    day's award in full, and the balance becomes negative.
DO $$
DECLARE
    debt record;
    purchase record;
    corrected timestamptz;
BEGIN
    SELECT s.id AS student, a.id AS attendance, o.id AS award, l.id AS lesson, l.lesson_date,
           t.user_id AS actor, p.id AS product,
           (SELECT -sum(amount) FROM ledger WHERE operation_id = o.id)::bigint AS reversal
      INTO debt
      FROM students s
      JOIN users u ON u.id = s.id
      JOIN groups g ON g.id = s.group_id
      JOIN attendances a ON a.student_id = s.id AND a.status = 'present'
      JOIN lessons l ON l.id = a.lesson_id
      JOIN teachers t ON t.id = l.teacher_id
      JOIN operations o ON o.attendance_id = a.id AND o.type = 'attendance_award'
      JOIN products p ON p.on_sale AND p.stock > 0
           AND p.price = (SELECT sum(amount) FROM ledger WHERE student_id = s.id)
     WHERE g.course >= 2
       AND NOT EXISTS (SELECT FROM orders WHERE student_id = s.id)
       AND NOT EXISTS (SELECT FROM operations c WHERE c.original_operation_id = o.id)
       AND l.lesson_date = (SELECT max(l2.lesson_date)
                              FROM operations o2
                              JOIN attendances a2 ON a2.id = o2.attendance_id
                              JOIN lessons l2 ON l2.id = a2.lesson_id
                             WHERE o2.student_id = s.id)
     ORDER BY l.lesson_date DESC, md5(u.email), l.slot_no
     LIMIT 1;
    IF NOT FOUND THEN
        RAISE NOTICE 'demo debt skipped: no balance equals a product price';
        RETURN;
    END IF;
    SELECT * INTO purchase
      FROM pg_temp.demo_order(100, debt.student, debt.product,
                              (debt.lesson_date + time '21:00') AT TIME ZONE 'Europe/Moscow');
    corrected := (debt.lesson_date + time '22:00') AT TIME ZONE 'Europe/Moscow';
    PERFORM set_config('app.user_id', debt.actor::text, true);
    UPDATE attendances SET status = 'absent', marked_at = corrected WHERE id = debt.attendance;
    PERFORM pg_temp.demo_post('attendance_reversal', debt.student, debt.actor, corrected, debt.reversal,
                              for_mark => debt.attendance, compensates => debt.award);
    UPDATE lessons SET attendance_version = attendance_version + 1 WHERE id = debt.lesson;
END $$;

SELECT set_config('app.user_id', '', true);
DROP FUNCTION pg_temp.demo_order(integer, bigint, integer, timestamptz);
DROP FUNCTION pg_temp.demo_post(operation_type, bigint, bigint, timestamptz, bigint, bigint, bigint, bigint);
