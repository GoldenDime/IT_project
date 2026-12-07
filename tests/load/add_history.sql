-- Add 5,000 legitimate attendance movements on a new historical day.
WITH lesson_day AS (
    SELECT (SELECT min(lesson_date) FROM lessons)-1 AS value
), created AS (
    INSERT INTO lessons(lesson_date,kind,teacher_id,subject_id,slot_no,attendance_submitted_at,attendance_version)
    SELECT d.value,'practice',t.id,s.id,1,now(),1
    FROM teachers t JOIN subjects s ON s.name='Load course' CROSS JOIN lesson_day d
    WHERE t.mai_code ~ '^load-t[0-9]+$' AND substring(t.mai_code FROM '[0-9]+')::int<=200
    RETURNING id,teacher_id
), linked AS (
    INSERT INTO lesson_groups(lesson_id,group_id)
    SELECT c.id,g.id FROM created c JOIN teachers t ON t.id=c.teacher_id
    JOIN groups g ON g.number='LOAD-'||substring(t.mai_code FROM '[0-9]+')
    RETURNING lesson_id,group_id
), marked AS (
    INSERT INTO attendances(lesson_id,group_id,student_id,status)
    SELECT lg.lesson_id,lg.group_id,s.id,'present' FROM linked lg JOIN students s USING(group_id)
    RETURNING id,lesson_id,student_id
), awarded AS (
    INSERT INTO operations(type,student_id,attendance_id,user_id,idempotency_key)
    SELECT 'attendance_award',m.student_id,m.id,t.user_id,gen_random_uuid()
    FROM marked m JOIN created c ON c.id=m.lesson_id JOIN teachers t ON t.id=c.teacher_id
    RETURNING id,student_id
)
INSERT INTO ledger(operation_id,student_id,amount) SELECT id,student_id,1 FROM awarded;
