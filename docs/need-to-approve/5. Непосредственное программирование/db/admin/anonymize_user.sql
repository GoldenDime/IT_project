-- anonymize_user.sql: обезличить деактивированного пользователя (152-ФЗ)
SELECT mai.anonymize_user((SELECT id FROM mai.users WHERE email = lower(:'email')));
