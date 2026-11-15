# coding: utf-8
"""Render the reviewed Solution as a vector PDF and a PNG preview.

Run from any directory. Requires reportlab, pypdfium2 and a Cyrillic font.
This is a target design, not a generated inventory of implemented Go code.
"""
from pathlib import Path
from xml.sax.saxutils import escape

import pypdfium2 as pdfium
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parent
BASE = '4. Конструирование - 11 - Solution весь путь - 2026-11-13'
WIDTH, HEIGHT = 1800, 2850
INK, BLUE, GREEN, MUTED = '#14283E', '#2467A4', '#247C69', '#52687B'


def register_fonts():
    pairs = [
        (Path('/System/Library/Fonts/Supplemental'), 'Arial.ttf', 'Arial Bold.ttf'),
        (Path('/usr/share/fonts/truetype/dejavu'), 'DejaVuSans.ttf', 'DejaVuSans-Bold.ttf'),
    ]
    for directory, regular, bold in pairs:
        if (directory / regular).exists() and (directory / bold).exists():
            pdfmetrics.registerFont(TTFont('Body', str(directory / regular)))
            pdfmetrics.registerFont(TTFont('Bold', str(directory / bold)))
            return
    raise RuntimeError('Install Arial or DejaVu Sans with Cyrillic support')


def render():
    register_fonts()
    path = ROOT / (BASE + '.pdf')
    c = canvas.Canvas(str(path), pagesize=(WIDTH, HEIGHT), invariant=1)
    c.setTitle('Solution v2.0: ER v2.1, Go services and admin API')
    c.setAuthor('MAI loyalty project')
    c.setFillColorRGB(1, 1, 1)
    c.rect(0, 0, WIDTH, HEIGHT, fill=1, stroke=0)

    def text(x, top, value, width, size=17, bold=False, color=INK, max_height=None):
        style = ParagraphStyle('text', fontName='Bold' if bold else 'Body', fontSize=size,
                               leading=size * 1.35, textColor=color, spaceAfter=0)
        paragraph = Paragraph(escape(value).replace('\n', '<br/>'), style)
        _, height = paragraph.wrap(width, HEIGHT)
        if max_height is not None and height > max_height:
            raise ValueError(f'Text overflow: {value[:80]} ({height} > {max_height})')
        paragraph.drawOn(c, x, HEIGHT - top - height)
        return height

    def box(x, top, width, height, title, lines, fill='#F2F7FC', accent=BLUE, size=17):
        c.setFillColor(fill)
        c.setStrokeColor('#CAD8E4')
        c.roundRect(x, HEIGHT-top-height, width, height, 12, fill=1, stroke=1)
        c.setFillColor(accent)
        c.roundRect(x, HEIGHT-top-7, width, 7, 3, fill=1, stroke=0)
        title_height = text(x+18, top+20, title, width-36, 21, True, accent)
        offset = 20+title_height+13
        text(x+18, top+offset, '\n'.join(lines), width-36, size,
             max_height=height-offset-14)

    def arrow(x1, y, x2):
        c.setStrokeColor(BLUE)
        c.setLineWidth(2)
        c.line(x1, HEIGHT-y, x2, HEIGHT-y)
        c.line(x2-8, HEIGHT-y+5, x2, HEIGHT-y)
        c.line(x2-8, HEIGHT-y-5, x2, HEIGHT-y)

    def heading(top, title, subtitle=None):
        text(42, top, title, WIDTH-84, 28, True)
        if subtitle:
            text(42, top+42, subtitle, WIDTH-84, 17, color=MUTED)

    text(42, 32, 'SOLUTION / ВЕСЬ ПУТЬ', 1300, 38, True)
    text(42, 90, 'МВП 0 • ER v2.1 • Go + PostgreSQL • редакция 15.11.2026', 1700, 22, color=BLUE)
    text(42, 130, 'Целевой проект. SQL-проведение и права ещё адаптируются; схема не означает готовность backend.', 1710, 18, color=MUTED)

    xs, card_w = [42, 488, 934, 1380], 378
    box(xs[0], 190, card_w, 300, 'Пользователи и клиент', [
        'Студент / teacher / shop', 'Браузер • Kotlin/Wasm',
        'Первый вход: согласие + пароль', 'Ведомость: expected_version',
        'Баланс: доступно и долг', 'Повторы: прежний UUID',
    ])
    box(xs[1], 190, card_w, 300, 'HTTPS / proxy', [
        'Caddy 2 • :443, :80 → :443', 'Статика /srv/app',
        '/api/v1 → api:8080', 'JSON + Bearer token',
        'Фото → files-сервис', 'healthz / readyz',
    ])
    box(xs[2], 190, card_w, 300, 'Go / api', [
        'handler → service → store', 'auth, accounts, teachers',
        'attendance, shop → points', 'admin → общие сервисы',
        'Права, суммы, блокировки', 'Одна транзакция действия',
    ])
    box(xs[3], 190, card_w, 300, 'PostgreSQL 16', [
        'mai_points / mai • :5432', '20 бизнес + sessions + auth_codes*',
        'FK, CHECK, UNIQUE, история', 'ledger_apply: ledger → balances',
        'Аудит: user_id + db_user', 'Go не обновляет баланс дважды',
    ], fill='#EDF7F3', accent=GREEN)
    for i in range(3):
        arrow(xs[i]+card_w+6, 335, xs[i+1]-9)

    box(42, 530, 405, 220, 'Администратор', [
        '/api/v1/admin/* → Go → БД', 'Роль admin: только bootstrap',
        'Teacher/shop, группы, П-1…П-4', 'Поздняя коррекция: причина',
        'Кабинет admin: МВП 1',
    ], size=16)
    box(479, 530, 405, 220, 'Worker / Go', [
        '03:00: импорт МАИ, 14 дней', 'Все группы загружены до записи',
        'Раз в час: сверка балансов', 'Один студент → одна транзакция',
        'Свежий SUM после FOR UPDATE',
    ], size=16)
    box(916, 530, 405, 220, 'Файлы и сопровождение', [
        'Фото: S3 / MinIO; JSON-логи', 'Миграции / bootstrap / demo seed',
        'Mai_app без прав владельца', 'Копии: будущая эксплуатация',
        'Healthcheck не перезапускает',
    ], size=16)
    box(1353, 530, 405, 220, 'Окружение', [
        'Сайт МАИ: HTTPS, только чтение', 'Нет подтверждённого ID занятия',
        'GUID преподавателя подтверждён', 'Почта: Mailpit / SMTP МАИ',
        'SSO: последующий этап',
    ], size=16, fill='#F4F5F7', accent=MUTED)

    heading(792, 'СКВОЗНОЙ ПУТЬ 0–12', 'Для HTTP указан путь без общего /api/v1. Каждый успешный ответ об изменении следует после COMMIT.')
    rows = [
        ('0', 'Подготовка', 'Миграции, сид, bootstrap admin', 'Схема, параметры, роли, слоты; штатные изменения через API'),
        ('1', 'Расписание', 'Worker / bsserver import [--file]', 'Новые занятия; прежние неизменны и не удаляются при исчезновении из источника'),
        ('2', 'Студент', 'consent → register → me/student', 'Users + сессия с согласием; students + нулевой баланс атомарно'),
        ('3', 'Преподаватель', 'admin/teachers → login → onboarding', 'GUID; временный пароль; согласие, смена пароля и новая сессия вместе'),
        ('4', 'Магазин: роль', 'Регистрация → admin назначает shop', 'User_roles; права читаются на каждом запросе'),
        ('5', 'Ведомость', 'GET/PUT teacher/lessons/{id}/attendance', 'Ревизия; lessons → balances; отметки + operations + ledger + аудит'),
        ('6', 'Исправление', 'Teacher / admin attendance-corrections', 'Полная компенсация; долг допустим; позднее начисление: сумма и причина'),
        ('7', 'Баллы', 'student/balance, movements, attendance', 'Balance / available / debt; история операций; ежечасная сверка'),
        ('8', 'Каталог', 'shop/products, PATCH, photo', 'Expected_stock сравнивается под блокировкой; конфликт → 409'),
        ('9', 'Покупка', 'POST student/orders: expected_price + UUID', 'Баланс → товар; purchase_price, placed/revision=1, ledger −цена, stock −1'),
        ('10', 'Выдача', 'shop/orders/by-code → issue', 'Блокировка заказа; placed → issued; не себе; ledger не создаётся'),
        ('11', 'Отмена / возврат', 'student/.../cancel / shop/.../return', 'Заказ → баланс → товар; компенсация + событие + stock +1 атомарно'),
        ('12', 'Аудит', 'Каждое изменение / admin API', 'Audit_log: старое/новое, автор, db_user, причина; история защищена'),
    ]
    columns = [(42, 58), (100, 240), (340, 590), (930, 828)]
    table_top = 875
    headers = ['№', 'Шаг', 'Запрос / инициатор', 'Результат и транзакционная граница']
    c.setFillColor(BLUE)
    c.rect(42, HEIGHT-table_top-48, 1716, 48, fill=1, stroke=0)
    for (x, w), value in zip(columns, headers):
        text(x+10, table_top+12, value, w-20, 17, True, '#FFFFFF')
    for i, row in enumerate(rows):
        top=table_top+48+i*57
        c.setFillColor('#F1F6FA' if i%2 == 0 else '#FFFFFF')
        c.rect(42, HEIGHT-top-57, 1716, 57, fill=1, stroke=0)
        for j, ((x,w), value) in enumerate(zip(columns,row)):
            text(x+10, top+10, value, w-20, 16, j==0, max_height=44)

    heading(1707, 'ДАННЫЕ И ОСНОВАНИЯ', '22 таблицы из миграций; бизнес-сценарии выполняет Go.')
    data = [
        ('Доступ', ['users: id, email, password_hash, full_name,', 'is_active, must_change_password,', 'consent_at/version, created_at', 'roles: id, code, name', 'user_roles: user_id, role_id, assigned_at']),
        ('Сессии, параметры, аудит', ['sessions: token_hash, user_id, created_at,', 'expires_at, last_seen_at', 'parameters: code, value', 'audit_log: id, table_name, record_id, old/new_value,', 'changed_at, user_id, db_user']),
        ('Вуз и проекция', ['faculties: id, name, mai_code', 'groups: id, number, course, faculty_id', 'students: id, group_id', 'balances: student_id, value, updated_at, checked_at', 'Value со знаком; students → balances 1:1']),
        ('Преподаватель и слоты', ['teachers: id, full_name, email, mai_code, user_id', 'subjects: id, name', 'time_slots: slot_no, starts_at, ends_at', 'GUID → явная связь аккаунта', 'Импорт сохраняет teachers.user_id']),
        ('Занятия и отметки', ['lessons: id, lesson_date, kind, room, mai_code,', 'teacher_id, subject_id, slot_no, attendance_version,', 'attendance_submitted_at, creation_xid', 'lesson_groups: lesson_id, group_id', 'attendances: id, status, marked_at, lesson_id, group_id, student_id']),
        ('Операция и движение', ['operations: id, type, student_id, attendance_id/', 'order_id, user_id, db_user, idempotency_key,', 'original_operation_id, created_at, creation_xid', 'ledger: id, operation_id, student_id, amount, created_at', 'Основание + студент совпадают; история неизменяема']),
        ('Товар', ['products: id, name, description, photo_path,', 'price, stock, on_sale', 'Expected_price ≠ price → 409 price_changed', 'PATCH: expected_stock → новое stock', 'Несовпадение → 409, откат всего PATCH']),
        ('Заказ и события', ['orders: id, pickup_code, purchase_price,', 'student_id, product_id, created_at', 'order_events: id, order_id, event_type, revision,', 'occurred_at, user_id', 'Статус по max(revision), не по времени']),
        ('Компенсации и ключи', ['UNIQUE original_operation_id: одна компенсация', 'Полная обратная сумма; отменять её нельзя', 'UUID уникален по user_id, иначе по db_user', 'Ledger.operation_id + student_id → operations', 'auth_codes*: email + purpose, HMAC, TTL, consumed_at']),
    ]
    for i,(title, lines) in enumerate(data):
        x=42+(i%3)*582
        top=1788+(i//3)*220
        box(x,top,552,205,title,lines,size=16,fill='#F4F8F6',accent=GREEN)

    heading(2480, 'ИНВАРИАНТЫ И ГРАНИЦЫ')
    box(42,2540,840,202,'Повторы и баланс',[
        'Старый expected_version → 409 и перечитывание ведомости.',
        'Тот же UUID + те же параметры → прежняя операция; другие → 409.',
        'Available=max(value,0); debt=max(−value,0); ledger неизменяем.',
        'Go решает и блокирует; ledger-триггер обновляет проекцию.',
        'Сверка: отдельный SUM после блокировки, checked_at при успехе.',
    ],size=16)
    box(918,2540,840,202,'Первый вход и открытые вопросы',[
        'До согласия + нового пароля доступны только onboarding и logout.',
        'Admin API использует общий Go-код; назначение admin только bootstrap.',
        'Занятие неизменно; распознавание реальных переносов вне МВП 0.',
        'Аудит без ФИО/почты; основание ПДн до согласия ещё открыто.',
        'В БД 4 технические функции; права DML для сервисов Go.',
    ],size=16,fill='#FFF7EC',accent='#9A631C')
    text(42,2780,'Рисунок 5.10 • Источник: render_solution.py • Требования и контракты: пояснительная записка, разделы 2.3 и 5',1716,15,color=MUTED)
    c.showPage()
    c.save()
    document=pdfium.PdfDocument(str(path))
    page=document[0]
    page.render(scale=1.5).to_pil().save(ROOT/(BASE+'.png'),optimize=True)
    page.close()
    document.close()
    print(f'Rendered {BASE}: vector PDF and PNG')


if __name__ == '__main__':
    render()
