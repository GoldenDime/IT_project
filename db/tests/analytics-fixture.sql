-- Control data with known results for db/reports/01–04.
-- Dates are in 2020, so demo data and pytest fixtures never fall into the
-- checked periods. Expected values are listed in db/tests/reports_check.py.
\set ON_ERROR_STOP on
BEGIN;
SET LOCAL ROLE mai_owner;
SET LOCAL search_path = mai, pg_catalog;
SET LOCAL TimeZone = 'Europe/Moscow';
DO $$
DECLARE
    -- Presence per lesson: one character per student, P = present, A = absent.
    -- Lessons L1 07.09, L2 14.09, L3 05.10, L4 12.10.2020.
    plan constant text[][] := ARRAY[
        -- group,  course, L1,     L2,     L3,     L4
        ARRAY['ANL-A1', '1', 'PPPA', 'PPAP', 'PPPP', 'PPPP'],  -- Sep 6/8, Oct 8/8, total 14/16
        ARRAY['ANL-A2', '1', 'PPAA', 'AAPP', 'PPPA', 'PPPA'],  -- Sep 4/8, Oct 6/8, total 10/16
        ARRAY['ANL-A3', '1', 'PP',   'PP',   'PP',   'PA'],    -- Sep 4/4, Oct 3/4, total 7/8
        ARRAY['ANL-B1', '2', 'PP',   'PP',   'PA',   'AP']];   -- Sep 4/4, Oct 2/4, total 6/8
    days constant date[] := ARRAY['2020-09-07', '2020-09-14', '2020-10-05', '2020-10-12']::date[];
    faculty integer; teacher_user bigint; teacher integer; subject integer; product integer;
    grp integer; lesson bigint; student bigint; mark bigint; op bigint; award_l2 bigint; ord bigint;
    students bigint[];
    focus bigint;  -- first student of ANL-A2, used by report 03
BEGIN
    INSERT INTO faculties(name) VALUES ('Analytics fixture faculty') RETURNING id INTO faculty;
    INSERT INTO users(email, full_name, password_hash, consent_at, consent_version)
    VALUES ('analytics.tutor@staff.fixture.invalid', 'Analytics Tutor', 'fixture', now(), 'v1')
    RETURNING id INTO teacher_user;
    INSERT INTO teachers(full_name, mai_code, user_id)
    VALUES ('Analytics Tutor', 'analytics-fixture', teacher_user) RETURNING id INTO teacher;
    INSERT INTO subjects(name) VALUES ('Analytics fixture subject') RETURNING id INTO subject;
    INSERT INTO products(name, price, stock) VALUES ('Analytics fixture mug', 20, 5) RETURNING id INTO product;

    FOR g IN 1..array_length(plan, 1) LOOP
        INSERT INTO groups(number, course, faculty_id)
        VALUES (plan[g][1], plan[g][2]::smallint, faculty) RETURNING id INTO grp;
        students := ARRAY[]::bigint[];
        FOR s IN 1..length(plan[g][3]) LOOP
            INSERT INTO users(email, full_name, password_hash, consent_at, consent_version)
            VALUES (format('analytics.%s.%s@students.fixture.invalid', lower(plan[g][1]), s),
                    'Analytics Student', 'fixture', now(), 'v1')
            RETURNING id INTO student;
            INSERT INTO students(id, group_id) VALUES (student, grp);
            INSERT INTO balances(student_id) VALUES (student);
            students := students || student;
        END LOOP;
        IF plan[g][1] = 'ANL-A2' THEN focus := students[1]; END IF;
        FOR d IN 1..4 LOOP
            INSERT INTO lessons(lesson_date, kind, teacher_id, subject_id, slot_no, attendance_submitted_at, attendance_version)
            VALUES (days[d], 'practice', teacher, subject, g, days[d]::timestamp + interval '12 hours', 1)
            RETURNING id INTO lesson;
            INSERT INTO lesson_groups VALUES (lesson, grp);
            FOR s IN 1..array_length(students, 1) LOOP
                INSERT INTO attendances(lesson_id, group_id, student_id, status, marked_at)
                VALUES (lesson, grp, students[s],
                        CASE substr(plan[g][d + 2], s, 1) WHEN 'P' THEN 'present' ELSE 'absent' END::attendance_status,
                        days[d]::timestamp + interval '12 hours')
                RETURNING id INTO mark;
                -- Point history only for the focus student of report 03:
                -- +10 L1, +10 L2, -20 purchase, -10 L2 reversal (debt), +10 L3, +10 L4.
                IF students[s] = focus THEN
                    INSERT INTO operations(type, student_id, attendance_id, user_id, idempotency_key, created_at)
                    VALUES ('attendance_award', focus, mark, teacher_user, gen_random_uuid(),
                            days[d]::timestamp + interval '12 hours')
                    RETURNING id INTO op;
                    INSERT INTO ledger(operation_id, student_id, amount, created_at)
                    VALUES (op, focus, 10, days[d]::timestamp + interval '12 hours');
                    IF d = 2 THEN
                        award_l2 := op;
                        INSERT INTO orders(pickup_code, purchase_price, student_id, product_id, created_at)
                        VALUES ('QAZ2WX', 20, focus, product, '2020-09-20 10:00') RETURNING id INTO ord;
                        INSERT INTO order_events(order_id, event_type, revision, occurred_at, user_id)
                        VALUES (ord, 'placed', 1, '2020-09-20 10:00', focus);
                        INSERT INTO operations(type, student_id, order_id, user_id, idempotency_key, created_at)
                        VALUES ('order_purchase', focus, ord, focus, gen_random_uuid(), '2020-09-20 10:00')
                        RETURNING id INTO op;
                        INSERT INTO ledger(operation_id, student_id, amount, created_at)
                        VALUES (op, focus, -20, '2020-09-20 10:00');
                        -- The L2 mark of the focus student is absent after a late correction.
                        INSERT INTO operations(type, student_id, attendance_id, user_id, idempotency_key,
                                               original_operation_id, created_at)
                        VALUES ('attendance_reversal', focus, mark, teacher_user, gen_random_uuid(),
                                award_l2, '2020-09-21 10:00')
                        RETURNING id INTO op;
                        INSERT INTO ledger(operation_id, student_id, amount, created_at)
                        VALUES (op, focus, -10, '2020-09-21 10:00');
                    END IF;
                END IF;
            END LOOP;
        END LOOP;
    END LOOP;
END $$;
COMMIT;
