-- Demo and test data set (fictional people only). Run by mai_migrator on an
-- empty DB after migrations and 0001_reference.sql:
--   psql -v demo_hash="'<hash of the demo password made by the server tool>'" -f demo.sql
-- Everything is relative to current_date, so the demo always has «today»,
-- the past two weeks with marks and the next two weeks of schedule.
SET search_path = mai;
\if :{?demo_hash}
\else
\set demo_hash '\'demo-hash-replace-me\''
\endif
SELECT set_config('demo.hash', :demo_hash, false);

DO $$
DECLARE
    v_hash text := current_setting('demo.hash');
    surnames text[] := ARRAY['Аксенов','Белова','Волков','Громова','Дорохов','Егорова','Жуков','Зайцева',
                             'Ильин','Карпова','Лебедев','Морозова','Никитин','Орлова','Павлов'];
    names    text[] := ARRAY['Артём','Мария','Даниил','Софья','Илья','Анна','Максим','Ева',
                             'Кирилл','Полина','Матвей','Алиса','Тимур','Вера','Глеб'];
    surnames2 text[] := ARRAY['Соловьёв','Медведева','Киселёв','Фролова','Яковлев','Гусева','Тарасов','Белякова',
                              'Комаров','Виноградова','Шубин','Мельникова','Ершов','Наумова','Котов'];
    names2   text[] := ARRAY['Егор','Дарья','Никита','Ксения','Фёдор','Ульяна','Лев','Мила',
                             'Роман','Таисия','Марк','Злата','Савва','Арина','Остап'];
    -- arrays are aligned by gender: odd index male, even index female
    f3 int; f8 int; g int; i int; d date; s int; sid bigint; lid bigint;
    groups_ids int[] := '{}';
    t_ids int[] := '{}';
    subj int[] := '{}';
    u bigint;
BEGIN
    -- University structure (normally from the schedule import).
    INSERT INTO faculties (name, mai_code) VALUES ('Институт №3 «Системы управления»', '3') RETURNING id INTO f3;
    INSERT INTO faculties (name, mai_code) VALUES ('Институт №8 «Информационные технологии»', '8') RETURNING id INTO f8;
    FOR i IN 1..4 LOOP
        INSERT INTO groups (number, course, faculty_id)
        VALUES (CASE WHEN i <= 2 THEN 'М8О-1' ELSE 'М3О-2' END || lpad(i::text, 2, '0') || 'БВ-' ||
                CASE WHEN i <= 2 THEN '26' ELSE '25' END,
                CASE WHEN i <= 2 THEN 1 ELSE 2 END,
                CASE WHEN i <= 2 THEN f8 ELSE f3 END)
        RETURNING id INTO g;
        groups_ids := groups_ids || g;
    END LOOP;
    INSERT INTO subjects (name) VALUES ('Математический анализ'), ('Базы данных'), ('Физика'),
                                       ('Иностранный язык'), ('Программирование');
    SELECT array_agg(id ORDER BY id) INTO subj FROM subjects;

    -- Teacher records: with e-mail (rule 1), without e-mail (rule 2),
    -- two namesakes with MAI codes (rule 3: manual linking), one without account.
    INSERT INTO teachers (full_name, email) VALUES ('Соколов Андрей Викторович', 'sokolov.demo@mai.ru');
    INSERT INTO teachers (full_name) VALUES ('Кузнецова Елена Павловна');
    INSERT INTO teachers (full_name, mai_code) VALUES ('Попов Сергей Иванович', 'demo-t1'), ('Попов Сергей Иванович', 'demo-t2');
    INSERT INTO teachers (full_name) VALUES ('Фёдорова Ольга Николаевна');
    SELECT array_agg(id ORDER BY id) INTO t_ids FROM teachers;

    -- Users. Teachers and shop staff on mai.ru, students on mai.education.
    INSERT INTO users (email, password_hash, full_name, consent_version) VALUES
        ('sokolov.demo@mai.ru',  v_hash, 'Соколов Андрей Викторович', 'v1'),
        ('kuznetsova.demo@mai.ru', v_hash, 'Кузнецова Елена Павловна', 'v1'),
        ('popov.demo@mai.ru',    v_hash, 'Попов Сергей Иванович', 'v1'),
        ('shop1.demo@mai.ru',    v_hash, 'Миронова Дарья Олеговна', 'v1'),
        ('shop2.demo@mai.ru',    v_hash, 'Тихонов Роман Ильич', 'v1'),
        ('newcomer.demo@mai.ru', v_hash, 'Романова Ирина Сергеевна', 'v1');   -- no role yet
    INSERT INTO user_roles (user_id, role_id)
    SELECT u.id, r.id FROM users u, roles r
     WHERE (u.email IN ('sokolov.demo@mai.ru', 'kuznetsova.demo@mai.ru', 'popov.demo@mai.ru') AND r.code = 'teacher')
        OR (u.email IN ('shop1.demo@mai.ru', 'shop2.demo@mai.ru') AND r.code = 'shop');
    -- Popov stays unlinked (two namesakes): the administrator links him manually.
    UPDATE teachers SET user_id = (SELECT id FROM users WHERE email = 'popov.demo@mai.ru')
     WHERE mai_code = 'demo-t1';

    -- 15 students per group; one student also has the shop role.
    FOR g IN 1..4 LOOP
        FOR i IN 1..15 LOOP
            INSERT INTO users (email, password_hash, full_name, created_at, consent_version)
            VALUES (format('student%s%s.demo@mai.education', g, lpad(i::text, 2, '0')), v_hash,
                    CASE WHEN g <= 2 THEN surnames[i] ELSE surnames2[i] END || ' ' ||
                    CASE WHEN g % 2 = 1 THEN names[i] ELSE names2[i] END,
                    now() - interval '20 days' + (i || ' hours')::interval, 'v1')
            RETURNING id INTO u;
            INSERT INTO students (id, group_id) VALUES (u, groups_ids[g]);
        END LOOP;
    END LOOP;
    INSERT INTO user_roles (user_id, role_id)
    SELECT u.id, r.id FROM users u, roles r WHERE u.email = 'student101.demo@mai.education' AND r.code = 'shop';

    -- Schedule: past 14 days and next 14 days, Monday to Saturday.
    -- Groups 1+2 share a lecture (slot 1) and have practice separately (slot 2, 3);
    -- groups 3+4 the same in slots 3..5.
    FOR d IN SELECT generate_series(current_date - 14, current_date + 14, interval '1 day')::date LOOP
        CONTINUE WHEN extract(isodow FROM d) = 7;
        -- joint lecture for groups 1, 2
        INSERT INTO lessons (lesson_date, kind, room, teacher_id, subject_id, slot_no)
        VALUES (d, 'lecture', 'ГУК-101', t_ids[1], subj[1 + extract(doy FROM d)::int % 2], 1) RETURNING id INTO lid;
        INSERT INTO lesson_groups VALUES (lid, groups_ids[1]), (lid, groups_ids[2]);
        INSERT INTO lessons (lesson_date, kind, room, teacher_id, subject_id, slot_no)
        VALUES (d, 'practice', '3-305', t_ids[2], subj[3], 2) RETURNING id INTO lid;
        INSERT INTO lesson_groups VALUES (lid, groups_ids[1]);
        INSERT INTO lessons (lesson_date, kind, room, teacher_id, subject_id, slot_no)
        VALUES (d, 'lab', '3-310', t_ids[2], subj[2], 3) RETURNING id INTO lid;
        INSERT INTO lesson_groups VALUES (lid, groups_ids[2]);
        -- groups 3, 4
        INSERT INTO lessons (lesson_date, kind, room, teacher_id, subject_id, slot_no)
        VALUES (d, 'lecture', 'ГУК-202', t_ids[3], subj[5], 4) RETURNING id INTO lid;
        INSERT INTO lesson_groups VALUES (lid, groups_ids[3]), (lid, groups_ids[4]);
        INSERT INTO lessons (lesson_date, kind, room, teacher_id, subject_id, slot_no)
        VALUES (d, 'practice', '4-112', t_ids[5], subj[4], 5) RETURNING id INTO lid;
        INSERT INTO lesson_groups VALUES (lid, groups_ids[3]), (lid, groups_ids[4]);
    END LOOP;

    -- Marks for past days (by the migrator, so the midnight lock does not apply).
    -- About 85 % present, deterministic; student 15 of every group is a chronic absentee.
    INSERT INTO attendances (lesson_id, group_id, student_id, status, marked_at)
    SELECT lg.lesson_id, lg.group_id, st.id,
           CASE WHEN u.email LIKE 'student_15.demo%' AND (st.id + le.id) % 3 <> 0 THEN 'absent'
                WHEN (st.id * 7 + le.id * 13) % 100 < 85 THEN 'present'
                ELSE 'absent' END::attendance_status,
           msk(le.lesson_date, ts.starts_at) + interval '12 minutes'
      FROM lessons le
      JOIN time_slots ts ON ts.slot_no = le.slot_no
      JOIN lesson_groups lg ON lg.lesson_id = le.id
      JOIN students st ON st.group_id = lg.group_id
      JOIN users u ON u.id = st.id
     WHERE le.lesson_date < current_date
     ORDER BY st.id;

    -- A few corrections «present -> absent» the same day (cancelled accruals).
    UPDATE attendances a SET status = 'absent', marked_at = a.marked_at + interval '1 hour'
     WHERE a.status = 'present' AND a.id % 97 = 0;

    -- Catalogue.
    INSERT INTO products (name, description, price, stock, on_sale) VALUES
        ('Значок МАИ',       'Металлический значок с логотипом', 5,  100, true),
        ('Кружка МАИ',       'Керамическая кружка 350 мл',       15, 20,  true),
        ('Тетрадь МАИ',      'Тетрадь А5, 48 листов',            3,  0,   true),   -- out of stock
        ('Худи МАИ',         'Худи с вышивкой, размеры S–XL',    60, 1,   true),   -- the last one
        ('Термос МАИ',       'Термос 0,5 л',                     40, 5,   false),  -- off sale
        ('Шоппер МАИ',       'Сумка из хлопка',                  10, 30,  true);
END $$;

-- Orders in every state, with historical times (inserted directly by the
-- migrator; purchase() is used for «now»). Each block is one transaction so
-- the deferred «order is complete» check passes.
CREATE TEMP TABLE demo_orders (code text, student_email text, product text, placed_ago interval,
                               issued_ago interval, final_type order_event_type, final_ago interval);
INSERT INTO demo_orders VALUES
    ('DEMA23', 'student101.demo@mai.education', 'Значок МАИ',  '12 days', NULL,      NULL,        NULL),      -- placed
    ('DEMB34', 'student102.demo@mai.education', 'Значок МАИ',  '10 days', '9 days',  NULL,        NULL),      -- issued, return possible
    ('DEMC45', 'student103.demo@mai.education', 'Шоппер МАИ',  '8 days',  NULL,      'cancelled', '7 days'),  -- cancelled
    ('DEMD56', 'student201.demo@mai.education', 'Значок МАИ',  '13 days', '12 days', 'returned',  '2 days'),  -- returned
    ('DEME67', 'student202.demo@mai.education', 'Шоппер МАИ',  '14 days', '14 days', NULL,        NULL),      -- issued, period almost over
    ('DEMF78', 'student301.demo@mai.education', 'Значок МАИ',  '3 days',  '2 days',  NULL,        NULL);

DO $$
DECLARE
    r demo_orders%ROWTYPE; o bigint; st bigint; pr products%ROWTYPE; shop bigint;
BEGIN
    SELECT id INTO shop FROM users WHERE email = 'shop1.demo@mai.ru';
    FOR r IN SELECT * FROM demo_orders LOOP
        SELECT id INTO st FROM users WHERE email = r.student_email;
        SELECT * INTO pr FROM products WHERE name = r.product;
        INSERT INTO orders (pickup_code, purchase_price, student_id, product_id, request_id)
        VALUES (r.code, pr.price, st, pr.id, gen_random_uuid()) RETURNING id INTO o;
        INSERT INTO order_events (order_id, event_type, occurred_at, user_id) VALUES (o, 'placed', now() - r.placed_ago, st);
        INSERT INTO point_movements (amount, created_at, order_id) VALUES (-pr.price, now() - r.placed_ago, o);
        UPDATE products SET stock = stock - 1 WHERE id = pr.id;
        IF r.issued_ago IS NOT NULL THEN
            INSERT INTO order_events (order_id, event_type, occurred_at, user_id) VALUES (o, 'issued', now() - r.issued_ago, shop);
        END IF;
        IF r.final_type IS NOT NULL THEN
            INSERT INTO order_events (order_id, event_type, occurred_at, user_id)
            VALUES (o, r.final_type, now() - r.final_ago, CASE WHEN r.final_type = 'cancelled' THEN st ELSE shop END);
        END IF;
    END LOOP;
END $$;

SELECT 'demo loaded' AS status,
       (SELECT count(*) FROM students) AS students, (SELECT count(*) FROM lessons) AS lessons,
       (SELECT count(*) FROM attendances) AS marks, (SELECT count(*) FROM orders) AS orders,
       (SELECT count(*) FROM reconcile_balances()) AS balance_mismatches;
