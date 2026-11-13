-- Load test at a fraction of MAI scale (TS-3). Run by mai_migrator after demo.sql.
-- Scale: 5 000 students (1/5 of MAI), 200 groups, 40 teachers, 71 school days,
-- ~3 lessons per group per day, all marked: ~1 million marks and movements.
SET search_path = mai;
\timing on
DO $$
DECLARE f int; g int; t int; i int; u bigint; d date; lid bigint; subj int;
BEGIN
    SELECT id INTO f FROM faculties LIMIT 1;
    SELECT id INTO subj FROM subjects LIMIT 1;
    FOR i IN 1..40 LOOP
        INSERT INTO teachers (full_name, mai_code) VALUES ('Нагрузочный Преподаватель', 'load-t' || i);
    END LOOP;
    FOR g IN 1..200 LOOP
        INSERT INTO groups (number, course, faculty_id) VALUES ('LOAD-' || g, 1, f) RETURNING id INTO t;
        FOR i IN 1..25 LOOP
            INSERT INTO users (email, password_hash, full_name, consent_version)
            VALUES (format('load%s-%s@mai.education', g, i), 'x', 'Нагрузочный Студент', 'v1') RETURNING id INTO u;
            INSERT INTO students (id, group_id) VALUES (u, t);
        END LOOP;
    END LOOP;
    FOR d IN SELECT generate_series(current_date - 100, current_date - 1, interval '1 day')::date LOOP
        CONTINUE WHEN extract(isodow FROM d) IN (6, 7);
        FOR g IN SELECT id FROM groups WHERE number LIKE 'LOAD-%' LOOP
            FOR i IN 1..3 LOOP
                INSERT INTO lessons (lesson_date, kind, teacher_id, subject_id, slot_no)
                VALUES (d, 'practice', (SELECT id FROM teachers WHERE mai_code = 'load-t' || ((g + i) % 40 + 1)),
                        subj, i + 3 * ((g / 40) % 2))
                ON CONFLICT (teacher_id, lesson_date, slot_no) DO NOTHING
                RETURNING id INTO lid;
                IF lid IS NOT NULL THEN
                    INSERT INTO lesson_groups VALUES (lid, g);
                END IF;
            END LOOP;
        END LOOP;
    END LOOP;
END $$;

-- Bulk marks: 85 % present.
INSERT INTO attendances (lesson_id, group_id, student_id, status, marked_at)
SELECT lg.lesson_id, lg.group_id, st.id,
       CASE WHEN (st.id * 7 + lg.lesson_id * 13) % 100 < 85 THEN 'present' ELSE 'absent' END::attendance_status,
       msk(le.lesson_date, '10:00')
  FROM lesson_groups lg JOIN lessons le ON le.id = lg.lesson_id
  JOIN groups g ON g.id = lg.group_id AND g.number LIKE 'LOAD-%'
  JOIN students st ON st.group_id = lg.group_id
 ORDER BY st.id;
ANALYZE;
SELECT count(*) AS marks FROM attendances;
SELECT count(*) AS movements FROM point_movements;
SELECT count(*) AS audit_rows FROM audit_log;
SELECT pg_size_pretty(pg_database_size(current_database())) AS db_size;

-- 1. Reconciliation of all balances (TS-3: <= 1 min).
SELECT count(*) AS mismatches FROM reconcile_balances();
-- 2. Marking list of one lesson (FT-13) and one student's history page (FT-7).
EXPLAIN (ANALYZE, BUFFERS OFF, COSTS OFF, TIMING OFF, SUMMARY ON)
SELECT st.id, u.full_name, a.status FROM lesson_groups lg JOIN students st ON st.group_id = lg.group_id
  JOIN users u ON u.id = st.id LEFT JOIN attendances a ON a.lesson_id = lg.lesson_id AND a.student_id = st.id
 WHERE lg.lesson_id = (SELECT max(lesson_id) FROM lesson_groups) AND u.is_active ORDER BY u.full_name;
EXPLAIN (ANALYZE, BUFFERS OFF, COSTS OFF, TIMING OFF, SUMMARY ON)
SELECT * FROM v_point_history WHERE student_id = (SELECT max(id) FROM students)
 ORDER BY created_at DESC LIMIT 50;
-- 3. Correction of 150 marks of one day in one transaction (like a full re-submit).
BEGIN;
UPDATE attendances SET status = CASE status WHEN 'present' THEN 'absent'::attendance_status ELSE 'present' END
 WHERE id IN (SELECT id FROM attendances ORDER BY id DESC LIMIT 150);
ROLLBACK;
