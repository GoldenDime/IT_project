-- link_teacher.sql: связать вручную аккаунт и запись расписания (список — v_unlinked_teacher_accounts)
UPDATE mai.teachers SET user_id = (SELECT id FROM mai.users WHERE email = lower(:'email'))
 WHERE id = :teacher_id AND user_id IS NULL;
