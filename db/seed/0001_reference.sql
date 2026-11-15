-- Reference seed (FT-3, FT-4, D-6). Run by mai_migrator right after migrations,
-- before the first user registers. Idempotent.
SET search_path = mai;
BEGIN;
SET LOCAL ROLE mai_owner;

INSERT INTO parameters (code, value) VALUES
    ('points_per_lesson',   '1'),                        -- P-1
    ('email_domains',       'mai.education,mai.ru'),     -- P-2, first = student domain
    ('return_days',         '14'),                       -- P-3
    ('code_window_minutes', '15')                        -- P-4
ON CONFLICT (code) DO NOTHING;

INSERT INTO roles (code, name) VALUES
    ('teacher', 'Преподаватель'),
    ('shop',    'Сотрудник магазина'),
    ('admin',   'Администратор системы')
ON CONFLICT (code) DO NOTHING;

INSERT INTO time_slots (slot_no, starts_at, ends_at) VALUES
    (1, '09:00', '10:30'), (2, '10:45', '12:15'), (3, '13:00', '14:30'),
    (4, '14:45', '16:15'), (5, '16:30', '18:00'), (6, '18:15', '19:45'),
    (7, '20:00', '21:30')
ON CONFLICT (slot_no) DO NOTHING;

COMMIT;
