# Solution: весь путь в деталях

Картинка: `docs/need-to-approve/4. Конструирование/diagrams/solution-весь-путь.png` (7200×5992, для печати и увеличения рядом лежит векторный `solution-весь-путь.pdf`). Версия 1.0 от 13.11.2026, на подтверждении. Предлагаемый номер — рисунок 5.10 записки; опирается на `docs/need-to-approve/записка/05-1-сервер.md`, `05-2-база-данных.md`, `05-5-интеграции-и-эксплуатация.md`, `04-замысел-и-архитектура.md` (4.9) и `docs/need-to-approve/3. Тех проект/путь-пользователя.md` (v2.0).

Это локальная (детальная) схема из пары «весь путь». Парная укрупнённая — `архитектура-весь-путь.png`. Расположение элементов то же: пользователи слева, клиент, сервер, база данных справа, фоновые задачи и скрипты во втором ряду, окружение сверху и снизу. Отличие в масштабе: здесь видно, на чём работает каждая часть.

Нотация: C4, совмещены диаграмма развёртывания, компоненты (уровень 3) и сценарий (C4 dynamic). Сплошная рамка — узел (устройство или сервер), пунктирная рамка — сеть docker compose, синий прямоугольник — контейнер системы, белая карточка с синей рамкой — служебный сервис стенда (не контейнер системы), белая плашка — компонент, цилиндр — хранилище данных, серый — внешняя система, пунктирная белая карточка — после МВП 0. Моноширинным шрифтом набраны имена из кода и конфигурации. Цветные кружки — шаги пути 0–12, цвет — подсистема.

Показан основной вариант: демо-стенд на одном узле, localhost, docker compose (решение PM 12.11.2026). При внедрении тот же состав работает на сервере МАИ.

## Узлы и сервисы

Устройство пользователя — смартфон или ПК, браузер с WasmGC (Chrome и Edge 119+, Firefox 120+, Safari 18.2+):
- Клиентское приложение [Kotlin, Compose Multiplatform, веб, Kotlin/Wasm]:
  - общие экраны (2, 3, 4): регистрация (почта, код из письма, пароль, ФИО, согласие на обработку ПДн), вход, выбор факультета, курса и группы, экран «роль ещё не назначена»;
  - кабинет преподавателя (5, 6): занятия на выбранный день, список групп занятия («присутствовал» или «пропуск»), отправка, исправление до 23:59;
  - кабинет студента (7, 9, 11): баланс и история движений, посещаемость, витрина, покупка, мои заказы с кодом выдачи, отмена заказа до выдачи;
  - кабинет сотрудника магазина (8, 10, 11): каталог (название, описание, фото, цена, остаток), поиск заказа по коду, выдача, возврат в течение 14 дней;
  - обращение к API: префикс `/api/v1`, заголовок `Authorization: Bearer ‹токен›`, токен сессии в `localStorage` (14 дней), покупка с `request_id` (повтор не создаёт второй заказ).

Демо-стенд — ноутбук команды, localhost: 4 ядра, 8 ГБ, Docker Engine 24+, compose v2. Внутри — docker compose, проект `bs`, сеть `bs_internal`, наружу открыт только `proxy`:
- `proxy` — обратный прокси [caddy:2]: наружу `:443` и `:80` → 443; TLS 1.2 и 1.3, HTTP/2, на localhost `tls internal`; статика клиента из `/srv/app`; `/api/*`, `/healthz`, `/readyz` → `api:8080`; заголовки CSP, HSTS, nosniff.
- `mailpit` — почта стенда [axllent/mailpit, только профили demo и dev]: SMTP `:1025`, веб-интерфейс `:8025`.
- `api` — API-сервер [образ `bs-server`, `bsserver serve`, Go 1.24+, `:8080` только внутри сети]. Компоненты:
  - HTTP-маршрутизатор [chi v5]: префикс `/api/v1`, `request_id` каждому запросу, восстановление после сбоя обработчика, журнал запросов, лимит размера тела, режим обслуживания, лимит запросов по IP, `/healthz` и `/readyz`;
  - аутентификация и права [auth]: Bearer-токен → SHA-256 → `sessions` → `Principal`; студент — `RequireStudent`; преподаватель — `RequireRole(teacher)` и `RequireLinkedTeacher`; магазин — `RequireRole(shop)`; роли читаются из базы на каждый запрос; пароль Argon2id;
  - модули предметной области (обработчик → сервис → хранилище): учётные записи `accounts` (2, 3, 4), расписание преподавателя `schedule` (5), посещаемость `attendance` (5, 6), баллы `points` (7), каталог `shop` (8), заказы `shop` (9, 10, 11);
  - доступ к БД [platform/db]: pgx v5 + sqlc, пул 20 соединений, `WithTx` (транзакция с `app.user_id`), повтор при `40P01` и `40001` до 3 раз, ошибки базы MA… → коды API, роль `mai_app`;
  - общие компоненты: почтовый модуль `mailer` (2, 3, 4), код подтверждения `auth/otp` (HMAC-SHA256, 6 цифр, окно П-4, в базе не хранится), параметры `params` (П-1…П-4 из базы, кэш 30 с), файлы `files` (фото товара JPEG или PNG до 5 МБ; 8), лог событий `eventlog` (события ТС-8, строки JSON; 12).
- `db` — база данных [postgres:16, база `mai_points`, схема `mai`, `:5432` внутри сети, том `bs_pgdata`]:
  - таблицы (19 и техническая `sessions`) по блокам: A `users`, `roles`, `user_roles`, `parameters`, `audit_log`, `sessions` (0, 2, 3, 4, 12); B `faculties`, `groups`, `students`, `balances` (1, 2, 7); C `teachers`, `subjects`, `time_slots`, `lessons`, `lesson_groups`, `attendances` (0, 1, 3, 5, 6); D `point_movements` (5, 6, 7, 9, 11); E `products`, `orders`, `order_events` (8, 9, 10, 11);
  - представления: `v_*` — 6 для приложения, `m_*` — 14 для метрик;
  - роли PostgreSQL: `mai_app` (сервер), `mai_admin` (личные логины), `mai_migrator`, `mai_report`, `mai_backup`, `mai_owner` (владелец, без входа);
  - что база делает сама (триггеры и функции):
    - баланс вместе со студентом (2): `students_guard` → `students_create_balance` → `balances.value` = 0;
    - связь преподавателя с расписанием (3): `user_roles_teacher_link` → `link_teacher()` → `teachers.user_id`; после импорта — `link_all_teachers()`;
    - начисление за посещение (5, 6): `attendances_guard` (автор, окно, группа, не себе) → `attendances_accrue` (`point_movements` +П-1, отмена, компенсация);
    - баланс не ниже нуля (5, 6, 9, 11): `point_movements_guard` → `point_movements_apply` → `balances`, CHECK `value >= 0`;
    - покупка одной транзакцией (9): `purchase()`: FOR UPDATE `balances` → `products`; `orders`, событие `placed`, движение −цена, остаток −1;
    - выдача, отмена, возврат (10, 11): `order_events_guard` (порядок, роль, не свой заказ, срок П-3) → `order_events_refund` (оплата отменена, остаток +1);
    - сверка баланса с историей (7): `reconcile_balances()` каждые 5 минут из фоновых задач;
    - журнал каждого изменения (12): `audit_row()` на всех таблицах → `audit_log` (было, стало, кто, когда; только дополняется);
  - транзакции: READ COMMITTED, порядок блокировок Заказ → Баланс → Товар.
- Файловое хранилище [тома Docker на диске узла]: том `bs_files` (`/var/lib/bs/files`, фото товаров; 8); том `bs_logs` (`/var/log/bs`: `app-api.log`, `app-worker.log`, `import.log`; JSON, ротация раз в сутки, 365 дней; 1, 12).
- `worker` — фоновые задачи [образ `bs-server`, `bsserver worker`, портов нет]: планировщик `time.Timer` (03:00 импорт, каждые 5 минут сверка, одна копия за счёт advisory-блокировки); командная строка (`bsserver import [--file]`, `reconcile`); импорт расписания `schedule/import` (источник: сайт МАИ или файл; сопоставление и проверка; запись одной транзакцией, upsert, исчезнувшие неотмеченные занятия удаляются; 1); связь преподавателей `link_all_teachers()` (3); сверка балансов `reconcile_balances()` (7); доступ к БД (пул 4, роль `mai_app`).
- Скрипты сопровождения [SQL, `db/admin` → `/ops` в `db`]: `grant_role` (3, 4), `revoke_role`, `set_parameter` (0), `change_group`, `link_teacher` (3), `fix_attendance` (6), `deactivate_user`, `anonymize_user`; запуск `psql -f /ops/‹скрипт›.sql` под личным логином из группы `mai_admin`.
- `migrate` — миграции и сид [разовый запуск]: `bsserver migrate up`, goose, миграции 0001…0010, до `api` и `worker`; сид `seed/0001_reference.sql`: П-1 = 1, П-2 = mai.education, mai.ru, П-3 = 14, П-4 = 15; роли teacher и shop; 7 пар (0).
- `backup` — резервные копии [ежедневно]: в 04:00 crond в образе `postgres:16` запускает `pg_dump -Fc` под ролью `mai_backup`, хранится 14 копий; после каждой копии `pg_restore --list`; архив фото товаров из `bs_files`.
- Запуск стенда (0): `docker compose --profile demo up -d`; порядок `db` → `migrate` → `api`, `worker` → `proxy`; `backup` и `mailpit` стартуют независимо; секреты — файлами (`./secrets`, `.env`), в образах и репозитории их нет; проверка `/healthz`, `/readyz`.
- Каталоги узла, подключённые в контейнеры: `./secrets` и `.env` (секреты), `./import` → `/import` (файл расписания для ручного импорта), `./backups` (копии базы и фото).

Окружение:
- ПО ВУЗа [почта МАИ, SMTP 587, STARTTLS] — при внедрении письмо с кодом уходит сюда; на стенде его перехватывает `mailpit`.
- SSO МАИ [OpenID Connect] — после МВП 0.
- БД ВУЗа [сайт расписания МАИ, `public.mai.ru/schedule/data`].
- Администратор БД (в МВП 0 участник команды), Администрация МАИ (решает П-1 и П-3).

## Связи

- Пользователи → клиентское приложение: как на укрупнённой схеме; студент и сотрудник связаны вне системы (называет код, получает мерч; 10).
- Клиентское приложение → `proxy`: HTTPS `:443` [TLS, REST, JSON, Bearer-токен]; первая загрузка — HTML, JS, `.wasm`.
- `proxy` → `api`: `/api/*` → `api:8080` [HTTP внутри сети].
- `api` → `db`: SQL `:5432` [роль `mai_app`, одна транзакция на операцию].
- `api` → `mailpit`: письмо с кодом [SMTP `:1025`]; `mailpit` → пользователи: на стенде письмо читают в веб-интерфейсе Mailpit, `localhost:8025` (2, 3, 4).
- `api` → ПО ВУЗа: при внедрении письмо с кодом [SMTP 587]. `api` → SSO МАИ: после МВП 0 вход [OpenID Connect].
- `api` → файловое хранилище: фото товаров, `app-api.log`. `worker` → файловое хранилище: логи.
- `worker` → `db`: SQL (импорт, связь, сверка) [`mai_app`]. Скрипты сопровождения → `db`: SQL [личный логин]. `migrate` → `db`: DDL, сид [`mai_migrator`]. `backup` → `db`: `pg_dump` [`mai_backup`].
- `worker` → БД ВУЗа: GET `groups.json`, `‹md5 номера группы›.json` [HTTPS :443, только чтение] (1).
- Администратор БД → скрипты сопровождения: `psql -f /ops/‹скрипт›.sql` (0, 3, 4, 6). Администратор БД → `worker`: `bsserver import [--file]` (1). Администрация МАИ → администратор БД: П-1, П-3.
- `./import` → `worker`; `backup` → `./backups`.

## Сутки системы

Панель слева внизу, время московское (регламент из 4.9):
- 00:00 — отметки прошедшего дня зафиксированы, дальше исправляет только администратор БД;
- 03:00 — импорт расписания на 14 дней, затем связь преподавателей;
- 04:00 — резервная копия базы и фото;
- до 09:00 — администратор БД смотрит лог импорта, расхождения сверки и несвязанных преподавателей;
- 09:00–21:30 — пары 1–7; отметка и исправление — с начала пары до 23:59;
- каждые 5 минут — сверка балансов с историей движений.

## Весь путь по шагам

Таблица под схемой: для каждого шага — кто и где начинает, какой запрос или команда уходит, что делает сервер, что меняется в базе данных и какие требования закрыты.

- 0 Подготовка. Администратор БД на узле стенда. `docker compose --profile demo up -d`; позже `set_parameter.sql`. Сервер: `migrate` (`bsserver migrate up`, затем сид). База: схема `mai` (20 таблиц, триггеры, роли); сид `parameters`, `roles`, `time_slots`. ФТ-3, ФТ-4.
- 1 Расписание. Планировщик в 03:00 или администратор БД вручную. GET `groups.json`, `‹md5›.json` с сайта МАИ; вручную `bsserver import [--file]`. Сервер: `worker`, импорт расписания, итог в `import.log`. База: upsert `faculties`, `groups`, `subjects`, `teachers`, `lessons`, `lesson_groups`; затем `link_all_teachers()`. ФТ-11, ФТ-10.
- 2 Регистрация студента. Студент, общие экраны. POST `/auth/register/code`, POST `/auth/register`, GET `/faculties`, GET `/groups`, POST `/me/student`. Сервер: учётные записи, код подтверждения, почтовый модуль. База: `users` (пароль Argon2id, согласие), `sessions`; `students` → `students_create_balance` → `balances` = 0. ФТ-1, ФТ-2, ФТ-5, ФТ-6.
- 3 Регистрация преподавателя. Преподаватель, затем администратор БД. Регистрация как на шаге 2 (без выбора группы); `grant_role.sql`, роль `teacher`. Сервер: учётные записи; после роли — `RequireLinkedTeacher`. База: `user_roles` → `user_roles_teacher_link` → `link_teacher()` → `teachers.user_id`. ФТ-1, ФТ-3, ФТ-10.
- 4 Регистрация сотрудника магазина. Сотрудник, затем администратор БД. Регистрация как на шаге 2 (без выбора группы); `grant_role.sql`, роль `shop`. Сервер: учётные записи; после роли — `RequireRole(shop)`. База: `users`, `sessions`, `user_roles`. ФТ-1, ФТ-3.
- 5 Отметка. Преподаватель, кабинет преподавателя. GET `/teacher/lessons?date=`; GET и PUT `/teacher/lessons/{id}/attendance`. Сервер: расписание преподавателя; посещаемость, одна транзакция на весь список. База: `attendances` → `attendances_guard` → `attendances_accrue`: `point_movements` +П-1 → `point_movements_apply` → `balances`. ФТ-12, ФТ-13, ФТ-16, ФТ-8.
- 6 Исправление. Преподаватель до 23:59; позже администратор БД. PUT `/teacher/lessons/{id}/attendance`; после полуночи `fix_attendance.sql`. Сервер: посещаемость, исправление в том же окне, что и отметка. База: начисление отменяется (`cancelled_at`); если баллы уже потрачены — компенсация (`compensates_id`); баланс не ниже 0. ФТ-15, ФТ-16.
- 7 Баланс и история. Студент, кабинет студента. GET `/student/balance`, GET `/student/movements`, GET `/student/attendance`. Сервер: баллы, посещаемость; `worker`: сверка каждые 5 минут. База: `balances`, `v_point_history`, `v_student_attendance`; `reconcile_balances()`. ФТ-6, ФТ-7, ФТ-14.
- 8 Каталог. Сотрудник магазина, кабинет сотрудника. GET и POST `/shop/products`, PATCH `/shop/products/{id}`, PUT `/shop/products/{id}/photo`. Сервер: каталог; файлы, фото в том `bs_files`. База: `products` (название, описание, `photo_path`, цена, остаток, на продаже). ФТ-17.
- 9 Покупка. Студент, кабинет студента. GET `/showcase`; POST `/student/orders` с `product_id` и `request_id`; GET `/student/orders`. Сервер: заказы, код выдачи из 6 символов; повтор запроса не создаёт второй заказ. База: `purchase()`: FOR UPDATE `balances` → `products`; `orders`, `order_events` placed, `point_movements` −цена, остаток −1. ФТ-17, ФТ-18.
- 10 Выдача. Студент называет код; сотрудник магазина, кабинет сотрудника. GET `/shop/orders/by-code/{code}`; POST `/shop/orders/{id}/issue`. Сервер: заказы, поиск по коду, сверка ФИО, выдача. База: `order_events` issued → `order_events_guard` (порядок событий, роль shop, не свой заказ). ФТ-19.
- 11 Отмена или возврат. Студент до выдачи; сотрудник магазина в течение 14 дней после выдачи. POST `/student/orders/{id}/cancel`; POST `/shop/orders/{id}/return`. Сервер: заказы, отмена или возврат. База: `order_events` cancelled или returned → `order_events_guard` (срок П-3) → `order_events_refund`: оплата отменена, остаток +1. ФТ-20.
- 12 Журнал. База данных и сервер, сами. Отдельного запроса нет: запись идёт внутри каждого шага 0–11. Сервер: лог событий, `app-api.log`, `app-worker.log`. База: `audit_row()` на всех таблицах → `audit_log` (было, стало, кто, когда). ФТ-9, ТС-8.

## Атрибутивный состав

Панель внизу слева: таблицы и столбцы базы `mai_points` по блокам A–E (подчёркнут первичный ключ, стрелка — внешний ключ). Источник — DDL из 5.2.3.

A. Доступ и служебное:
- `users`: id, email, password_hash, full_name, is_active, created_at, consent_at, consent_version.
- `roles`: id, code, name.
- `user_roles`: user_id → users, role_id → roles, assigned_at.
- `parameters`: code, value.
- `audit_log`: id, table_name, record_id, old_value, new_value (jsonb), changed_at, user_id → users.
- `sessions`: token_hash, user_id → users, created_at, expires_at, last_seen_at.

B. Вуз:
- `faculties`: id, name, mai_code.
- `groups`: id, number, course, faculty_id → faculties.
- `students`: id → users, group_id → groups.
- `balances`: student_id → students, value, updated_at, checked_at.

C. Расписание и посещаемость:
- `teachers`: id, full_name, email, mai_code, user_id → users.
- `subjects`: id, name.
- `time_slots`: slot_no, starts_at, ends_at.
- `lessons`: id, lesson_date, kind, room, mai_code, teacher_id → teachers, subject_id → subjects, slot_no → time_slots.
- `lesson_groups`: lesson_id → lessons, group_id → groups.
- `attendances`: id, status, marked_at, (lesson_id, group_id) → lesson_groups, student_id → students.

D. Баллы:
- `point_movements`: id, amount, created_at, cancelled_at, attendance_id → attendances, order_id → orders, compensates_id → point_movements.

E. Магазин:
- `products`: id, name, description, photo_path, price, stock, on_sale.
- `orders`: id, pickup_code (char(6)), purchase_price, student_id → students, product_id → products, request_id (uuid).
- `order_events`: id, order_id → orders, event_type, occurred_at, user_id → users.

Перечисления и файлы: `attendance_status` (present, absent); `lesson_kind` (lecture, practice, lab); `order_event_type` (placed, issued, cancelled, returned); файлы — `/var/lib/bs/files` (фото товаров), `/var/log/bs` (логи, строки JSON).

## Технический состав

Панель внизу справа: оборудование и программные средства.
- Устройство пользователя: смартфон или ПК; браузер с WasmGC: Chrome и Edge 119+, Firefox 120+, Safari 18.2+.
- Клиент: Kotlin, Compose Multiplatform, Kotlin/Wasm; статические файлы HTML, JS, `.wasm` в `/srv/app`.
- Узел стенда: ноутбук команды, 4 ядра, 8 ГБ ОЗУ; Docker Engine 24+ или Docker Desktop, compose v2.
- Узел при внедрении: сервер МАИ, Linux, 4 vCPU, 8 ГБ ОЗУ, диск 200 ГБ; тот же compose.
- Образы: `caddy:2`; `bs-server` (Go 1.24+, один исполняемый файл `bsserver`); `postgres:16`; `axllent/mailpit`.
- Библиотеки сервера: chi v5, pgx v5, sqlc, goose, Argon2id.
- Тома и каталоги: `bs_pgdata`, `bs_files`, `bs_logs`, `caddy_data`; `./import`, `./backups`, `./secrets`.
- Порты и протоколы: наружу 443 и 80; внутри сети 8080, 5432, 1025; Mailpit 8025 на localhost. HTTPS (TLS 1.2 и 1.3, HTTP/2), REST и JSON, SQL, SMTP.

## Какие расхождения источников учтены

Схема собрана из нескольких разделов, и в них есть разночтения. На схеме выбрано так:
- имя базы — `mai_points`, схема `mai` (как в 5.2, коде и тестах); в 5.1, 5.5 и на c4-развёртывании база названа `mai`;
- скрипты администратора — `db/admin`, в контейнере `/ops` (как в 5.2); в 5.5 и на c4-развёртывании — `ops/sql`;
- исполняемый файл — `bsserver` (как в 5.1); в 5.5 местами `server`;
- Go 1.24+ (как в 5.1); в 5.5 образ сборки `golang:1.23`;
- спорные числа импорта (одновременность, тайм-аут, порог отклонений) и формат файла ручного импорта (CSV в 5.2, JSON в 5.5) на схему не вынесены;
- клиент — веб, Kotlin/Wasm (решение 12.11); `c4-2-контейнеры.md` и раздел 4 всё ещё пишут «Android или браузер, решается до 19.11»;
- лог фоновых задач — `app-worker.log` (как в 5.5); `c4-3-фоновые-задачи.md` пишет `app.log`.
Раздел 5.3 (контракт API) ещё не написан, поэтому операции API взяты из 5.1; после одобрения 5.3 строку «Запрос или команда» надо сверить.

## Проверка

- Каждый контейнер рисунка 4.2 размещён на узле, каждый сервис compose из 5.5.6 показан; имена компонентов совпадают с рисунками 5.1 и 5.2 (C4 уровня 3).
- Все 20 таблиц DDL есть в цилиндре и в панели атрибутивного состава; столбцы сверены с 5.2.3 скриптом по тексту DDL.
- Каждый шаг 0–12 есть в таблице пути и на элементах схемы; ФТ-1…ФТ-20 покрыты.
- Статусов посещения два (`present`, `absent`), как в ФТ v2.0 и DDL.
- Автоматические проверки генератора: текст не выходит за блоки, подписи не накладываются, стрелки не пересекают чужие блоки.

Допущение: под «атрибутивным составом» понимается перечень данных (таблицы и их столбцы), под «техническим составом» — перечень технических и программных средств. Если преподаватель вкладывает в термины другой смысл, панели правятся без перерисовки схемы.

Генератор: `/mnt/project-files/arch-path/gen/d2.py` (общая библиотека `archlib.py`, общее содержимое `common.py`, рендер `shot.js`; запуск `run.sh d2 2`). Шрифты Inter и JetBrains Mono, иконки Lucide (лицензия ISC).
