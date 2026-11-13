-- grant_role.sql: назначить роль. Переменные psql: :email, :role (teacher | shop)
BEGIN;
INSERT INTO mai.user_roles (user_id, role_id)
SELECT u.id, r.id FROM mai.users u, mai.roles r WHERE u.email = lower(:'email') AND r.code = :'role';
-- для teacher: проверить, связался ли аккаунт с расписанием
SELECT t.id, t.full_name FROM mai.teachers t JOIN mai.users u ON u.id = t.user_id WHERE u.email = lower(:'email');
COMMIT;
