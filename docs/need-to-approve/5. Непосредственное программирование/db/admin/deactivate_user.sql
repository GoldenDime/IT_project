-- deactivate_user.sql: отключить пользователя; сессии удалит триггер
UPDATE mai.users SET is_active = false WHERE email = lower(:'email');
