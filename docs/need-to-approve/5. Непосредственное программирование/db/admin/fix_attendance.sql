-- fix_attendance.sql: исправить отметку после полуночи; баллы пересчитает триггер
UPDATE mai.attendances SET status = :'status'
 WHERE lesson_id = :lesson_id
   AND student_id = (SELECT id FROM mai.users WHERE email = lower(:'email'));
