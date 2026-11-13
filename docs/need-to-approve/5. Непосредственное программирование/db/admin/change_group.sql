-- change_group.sql: перевести студента; старые посещения остаются со старой группой
UPDATE mai.students SET group_id = (SELECT id FROM mai.groups WHERE number = :'group')
 WHERE id = (SELECT id FROM mai.users WHERE email = lower(:'email'));
