-- Fictional fixture snapshots for a clean database, executed as mai_migrator.
-- This seed does not implement reusable business scenarios.
-- Provide demo_hash from the Go password hasher before testing login.
SET search_path = mai;
\if :{?demo_hash}
\else
\set demo_hash 'demo-hash-replace-before-login'
\endif
BEGIN;
SET LOCAL ROLE mai_owner;
SELECT set_config('demo.hash', :'demo_hash', true);
DO $$
DECLARE
    faculty integer;
    demo_group integer;
    teacher_id integer;
    subject_id integer;
    account bigint;
    student bigint;
    lesson bigint;
    attendance bigint;
    operation bigint;
    purchase_operation bigint;
    day date;
    group_no integer;
    student_no integer;
    slot smallint;
    student_ids bigint[] := '{}';
    product integer;
    order_id bigint;
    shop bigint;
    buyer bigint;
    state integer;
    mark_status attendance_status;
    placed_at timestamptz;
BEGIN
    INSERT INTO faculties(name, mai_code) VALUES ('Demo institute', 'demo-8') RETURNING id INTO faculty;
    INSERT INTO subjects(name) VALUES ('Demo databases') RETURNING id INTO subject_id;
    FOR group_no IN 1..4 LOOP
        INSERT INTO groups(number, course, faculty_id)
        VALUES ('DEMO-1' || lpad(group_no::text, 2, '0') || '-26', 1, faculty) RETURNING id INTO demo_group;
        INSERT INTO users(email, password_hash, full_name, consent_at, consent_version)
        VALUES ('teacher' || group_no || '.demo@mai.ru', current_setting('demo.hash'), 'Demo Teacher', now(), 'v1')
        RETURNING id INTO account;
        INSERT INTO user_roles(user_id, role_id) SELECT account, id FROM roles WHERE code = 'teacher';
        INSERT INTO teachers(full_name, mai_code, user_id)
        VALUES ('Demo Teacher', 'demo-t' || group_no, account) RETURNING id INTO teacher_id;
        FOR student_no IN 1..15 LOOP
            INSERT INTO users(email, password_hash, full_name, consent_at, consent_version)
            VALUES (format('student%s-%s.demo@mai.education', group_no, student_no),
                    current_setting('demo.hash'), 'Demo Student', now(), 'v1') RETURNING id INTO student;
            INSERT INTO students VALUES (student, demo_group);
            INSERT INTO balances(student_id) VALUES (student);
            student_ids := student_ids || student;
        END LOOP;
        FOR day IN SELECT generate_series(current_date - 14, current_date + 13, interval '1 day')::date LOOP
            CONTINUE WHEN extract(isodow FROM day) = 7;
            FOR slot IN 1..3 LOOP
                INSERT INTO lessons(lesson_date, kind, teacher_id, subject_id, slot_no)
                VALUES (day, 'practice', teacher_id, subject_id, slot) RETURNING id INTO lesson;
                INSERT INTO lesson_groups VALUES (lesson, demo_group);
                IF day < current_date THEN
                    PERFORM set_config('app.user_id', account::text, true);
                    FOR student IN SELECT id FROM students WHERE group_id = demo_group ORDER BY id LOOP
                        mark_status := CASE WHEN (student + lesson) % 7 = 0 THEN 'absent' ELSE 'present' END;
                        INSERT INTO attendances(status, lesson_id, group_id, student_id)
                        VALUES (mark_status, lesson, demo_group, student) RETURNING id INTO attendance;
                        IF mark_status = 'present' THEN
                            PERFORM 1 FROM balances WHERE student_id = student FOR UPDATE;
                            INSERT INTO operations(type, student_id, attendance_id, user_id, idempotency_key)
                            VALUES ('attendance_award', student, attendance, account, gen_random_uuid())
                            RETURNING id INTO operation;
                            INSERT INTO ledger(operation_id, student_id, amount) VALUES (operation, student, 1);
                        END IF;
                    END LOOP;
                    UPDATE lessons SET attendance_submitted_at = day + interval '12 hours', attendance_version = 1
                     WHERE id = lesson;
                END IF;
            END LOOP;
        END LOOP;
    END LOOP;
    PERFORM set_config('app.user_id', '', true);
    INSERT INTO users(email, password_hash, full_name, must_change_password)
    VALUES ('pending.demo@mai.ru', current_setting('demo.hash'), 'Pending Demo Teacher', true)
    RETURNING id INTO account;
    INSERT INTO user_roles(user_id, role_id) SELECT account, id FROM roles WHERE code = 'teacher';
    INSERT INTO teachers(full_name, mai_code, user_id) VALUES ('Pending Demo Teacher', 'demo-pending', account);
    INSERT INTO users(email, password_hash, full_name, consent_at, consent_version)
    VALUES ('shop.demo@mai.ru', current_setting('demo.hash'), 'Demo Shop Employee', now(), 'v1') RETURNING id INTO shop;
    INSERT INTO user_roles(user_id, role_id) SELECT shop, id FROM roles WHERE code = 'shop';
    INSERT INTO products(name, description, price, stock) VALUES ('Demo mug', 'Fictional merchandise', 8, 30)
    RETURNING id INTO product;
    FOR state IN 1..4 LOOP
        buyer := student_ids[state];
        placed_at := clock_timestamp();
        PERFORM set_config('app.user_id', buyer::text, true);
        PERFORM 1 FROM balances WHERE student_id = buyer FOR UPDATE;
        INSERT INTO orders(pickup_code, purchase_price, student_id, product_id, created_at)
        VALUES ('DEMA2' || (state + 1)::text, 8, buyer, product, placed_at) RETURNING id INTO order_id;
        INSERT INTO order_events(order_id, event_type, revision, user_id, occurred_at)
        VALUES (order_id, 'placed', 1, buyer, placed_at);
        INSERT INTO operations(type, student_id, order_id, user_id, idempotency_key)
        VALUES ('order_purchase', buyer, order_id, buyer, gen_random_uuid()) RETURNING id INTO purchase_operation;
        INSERT INTO ledger(operation_id, student_id, amount) VALUES (purchase_operation, buyer, -8);
        UPDATE products SET stock = stock - 1 WHERE id = product;
        IF state IN (2, 4) THEN
            PERFORM set_config('app.user_id', shop::text, true);
            INSERT INTO order_events(order_id, event_type, revision, user_id) VALUES (order_id, 'issued', 2, shop);
        END IF;
        IF state IN (3, 4) THEN
            INSERT INTO order_events(order_id, event_type, revision, user_id)
            VALUES (order_id, CASE WHEN state = 3 THEN 'cancelled' ELSE 'returned' END::order_event_type,
                    CASE WHEN state = 3 THEN 2 ELSE 3 END, CASE WHEN state = 3 THEN buyer ELSE shop END);
            INSERT INTO operations(type, student_id, order_id, user_id, idempotency_key, original_operation_id)
            VALUES (CASE WHEN state = 3 THEN 'order_cancel' ELSE 'order_refund' END::operation_type,
                    buyer, order_id, CASE WHEN state = 3 THEN buyer ELSE shop END, gen_random_uuid(), purchase_operation)
            RETURNING id INTO operation;
            INSERT INTO ledger(operation_id, student_id, amount) VALUES (operation, buyer, 8);
            UPDATE products SET stock = stock + 1 WHERE id = product;
        END IF;
    END LOOP;
END $$;
COMMIT;
SELECT 'demo loaded' AS status,
       (SELECT count(*) FROM mai.students) AS students,
       (SELECT count(*) FROM mai.lessons) AS lessons,
       (SELECT count(*) FROM mai.operations) AS operations;
