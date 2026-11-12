-- revoke_role.sql: снять роль (для teacher связь снимется сама)
DELETE FROM mai.user_roles
 WHERE user_id = (SELECT id FROM mai.users WHERE email = lower(:'email'))
   AND role_id = (SELECT id FROM mai.roles WHERE code = :'role');
