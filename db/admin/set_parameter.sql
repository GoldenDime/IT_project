-- set_parameter.sql: изменить параметр; неверное значение отклонит CHECK
UPDATE mai.parameters SET value = :'value' WHERE code = :'code';
