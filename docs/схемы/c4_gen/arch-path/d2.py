#!/usr/bin/env python3
"""D2. Solution: весь путь в деталях (узлы, сервисы compose, компоненты, порты, БД + трасса шагов 0–12)."""
import re
import sys

from archlib import Diagram, icon, badge, badges, stack, SUB, STEP_SUB, ARROW_SOFT
from common import STEPS, attr_panel, tech_panel, K, LEGEND_CSS, PANEL_CSS

W, H = 3600, 3096
d = Diagram(W, H)
M = 48


def F(s):
    return f'<span class="fk">→{s}</span>'


def c(s):
    return f'<code>{s}</code>'


# ------------------------------------------------------------------ header
d.over.append(f'<div class="title" style="left:{M}px;top:24px;font-size:48px">Solution: весь путь в деталях</div>')
d.over.append(f'<div class="subtitle" style="left:{M + 2}px;top:90px;font-size:20px">'
              '<b>Балльная система мотивации студентов</b> · МВП 0 · локальная (детальная) схема: демо-стенд на одном узле, '
              'docker compose; узлы, сервисы, компоненты, порты, таблицы и правила базы данных; цветные кружки — шаги пути 0–12</div>')
d.over.append(f'<div class="stamp" style="right:{M}px;top:36px;font-size:16px;text-align:right;line-height:1.45">'
              'Нотация C4: развёртывание, компоненты и сценарий<br>Версия 2.0 · 16.11.2026</div>')

# ------------------------------------------------------------------ geometry
R1Y, R1H = 420, 800                 # row 1: client, proxy, api, db
R1B = R1Y + R1H                     # 1220
R2Y, R2H = 1300, 320                # row 2: start card, files, worker, scripts, migrate, backup
R2B = R2Y + R2H                     # 1620
GAP12 = (R1B + R2Y) / 2             # 1260
YM = R1Y + R1H / 2                  # 820: main axis client -> proxy -> api -> db
HOSTY = 1652                        # host directories strip
R3Y = 1800                          # externals and administrators
LBL3 = 1762                         # labels between the node and row 3

# ------------------------------------------------------------------ zones
d.zone(440, 300, 544, 946, 'Устройство пользователя', sub='· смартфон или ПК', cls='node', ico='monitor-smartphone',
       tsize=15, tdx=22, tdy=14)
d.text(464, 342, 'браузер с WasmGC: Chrome и Edge 119+ · Firefox 120+ · Safari 18.2+', size=14.5)
d.zone(1144, 300, 2412, 1424, 'Демо-стенд', sub='· ноутбук команды, localhost · 4 ядра, 8 ГБ · Docker Engine 24+, compose v2',
       cls='node', ico='laptop', tsize=15, tdx=26, tdy=14, tpos='tr')
d.zone(1164, 346, 2372, 1290, 'docker compose', sub='· проект <code>bs</code> · сеть <code>bs_internal</code> · наружу открыт только <code>proxy</code>',
       cls='net', ico='boxes', tsize=15, tdx=22, tdy=14)
d.text(1170, HOSTY + 17, 'Каталоги узла, подключённые в контейнеры:', size=14.5, style='font-weight:650;color:#51627A;white-space:nowrap')

# ------------------------------------------------------------------ client
CX, CW = 460, 506
client = d.container('client', CX, R1Y, CW, R1H, 'Клиентское приложение',
                     '[Kotlin/Wasm, Compose Multiplatform · в браузере]', ico='app-window', hd=92, nm=24, tp=14.5)
cx, cw = CX + 18, CW - 36
ch = stack(cx, R1Y + 96, cw, [124, 132, 150, 132, 96], 12)
d.chip('scr-common', *ch[0], 'Общие экраны',
       'регистрация: почта → код из письма → пароль, ФИО, согласие · вход · сброс пароля по коду · первый вход преподавателя: смена пароля и согласие · выбор группы',
       steps=(2, 3, 4), st=14.8, pad='8px 14px')
c_t = d.chip('scr-teacher', *ch[1], 'Кабинет преподавателя',
             'занятия на выбранный день · пустой список групп занятия, «отметить всех» · отправка с ревизией ведомости · исправление до 23:59',
             steps=(5, 6), st=14.8, pad='8px 14px')
c_s = d.chip('scr-student', *ch[2], 'Кабинет студента',
             'доступные баллы, задолженность, история операций · посещаемость · витрина · покупка по показанной цене · мои заказы с кодом · отмена до выдачи',
             steps=(7, 9, 11), st=14.8, pad='8px 14px')
c_m = d.chip('scr-shop', *ch[3], 'Кабинет сотрудника магазина',
             'каталог: название, описание, фото, цена, остаток · поиск заказа по коду · выдача · возврат в течение 14 дней',
             steps=(8, 10, 11), st=14.8, pad='8px 14px')
d.chip('scr-api', *ch[4], 'Обращение к API',
       f'{c("/api/v1")} · {c("Authorization: Bearer ‹токен›")}<br>токен сессии 14 дней · операции с ключом идемпотентности (UUID): повтор не проводится дважды',
       cls='ghost', tt=15, st=13.5, pad='6px 14px')

# ------------------------------------------------------------------ people
PX, PW, PH, HEAD, OVER = 60, 240, 122, 44, 16


def person_at(id, chip, name, desc, ico):
    y = chip.cy - (HEAD - OVER) - (PH - (HEAD - OVER)) / 2
    return d.person(id, PX, round(y), PW, PH, name, desc, ico, head=HEAD, over=OVER, nm=20, ds=14.5)


p_t = person_at('teacher', c_t, 'Преподаватель', 'ведёт занятия,<br>отмечает посещаемость', 'presentation')
p_s = person_at('student', c_s, 'Студент', 'ходит на пары,<br>копит и тратит баллы', 'graduation-cap')
p_m = person_at('shopstaff', c_m, 'Сотрудник магазина', 'ведёт каталог,<br>выдаёт заказы', 'store')
ZPY = p_t.y - 78
ZPB = p_m.y2 + 22
d.zone(M, ZPY, 264, ZPB - ZPY, 'Пользователи', cls='soft', tsize=14.5, tdx=20, tdy=13)

for p, txt in ((p_t, 'отмечает<br>и исправляет'), (p_s, 'копит и тратит<br>баллы'), (p_m, 'ведёт каталог,<br>выдаёт по коду')):
    d.arrow([p.R(.5), client.Ly(p.cy)], tag=f'{p.id}->client')
    d.label((p.x2 + 440) / 2 + 2, p.cy, txt, size=14, pad='3px 8px')

hx = p_s.x2 + 26
hy = (p_s.y2 + p_m.y) / 2 - 2
d.arrow([p_s.R(.82), (hx, p_s.y + p_s.h * .82), (hx, p_m.y + p_m.h * .2), p_m.R(.2)], dashed=True, color=ARROW_SOFT,
        tail=True, r=12, width=2.3, hl=13, hw=10, tag='handover')
d.badge_row(hx, hy, (10,), 24, anchor='c')
d.label(hx + 18, hy, 'называет код,<br>получает мерч', size=13.5, cls='bare', pad='1px 3px', anchor='l')

# ------------------------------------------------------------------ proxy, mailpit
PRX, PRW = 1184, 256
proxy = d.container('proxy', PRX, 612, PRW, 416, 'Обратный прокси', 'caddy:2', ico='shield-check', kind='svc', svc='proxy',
                    hd=84, nm=20.5, tp=14, icosz=44, pad=16)
pr = stack(PRX + 14, 612 + 86, PRW - 28, [56, 58, 56, 58, 56], 8)
for (t, s), r in zip((
        ('наружу', f'{c(":443")} · {c(":80")} → 443'),
        ('TLS 1.2 и 1.3 · HTTP/2', f'на localhost — {c("tls internal")}'),
        ('клиент', f'статика из {c("/srv/app")}'),
        (f'{c("/api/*")} {c("/healthz")} {c("/readyz")}', f'→ {c("api:8080")}'),
        ('заголовки', 'CSP · HSTS · nosniff'),
), pr):
    d.chip('px-' + s[:8], *r, t, s, cls='tint', tt=14.5, st=13.5, pad='6px 12px')
# compact single-row variants for the short chips
mailpit = d.container('mailpit', PRX, 1062, PRW, 158, 'Почта стенда', '', ico='mails', kind='svc', svc='mailpit',
                      hd=76, nm=20.5, tp=14, icosz=44, pad=16)
d.chip('mp', PRX + 14, 1062 + 76, PRW - 28, 68, f'SMTP {c(":1025")} · веб {c(":8025")}', f'{c("axllent/mailpit")} · профили demo, dev', cls='tint', tt=14.5, st=13, pad='4px 12px')

# ------------------------------------------------------------------ API server
AX, AW = 1590, 830
api = d.container('api', AX, R1Y, AW, R1H, 'API-сервер',
                  f'образ {c("bs-server")} · {c("bsserver serve")} · Go 1.24+ · {c(":8080")} только внутри сети',
                  ico='server', hd=88, nm=24, tp=14.5, svc='api')
ix, iw = AX + 16, AW - 32            # 1606, 798
CY0, CH0 = R1Y + 92, 520             # component columns
d.extra_css += '''
.cp{position:absolute;background:#fff;border-radius:12px;padding:8px 12px;color:#0F1B2D;display:flex;flex-direction:column;box-shadow:0 1px 0 rgba(11,31,58,.08)}
.cp .cph{display:flex;justify-content:space-between;align-items:flex-start;gap:8px}
.cp .ctt{font-weight:650;line-height:1.18;letter-spacing:-.003em}
.cp .pk{font-family:'JetBrains Mono',monospace;font-size:12.5px;color:#1F5FA8;margin-top:2px;letter-spacing:-.02em}
.cp .ln{color:#3A4A60;line-height:1.3;margin-top:5px}
.cp .ln.dv{border-top:1px solid #E1E8F1;padding-top:8px;margin-top:8px}
.cp.tint{background:#E7F0FB}
.cp.fill .ln{flex:1 1 0;display:flex;align-items:center;margin-top:0;padding:4px 0}
.cp.fill .ln>span{display:block}
.cp.fill .cph{padding-bottom:8px}
.cp.ghost{background:rgba(255,255,255,.14);color:#fff;box-shadow:none}
.cp.ghost .ln{color:rgba(255,255,255,.93)}
.cp.ghost .pk{color:#D6E6FB}
.cp .mrow{display:flex;justify-content:space-between;align-items:center;margin-top:3px}
.colh{position:absolute;color:#fff;font-weight:650;white-space:nowrap;opacity:.95}
.colh i{font-style:normal;font-weight:400;opacity:.85}
.chev{position:absolute;color:#fff;opacity:.85;transform:translate(-50%,-50%)}
'''


def comp(id, x, y, w, h, title, pkg=None, lines=(), steps=(), cls='', tt=15, ls=13, bsize=23, pad='8px 12px', dv=False):
    b = badges(steps, bsize) if steps else ''
    pk = f'<div class="pk">{pkg}</div>' if pkg else ''
    ln = ''.join(f'<div class="ln{" dv" if dv else ""}" style="font-size:{ls}px"><span>{l}</span></div>' for l in lines)
    if dv == 'fill':
        cls += ' fill'
    d.blocks.append(f'<div class="cp blk {cls}" data-id="{id}" data-fit="{id}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;padding:{pad}">'
                    f'<div class="cph"><div><div class="ctt" style="font-size:{tt}px">{title}</div>{pk}</div>{b}</div>{ln}</div>')


def chev(x, y, size=22):
    d.over.append(f'<div class="chev" style="left:{x}px;top:{y}px">{icon("chevron-right", size, 2.6)}</div>')


RW_, AUW, MW, DBW, CG = 166, 188, 244, 134, 22
rx = ix
aux = rx + RW_ + CG
mx = aux + AUW + CG
dbx = mx + MW + CG
comp('router', rx, CY0, RW_, CH0, 'HTTP-маршру&shy;тизатор', 'chi v5', [
    f'{c("/api/v1")} и {c("/api/v1/admin/*")}', f'{c("request_id")} каждому запросу', 'восстановление после сбоя обработчика', 'журнал запросов',
    'лимит размера тела', 'режим обслуживания', 'лимит запросов по IP', f'{c("/healthz")}, {c("/readyz")}'], dv='fill', ls=14.2, tt=15.5)
comp('auth', aux, CY0, AUW, CH0, 'Аутентификация и права', 'auth', [
    f'Bearer-токен → SHA-256 → {c("sessions")} → {c("Principal")}',
    f'студент: {c("RequireStudent")}',
    f'преподаватель: {c("RequireRole(teacher)")}; до смены пароля и согласия — только onboarding',
    f'магазин: {c("RequireRole(shop)")} · admin: {c("RequireRole(admin)")}',
    'роли читаются из базы на каждый запрос',
    'пароль: Argon2id'], dv='fill', ls=14.2, tt=15.5)
d.over.append(f'<div class="colh" style="left:{mx}px;top:{CY0 - 1}px;font-size:13.5px;width:{MW}px;white-space:normal;line-height:1.25">'
              'Модули<br><i>обработчик → сервис → хранилище</i></div>')
mods = [
    ('Учётные записи и преподаватели', 'accounts', (2, 3, 4)),
    ('Расписание преподавателя', 'schedule', (5,)),
    ('Посещаемость', 'attendance', (5, 6)),
    ('Баллы: общее проведение', 'points', (5, 6, 7, 9, 11)),
    ('Каталог', 'shop', (8,)),
    ('Заказы', 'shop', (9, 10, 11)),
]
MY0 = CY0 + 42
mh = (CH0 - 42 - 5 * 8) / 6
for i, (t, pk, st) in enumerate(mods):
    yy = MY0 + i * (mh + 8)
    d.blocks.append(f'<div class="cp blk" data-id="mod-{t}" data-fit="mod-{t}" style="left:{mx}px;top:{yy:.1f}px;width:{MW}px;height:{mh:.1f}px;justify-content:center;padding:6px 12px">'
                    f'<div class="ctt" style="font-size:15.5px">{t}</div><div class="mrow"><span class="pk" style="margin:0">{pk}</span>{badges(st, 23)}</div></div>')
comp('dbacc', dbx, CY0, DBW, CH0, 'Доступ к БД', 'platform/db', [
    'pgx v5 + sqlc', 'пул: 20 соединений', f'{c("WithTx")}: транзакция сервиса, блокировки, {c("app.user_id")}',
    f'повтор при {c("40P01")}, {c("40001")}: до 3 раз', 'нарушение ограничений → коды API', f'роль {c("mai_app")}'], dv='fill', ls=14.2, tt=15.5)
for xx in (rx + RW_ + CG / 2, aux + AUW + CG / 2, mx + MW + CG / 2):
    chev(xx, CY0 + CH0 / 2)

# shared components strip
SY = CY0 + CH0 + 14
d.over.append(f'<div class="colh" style="left:{ix}px;top:{SY}px;font-size:13.5px">Общие компоненты</div>')
SH = R1B - 16 - (SY + 24)
SWS = [178, 166, 128, 150, 136]
shared = [
    ('Почтовый<br>модуль', 'mailer', ['код регистрации или сброса по SMTP'], (2, 4)),
    ('Код подтверждения', 'auth/otp', ['случайные 6 цифр; в базе только HMAC, срок П-4'], (2,)),
    ('Параметры', 'params', ['П-1…П-4 из базы в транзакции'], ()),
    ('Фото товаров', 'files · S3', ['JPEG или PNG до 5 МБ, новый ключ'], (8,)),
    ('Лог событий', 'eventlog', ['события ТС-8, строки JSON'], (12,)),
]
sxx = ix
for (t, pk, ln, st), sww in zip(shared, SWS):
    comp('sh-' + pk, sxx, SY + 24, sww, SH, t, pk, ln, steps=st, tt=14.5, ls=13.2, bsize=20, pad='7px 10px')
    sxx += sww + 10

# ------------------------------------------------------------------ database
DX, DW = 2640, 872
db = d.cylinder('db', DX, R1Y, DW, R1H, 'База данных',
                f'[<code>db</code> · postgres:16 · база <code>mai_points</code>, схема <code>mai</code> · <code>:5432</code> внутри сети · том <code>bs_pgdata</code>]',
                ry=30, hd=74, nm=24, tp=14.5)
dx0, dwi = DX + 20, DW - 40          # 2660, 832
TY = R1Y + 60 + 78                   # 558
LW = 322
d.over.append(f'<div class="colh" style="left:{dx0}px;top:{TY}px;font-size:13.5px">Таблицы: 22</div>')
tbl = [
    ('A', 'Доступ и служебное', 'users · roles · user_roles · parameters · audit_log · sessions · auth_codes', (0, 2, 3, 4, 12), 92),
    ('B', 'Вуз', 'faculties · groups · students · balances', (1, 2, 7), 70),
    ('C', 'Расписание и посещаемость', 'teachers · subjects · time_slots · lessons · lesson_groups · attendances', (0, 1, 3, 5, 6), 108),
    ('D', 'Баллы', 'operations · ledger', (5, 6, 7, 9, 11), 54),
    ('E', 'Магазин', 'products · orders · order_events', (8, 9, 10, 11), 54),
]
ts = stack(dx0, TY + 26, LW, [t[4] for t in tbl], 8)
for (letter, t, s, st, _), r in zip(tbl, ts):
    d.blocks.append(
        f'<div class="cp blk" data-id="tb-{letter}" data-fit="tb-{letter}" style="left:{r[0]}px;top:{r[1]}px;width:{r[2]}px;height:{r[3]}px;padding:6px 12px;justify-content:center">'
        f'<div class="cph" style="align-items:center"><div class="ctt" style="font-size:14.5px"><span class="tl">{letter}</span>{t}</div>{badges(st, 21)}</div>'
        f'<div class="pk" style="line-height:1.32;margin-top:3px">{s}</div></div>')
ty2 = ts[-1][1] + ts[-1][3] + 8
comp('db-views', dx0, ty2, LW, 78, 'Представления', None,
     [f'{c("v_*")} — 6 для приложения: история баллов, посещаемость, заказы · {c("m_*")} — 15 для метрик'], cls='ghost', tt=14, ls=12.8, pad='6px 12px')
comp('db-roles', dx0, ty2 + 86, LW, R1B - 30 - 10 - (ty2 + 86), 'Роли PostgreSQL', None,
     [f'{c("mai_owner")} — владелец, миграции · {c("mai_app")} — сервер и фоновые задачи · {c("mai_admin")} — личные логины'],
     cls='ghost', tt=14, ls=12.8, pad='6px 12px')

RX_ = dx0 + LW + 14
RWd = dwi - LW - 14
d.over.append(f'<div class="colh" style="left:{RX_}px;top:{TY}px;font-size:13.5px">Технические механизмы базы <i>· правила выполняет Go</i></div>')
rules = [
    ('Правила — в сервисах Go', (5, 6, 9, 10, 11), f'права, окно отметки, переходы заказа, суммы, повтор по ключу; транзакция и блокировки: Заказ → Баланс → Товар', 70),
    ('Ограничения целостности', (5, 9), f'PK, FK, CHECK, UNIQUE: одна отметка на занятие, одна компенсация операции, ключ идемпотентности, {c("stock >= 0")}', 70),
    ('Проекция баланса', (5, 6, 9, 11), f'{c("ledger_apply()")}: AFTER INSERT {c("ledger")} → {c("balances.value")} += amount в той же транзакции', 70),
    ('Неизменяемая история', (5, 6, 9, 10, 11), f'{c("protect_history()")}, {c("deny_modification()")}: {c("operations")}, {c("ledger")}, {c("order_events")}, {c("audit_log")} без UPDATE и DELETE', 70),
    ('Защита поздних изменений', (5, 6), f'{c("creation_xid")} в {c("lessons")}, {c("operations")}: xid8 транзакции создания', 52),
    ('Коды подтверждения', (2,), f'{c("auth_codes")}: HMAC, срок, до 5 ошибок; погашение с действием', 52),
    ('Сверка баланса с историей', (7,), f'{c("points.ReconcileStudent")} раз в час: блокировка баланса, SUM({c("ledger")}), исправление с аудитом', 70),
    ('Журнал каждого изменения', (12,), f'{c("audit_row()")} → {c("audit_log")}: поля, было и стало без ФИО и почты, {c("user_id")}, {c("db_user")}', 70),
]
rs = stack(RX_, TY + 26, RWd, [r[3] for r in rules], 6)
for (t, st, chain, _), r in zip(rules, rs):
    d.blocks.append(
        f'<div class="cp blk" data-id="rl-{t[:6]}" data-fit="rl-{t[:10]}" style="left:{r[0]}px;top:{r[1]}px;width:{r[2]}px;height:{r[3]}px;padding:5px 12px;justify-content:center">'
        f'<div class="cph" style="align-items:center"><div class="ctt" style="font-size:14.5px">{t}</div>{badges(st, 21)}</div>'
        f'<div class="ln" style="font-size:12.8px;margin-top:2px;line-height:1.32">{chain}</div></div>')
ry2 = rs[-1][1] + rs[-1][3] + 5
d.over.append(f'<div class="colh" style="left:{RX_}px;top:{ry2}px;font-size:13.5px">READ COMMITTED <i>· функций в БД четыре, все технические</i></div>')
d.extra_css += '.tl{display:inline-grid;place-items:center;width:20px;height:20px;border-radius:6px;background:#2C6FBB;color:#fff;font-size:12px;font-weight:750;margin-right:7px;vertical-align:1px}'

# ------------------------------------------------------------------ row 2
# start card
STX, STW = 1184, 250
d.blocks.append(
    f'<div class="startc blk" data-id="start" data-fit="start" style="left:{STX}px;top:{R2Y}px;width:{STW}px;height:{R2H}px">'
    f'<div class="sth">{icon("play", 20, 2.2)}<span>Запуск стенда</span>{badges((0,), 23)}</div>'
    f'<div class="stc2"><code>docker compose --profile demo up -d</code></div>'
    '<div class="stl"><b>Порядок:</b> <code>db</code> → <code>migrate</code> → <code>api</code>, <code>worker</code> → <code>proxy</code></div>'
    '<div class="stl"><code>minio</code> и <code>mailpit</code> стартуют независимо</div>'
    '<div class="stl"><b>Секреты</b> — файлами: <code>./secrets</code>, <code>.env</code>; в образах и репозитории их нет</div>'
    '<div class="stl"><b>Проверка:</b> <code>/healthz</code>, <code>/readyz</code></div></div>')
d.extra_css += '''
.startc{position:absolute;border-radius:18px;background:#fff;border:2px solid #C3CEDD;padding:14px 16px;color:#33435A}
.startc .sth{display:flex;align-items:center;gap:9px;font-weight:700;font-size:18px;color:#12345C;margin-bottom:10px}
.startc .sth .bds{margin-left:auto}
.startc .stc2{background:#0F1B2D;color:#E6EEF8;border-radius:9px;padding:8px 10px;font-size:13.5px;line-height:1.35;margin-bottom:10px}
.startc .stl{font-size:13.8px;line-height:1.36;margin-bottom:8px}
.startc .stl b{color:#0F1B2D;font-weight:650}
.hostc{position:absolute;border-radius:11px;background:#fff;border:1.6px solid #C3CEDD;display:flex;align-items:center;gap:9px;padding:0 14px;font-size:14px;color:#33435A;white-space:nowrap}
.hostc svg{color:#51627A}
'''

FX, FW = 1464, 350
files = d.cylinder('files', FX, R2Y, FW, R2H, 'S3 / MinIO и логи', f'[{c("minio")} · {c(":9000")} внутри сети]', ico='folder-open',
                   ry=18, hd=70, nm=20.5, tp=14, icosz=42, pad=18)
fy = R2Y + 36 + 76
comp('f-photo', FX + 14, fy, FW - 28, 78, f'том {c("bs_minio")}', 'bucket products', ['фото товаров, уникальный ключ'], steps=(8,), tt=14.5, ls=13.2, pad='6px 12px')
comp('f-logs', FX + 14, fy + 86, FW - 28, 98, f'том {c("bs_logs")}', '/var/log/bs', [
    f'{c("app-api.log")} · {c("app-worker.log")} · {c("import.log")}; строки JSON'],
    steps=(1, 12), tt=14.5, ls=13.2, pad='6px 12px')

WX, WW = 1874, 720
worker = d.container('worker', WX, R2Y, WW, R2H, 'Фоновые задачи',
                     f'образ {c("bs-server")} · {c("bsserver worker")} · портов нет', ico='cog', hd=78, nm=22, tp=14.5,
                     icosz=44, pad=18, svc='worker')
wy, wh = R2Y + 80, R2H - 80 - 16
w1, w2, w3 = 196, 286, 186
wx1 = WX + 16
wx2 = wx1 + w1 + 10
wx3 = wx2 + w2 + 10
comp('w-sched', wx1, wy, w1, 132, 'Планировщик', 'time.Timer', [
    '03:00 — импорт; раз в час — сверка; одна копия: advisory-блокировка'], tt=14.5, ls=12.8, pad='6px 11px')
comp('w-cli', wx1, wy + 140, w1, wh - 140, 'Командная строка', None, [
    f'{c("bsserver import [--file]")}, {c("reconcile")}'], tt=14.5, ls=12.8, pad='6px 11px')
comp('w-import', wx2, wy, w2, wh, 'Импорт расписания', 'schedule/import', [
    'источник: сайт МАИ или файл',
    'сопоставление и проверка: группы, предметы, преподаватели, занятия на 14 дней',
    'запись одной транзакцией: upsert по GUID и ключу занятия; не загрузилась группа — откат; занятия не удаляются'], steps=(1,), tt=14.5, ls=12.8, pad='6px 11px', dv=True)
h3 = (wh - 16) / 3
comp('w-link', wx3, wy, w3, round(h3), 'Связь по GUID', None, ['сохраняется при импорте'], steps=(3,), tt=14, ls=12.5, bsize=21, pad='5px 10px')
comp('w-rec', wx3, round(wy + h3 + 8), w3, round(h3), 'Сверка балансов', None, ['раз в час, на студента'], steps=(7,), tt=14, ls=12.5, bsize=21, pad='5px 10px')
comp('w-db', wx3, round(wy + 2 * h3 + 16), w3, round(h3), 'Доступ к БД', None, [f'пул 4, роль {c("mai_app")}'], tt=14, ls=12.5, pad='5px 10px')

SX, SW = 2630, 330
scripts = d.container('scripts', SX, R2Y, SW, R2H, 'Технический bootstrap', f'[SQL · {c("db/admin")} · {c("psql")}]',
                      ico='terminal', hd=78, nm=18.5, tp=14, icosz=42, pad=16)
comp('sc-boot', SX + 14, R2Y + 82, SW - 28, 104, f'{c("bootstrap_admin.sql")}', None,
     ['назначает роль admin первому и следующим администраторам; HTTP API admin не назначает'], steps=(0,), cls='tint', tt=14.5, ls=12.8, pad='6px 11px')
comp('sc-how', SX + 14, R2Y + 194, SW - 28, R2H - 194 - 14, 'Запуск', None,
     [f'персональный логин из {c("mai_admin")}; прямой SQL попадает в {c("audit_log")} с {c("db_user")}'], cls='ghost', tt=13.5, ls=12.8, pad='5px 11px')

MGX, MGW = 2984, 252
migrate = d.container('migrate', MGX, R2Y, MGW, R2H, 'Миграции и сид', 'разовый', ico='git-branch', kind='svc', svc='migrate',
                      hd=78, nm=18, tp=14, icosz=40, pad=16)
comp('mg-1', MGX + 14, R2Y + 82, MGW - 28, 84, 'Миграции', None, [f'{c("bsserver migrate up")}, goose: 0001…0004 под {c("mai_owner")}, до {c("api")} и {c("worker")}'],
     cls='tint', tt=14.5, ls=12.8, pad='6px 11px')
comp('mg-2', MGX + 14, R2Y + 174, MGW - 28, R2H - 174 - 14, 'Сид', None,
     [f'справочный сид: П-1 = 1, П-2 = mai.education, mai.ru, П-3 = 14, П-4 = 15; роли teacher, shop, admin; 7 пар'],
     steps=(0,), cls='tint', tt=14.5, ls=12.8, pad='6px 11px')

BKX, BKW = 3260, 252
backup = d.container('backup', BKX, R2Y, BKW, R2H, 'Сброс стенда', 'по команде', ico='database-backup', kind='svc', svc='reset',
                     hd=78, nm=18, tp=14, icosz=40, pad=16)
comp('bk-1', BKX + 14, R2Y + 82, BKW - 28, 104, 'Исходный набор', None, ['миграции, справочный и демо-сид, тестовое расписание из файла, тестовые фото в MinIO'],
     cls='tint', tt=14.5, ls=12.8, pad='6px 11px')
comp('bk-2', BKX + 14, R2Y + 194, BKW - 28, R2H - 194 - 14, 'Резервных копий нет', None,
     ['в МВП стенд пересоздаётся; копии — этап эксплуатации'], cls='tint', tt=14.5, ls=12.8, pad='6px 11px')

# host directories
hi = d.html(2060, HOSTY, 330, 48, f'{icon("folder-open", 18, 2)}<span><code>./import</code> → <code>/import</code>: файл расписания</span>', cls='hostc blk', fit='h-import')
hb = d.html(BKX - 20, HOSTY, 292, 48, f'{icon("archive", 18, 2)}<span><code>./demo</code>: демо-сид и тестовые фото</span>', cls='hostc blk', fit='h-backups')
d.html(1560, HOSTY, 300, 48, f'{icon("lock", 18, 2)}<span><code>./secrets</code>, <code>.env</code>: секреты</span>', cls='hostc blk', fit='h-secrets')

# ------------------------------------------------------------------ externals, administrators
mail = d.container('mail', 1640, 150, 430, 96, 'ПО ВУЗа', '[почта МАИ · SMTP 587, STARTTLS]', ico='mail', kind='ext',
                   hd=96, nm=22, tp=15, icosz=48)
sso = d.container('sso', 2110, 150, 310, 96, 'SSO МАИ', '[OpenID Connect]', ico='key-round', kind='future',
                  hd=96, nm=22, tp=15, icosz=48)
site = d.container('site', 1500, R3Y + 10, 470, 106, 'БД ВУЗа', '[сайт расписания МАИ · <code>public.mai.ru/schedule/data</code>]',
                   ico='calendar-days', kind='ext', hd=106, nm=22, tp=14.5, icosz=48)
p_adm = d.person('admin', 2650, R3Y, 270, 126, 'Администратор', 'учётная запись admin;<br>технический доступ к узлу', 'user-cog',
                 head=HEAD, over=OVER, nm=19, ds=14.5)
p_gov = d.person('gov', 3050, R3Y, 260, 126, 'Администрация МАИ', 'решает: баллы за пару,<br>срок возврата', 'landmark',
                 head=HEAD, over=OVER, nm=19, ds=14.5)

# ------------------------------------------------------------------ arrows: main axis
d.arrow([client.R(.5), proxy.Ly(YM)], tag='client->proxy', width=3)
d.label(1064, YM, f'<b>HTTPS</b> {c(":443")}<br><span class="p">[TLS · REST, JSON ·<br>Bearer-токен]</span>', size=14, pad='4px 8px')
d.label(1064, YM + 74, 'первая загрузка:<br>HTML, JS, <code>.wasm</code>', size=13, cls='bare', pad='1px 3px')
d.arrow([proxy.Ry(YM), api.Ly(YM)], tag='proxy->api', width=3)
d.label((proxy.x2 + api.x) / 2, YM, f'{c("/api/*")}<br>→ {c("api:8080")}<br><span class="p">[HTTP<br>внутри сети]</span>', size=14, pad='4px 8px')
d.arrow([api.Ry(YM), db.Ly(YM)], tag='api->db', width=3)
d.label((api.x2 + db.x) / 2, YM, f'<b>SQL</b> {c(":5432")}<br><span class="p">[роль <code>mai_app</code> ·<br>одна транзакция<br>на операцию]</span>', size=14, pad='4px 9px')

# API -> mailpit (stand) ; mailpit -> people
ymp = mailpit.cy + 8
d.arrow([api.Ly(ymp), mailpit.Ry(ymp)], tag='api->mailpit')
d.label((proxy.x2 + api.x) / 2, ymp, f'письмо<br>с кодом<br><span class="p">[SMTP {c(":1025")}]</span>', size=13.5, pad='3px 8px')
ML = 1268
d.arrow([mailpit.Ly(ymp), (1064, ymp), (1064, ML), (M + 132, ML), (M + 132, ZPB)], dashed=True, color=ARROW_SOFT, r=20, tag='mailpit->people')
d.label(640, ML, 'письмо с кодом: на стенде его читают в веб-интерфейсе Mailpit, <code>localhost:8025</code>', steps=(2, 3, 4), size=14, bsize=23)

# API -> mail, SSO (outside the stand)
d.arrow([api.Tx(mail.cx), mail.Bx(mail.cx)], dashed=True, color=ARROW_SOFT, tag='api->mail')
d.label(mail.cx, 273, 'при внедрении: письмо с кодом <span class="p">[SMTP 587]</span>', size=14)
d.arrow([api.Tx(sso.cx), sso.Bx(sso.cx)], dashed=True, color=ARROW_SOFT, tag='api->sso')
d.label(sso.cx + 12, 273, 'после МВП 0: вход <span class="p">[OpenID Connect]</span>', size=14)

# API -> files, worker -> files
xf = 1700
d.arrow([api.Bx(xf), files.Tx(xf)], tag='api->files')
d.label(xf + 6, GAP12, f'фото <span class="p">[S3 API :9000]</span>, {c("app-api.log")}', size=14)
yw = R2Y + 236
d.arrow([worker.Ly(yw), files.Ry(yw)], tag='worker->files')
d.label((files.x2 + worker.x) / 2, yw - 20, 'логи', size=13, cls='bare', pad='1px 3px')

# worker -> DB (L-route through the gap between the rows), scripts / migrate / backup -> DB
xw = 2560
xin = 2700
d.arrow([worker.Tx(xw), (xw, GAP12 - 14), (xin, GAP12 - 14), db.Bx(xin)], r=14, tag='worker->db')
d.label(2440, GAP12 + 4, f'<b>SQL:</b> импорт, сверка <span class="p">[<code>mai_app</code>]</span>', size=14)
xsc = scripts.cx + 30
d.arrow([scripts.Tx(xsc), db.Bx(xsc)], tag='scripts->db')
d.label(xsc, GAP12 + 4, f'<b>SQL</b> <span class="p">[<code>mai_admin</code>]</span>', size=14)
d.arrow([migrate.Tx(migrate.cx), db.Bx(migrate.cx)], tag='migrate->db')
d.label(migrate.cx, GAP12 + 4, f'DDL, сид <span class="p">[<code>mai_owner</code>]</span>', size=14)
d.arrow([backup.Tx(backup.cx), db.Bx(backup.cx)], tag='backup->db')
d.label(backup.cx, GAP12 + 4, f'демо-сид <span class="p">[<code>mai_owner</code>]</span>', size=14)

# host dirs
d.arrow([(hi.cx, HOSTY), worker.Bx(hi.cx)], tag='import->worker', width=2.3, hl=13, hw=10)
d.arrow([(backup.cx, HOSTY), backup.Bx(backup.cx)], tag='dir->reset', width=2.3, hl=13, hw=10)

# worker -> site
xs2 = 1930
d.arrow([worker.Bx(xs2), site.Tx(xs2)], tag='worker->site')
d.label(xs2 - 60, LBL3, f'GET {c("groups.json")}, {c("‹md5 номера группы›.json")} <span class="p">[HTTPS :443, только чтение]</span>', steps=(1,), size=14, bsize=23)

# admin -> scripts, admin -> worker (manual import), gov -> admin
xad = scripts.cx + 30
d.arrow([(xad, p_adm.y), scripts.Bx(xad)], tag='admin->scripts')
d.label(xad + 6, LBL3, f'{c("psql -f bootstrap_admin.sql")}', steps=(0,), size=14, bsize=22)
YA = 1790
XA = 1108
d.arrow([p_adm.L(.15), (2560, p_adm.y + p_adm.h * .15), (2560, YA), (XA, YA), (XA, 990), proxy.Ly(990)], r=16, tag='admin->proxy')
d.label(XA, 1560, f'{c("/admin/*")}<br><span class="p">[HTTPS,<br>Bearer]</span>', size=13, pad='3px 6px')
xmi = 2500
d.arrow([p_adm.L(.55), (xmi, p_adm.y + p_adm.h * .55), worker.Bx(xmi)], r=18, tag='admin->worker')
d.label(xmi, LBL3, f'{c("bsserver import [--file]")}', steps=(1,), size=14, bsize=22)
d.arrow([p_gov.L(.5), p_adm.R(.5)], dashed=True, color=ARROW_SOFT, tag='gov->admin')
d.label((p_gov.x + p_adm.x2) / 2, p_gov.cy, 'П-1,<br>П-3', size=13.5, pad='2px 7px')

# ------------------------------------------------------------------ left panel: how to read, legend, day of the system
d.extra_css += LEGEND_CSS + PANEL_CSS
LX, LY, LW_, LH = M, 1304, 936, 652
d.under.append(f'<div class="pn" style="left:{LX}px;top:{LY}px;width:{LW_}px;height:{LH}px"></div>')
lx = LX + 28
d.over.append(f'<div class="pnt" style="left:{lx}px;top:{LY + 22}px">Как читать схему</div>')
d.over.append(f'<div class="how" data-fit="how" style="left:{lx}px;top:{LY + 50}px;width:{LW_ - 56}px;height:70px;font-size:15.5px">'
              'Та же карта, что на укрупнённой схеме «Архитектура: весь путь», но видно, <b>на чём</b> работает каждая часть: узлы, сервисы docker compose, '
              'компоненты, порты и роли базы данных. Кружок с номером — шаг пути. Что происходит на шаге слой за слоем, показывает таблица '
              '<b>«Весь путь по шагам»</b> ниже.</div>')
ly = LY + 132
d.under.append(f'<div style="position:absolute;left:{lx}px;top:{ly}px;width:{LW_ - 56}px;border-top:1.5px solid #DCE3EC"></div>')
d.over.append(f'<div class="pnt" style="left:{lx}px;top:{ly + 16}px">Условные обозначения</div>')


def lgrow(yy, items, gap=24, head=None, fs=14.8):
    hh = f'<span class="lgh" style="margin-right:{gap - 8}px">{head}</span>' if head else ''
    inner = ''.join(f'<span class="lgi" style="margin-right:{gap}px"><span class="sw">{sw}</span><span>{text}</span></span>' for sw, text in items)
    d.over.append(f'<div class="lgr" style="left:{lx}px;top:{yy}px;height:34px;font-size:{fs}px">{hh}{inner}</div>')


lgrow(ly + 46, [(f'<span class="dot" style="background:{SUB[k][1]}"></span>', SUB[k][0])
                for k in ('ops', 'sch', 'acc', 'att', 'pts', 'shop')], gap=17, head='Цвет шага:', fs=14.5)
person = ('<svg width="34" height="34" viewBox="0 0 34 34"><rect x="2" y="12" width="30" height="20" rx="6" fill="#0B3D75"/>'
          '<circle cx="17" cy="9" r="7" fill="#0B3D75" stroke="#fff" stroke-width="2"/></svg>')
node = '<svg width="38" height="26" viewBox="0 0 38 26"><rect x="1.5" y="1.5" width="35" height="23" rx="6" fill="#F7F9FC" stroke="#C3CEDD" stroke-width="2"/></svg>'
net = ('<svg width="38" height="26" viewBox="0 0 38 26"><rect x="1.5" y="1.5" width="35" height="23" rx="6" fill="#EEF3FA" stroke="#9DB0C8" '
       'stroke-width="2" stroke-dasharray="5 4"/></svg>')
ct = '<svg width="38" height="26" viewBox="0 0 38 26"><rect x="1" y="1" width="36" height="24" rx="6" fill="#2C6FBB"/></svg>'
svc = '<svg width="38" height="26" viewBox="0 0 38 26"><rect x="1.5" y="1.5" width="35" height="23" rx="6" fill="#fff" stroke="#2C6FBB" stroke-width="2.4"/></svg>'
part = ('<svg width="38" height="26" viewBox="0 0 38 26"><rect x="1" y="1" width="36" height="24" rx="6" fill="#2C6FBB"/>'
        '<rect x="6" y="7" width="26" height="12" rx="4" fill="#fff"/></svg>')
cyl = ('<svg width="34" height="30" viewBox="0 0 34 30"><path d="M2,7 A15,5 0 0 1 32,7 L32,23 A15,5 0 0 1 2,23 Z" fill="#2C6FBB"/>'
       '<ellipse cx="17" cy="7" rx="15" ry="5" fill="#4C8AD0"/></svg>')
ext = '<svg width="38" height="26" viewBox="0 0 38 26"><rect x="1" y="1" width="36" height="24" rx="6" fill="#6B7686"/></svg>'
fut = ('<svg width="38" height="26" viewBox="0 0 38 26"><rect x="1.5" y="1.5" width="35" height="23" rx="6" fill="#fff" '
       'stroke="#9AA8BA" stroke-width="2" stroke-dasharray="5 4"/></svg>')
solid = ('<svg width="54" height="16" viewBox="0 0 54 16"><line x1="2" y1="8" x2="42" y2="8" stroke="#33435A" stroke-width="2.6" '
         'stroke-linecap="round"/><polygon points="53,8 39,2.5 43,8 39,13.5" fill="#33435A"/></svg>')
dash = ('<svg width="54" height="16" viewBox="0 0 54 16"><line x1="2" y1="8" x2="42" y2="8" stroke="#7C8A9E" stroke-width="2.4" '
        'stroke-dasharray="7 5" stroke-linecap="round"/><polygon points="53,8 39,2.5 43,8 39,13.5" fill="#7C8A9E"/></svg>')
lgrow(ly + 86, [(person, 'человек'), (node, 'узел: устройство или сервер'), (net, 'сеть docker compose'), (ext, 'внешняя система'), (fut, 'после МВП 0')])
lgrow(ly + 126, [(ct, 'контейнер системы'), (svc, 'служебный сервис стенда'), (part, 'компонент'), (cyl, 'хранилище данных')])
lgrow(ly + 166, [(solid, 'обращение: что передаётся <span style="color:#66768C">[как]</span>'), (dash, 'вне стенда или после МВП 0'),
                 ('<code style="background:#E3EDFA;color:#12345C;border-radius:6px;padding:2px 7px;font-size:13px">api</code>', 'имя из кода или конфигурации')], gap=22)

# day of the system
ty = ly + 216
d.under.append(f'<div style="position:absolute;left:{lx}px;top:{ty}px;width:{LW_ - 56}px;border-top:1.5px solid #DCE3EC"></div>')
d.over.append(f'<div class="pnt" style="left:{lx}px;top:{ty + 16}px">Сутки системы <span style="font-weight:500;letter-spacing:0;text-transform:none;color:#6B7A90">· регламент, время московское</span></div>')
TX0, TX1 = lx + 6, LX + LW_ - 40
AXY = ty + 196


def tx(hh):
    return TX0 + (TX1 - TX0) * hh / 24


sv = []
# leader events
ev = [(0, ty + 50, '<b>00:00</b> · отметки прошедшего дня зафиксированы, дальше исправляет администратор через API с причиной', '#2B8A3E'),
      (3, ty + 76, '<b>03:00</b> · импорт расписания на 14 дней; при сбое группы — откат, вчерашнее расписание остаётся', '#0E7490')]
for hh, yy, text, col in ev:
    x = tx(hh)
    sv.append(f'<path d="M{x:.1f},{AXY} L{x:.1f},{yy + 10} L{x + 12:.1f},{yy + 10}" fill="none" stroke="{col}" stroke-width="2"/>'
              f'<circle cx="{x:.1f}" cy="{AXY}" r="5.5" fill="{col}" stroke="#fff" stroke-width="2"/>')
    d.over.append(f'<div class="note tml" style="left:{x + 18:.1f}px;top:{yy}px;font-size:14px;white-space:nowrap">{text}</div>')
# bars
for a, b, yy, col, text in ((9, 21.5, AXY - 62, '#0E7490', 'пары 1–7 · 09:00–21:30'),
                            (9, 24, AXY - 34, '#2B8A3E', 'отметка и исправление · с начала пары до 23:59')):
    sv.append(f'<rect x="{tx(a):.1f}" y="{yy}" width="{tx(b) - tx(a):.1f}" height="22" rx="7" fill="{col}"/>')
    d.over.append(f'<div class="tmb" style="position:absolute;left:{tx(a) + 12:.1f}px;top:{yy + 2}px;font-size:13.5px;color:#fff;font-weight:600;white-space:nowrap">{text}</div>')
sv.append(f'<line x1="{TX0}" y1="{AXY}" x2="{TX1}" y2="{AXY}" stroke="#51627A" stroke-width="2.4" stroke-linecap="round"/>')
for hh in range(0, 25, 3):
    x = tx(hh)
    sv.append(f'<line x1="{x:.1f}" y1="{AXY - 5}" x2="{x:.1f}" y2="{AXY + 5}" stroke="#51627A" stroke-width="2"/>')
    d.over.append(f'<div style="position:absolute;left:{x:.1f}px;top:{AXY + 9}px;transform:translateX(-50%);font-size:12.5px;color:#66768C;font-variant-numeric:tabular-nums">{hh:02d}:00</div>')
# every 5 minutes
ry5 = AXY + 44
sv.append(f'<line x1="{TX0}" y1="{ry5}" x2="{TX1}" y2="{ry5}" stroke="#D9480F" stroke-width="10" stroke-dasharray="3 {(TX1 - TX0) / 24 - 3:.2f}" stroke-linecap="butt"/>')
d.over.append(f'<div class="note" style="left:{TX0}px;top:{ry5 + 8}px;font-size:14px;white-space:nowrap;line-height:1.5"><b>каждый час</b> · сверка балансов с суммой движений, транзакция на студента<br>'
              '<b>до 09:00</b> · администратор смотрит лог импорта и расхождения сверки через административный API</div>')
d.shapes.append(''.join(sv))

# ------------------------------------------------------------------ trace: the whole path, step by step
TRY = 1990
d.over.append(f'<div class="pnt" style="left:{M}px;top:{TRY}px;font-size:15px">Весь путь по шагам: кто начинает, что уходит на сервер, что делает сервер и что меняется в базе данных</div>')
HDW = 150
colw = (W - 2 * M - HDW) / 13
TROWS = [('who', 'Кто и где', 68), ('req', 'Запрос или команда', 104), ('srv', 'Сервер', 78), ('dbs', 'База данных', 116), ('ft', 'Требования', 38)]
TR = {
    0: dict(who='Администратор, на узле стенда',
            req=f'{c("docker compose --profile demo up -d")}; затем {c("psql -f bootstrap_admin.sql")}',
            srv=f'{c("migrate")}: {c("bsserver migrate up")} (goose), затем справочный сид',
            dbs=f'схема {c("mai")}: 22 таблицы, 4 технические функции, роли; сид: {c("parameters")}, {c("roles")}, {c("time_slots")}; {c("user_roles")} admin',
            ft='ФТ-3, ФТ-4'),
    1: dict(who='Планировщик в 03:00 или администратор вручную',
            req=f'GET {c("groups.json")}, {c("‹md5›.json")} с сайта МАИ; вручную {c("bsserver import [--file]")}',
            srv=f'{c("worker")}: загрузка, сопоставление, запись; не загрузилась группа — откат; итог в {c("import.log")}',
            dbs=f'upsert {c("faculties")}, {c("groups")}, {c("subjects")}, {c("teachers")} по GUID, {c("lessons")}, {c("lesson_groups")}; занятия не удаляются',
            ft='ФТ-10, ФТ-11'),
    2: dict(who='Студент, общие экраны',
            req=f'GET {c("/consent")}; POST {c("/auth/register/code")}, POST {c("/auth/register")}; GET {c("/groups")}; POST {c("/me/student")}',
            srv='учётные записи, код подтверждения, почтовый модуль',
            dbs=f'{c("auth_codes")}: HMAC кода; {c("users")} (Argon2id, согласие), {c("sessions")}; {c("students")} и {c("balances")} = 0 одной транзакцией',
            ft='ФТ-1, ФТ-2, ФТ-5, ФТ-6'),
    3: dict(who='Администратор, затем преподаватель',
            req=f'POST {c("/admin/teachers")}, PUT {c("/admin/teachers/{id}/account")}; POST {c("/auth/login")}, POST {c("/auth/onboarding")}',
            srv='аккаунт, роль teacher, связь по GUID, временный пароль',
            dbs=f'{c("users")}, {c("user_roles")}, {c("teachers.user_id")}; при первом входе пароль и согласие одной транзакцией, сессии отозваны',
            ft='ФТ-1, ФТ-3, ФТ-10'),
    4: dict(who='Сотрудник магазина, затем администратор',
            req=f'регистрация как на шаге 2 (без группы); PUT {c("/admin/users/{id}/roles/shop")}',
            srv=f'учётные записи; после роли — {c("RequireRole(shop)")}',
            dbs=f'{c("users")}, {c("sessions")}, {c("user_roles")}',
            ft='ФТ-1, ФТ-3'),
    5: dict(who='Преподаватель, кабинет преподавателя',
            req=f'GET {c("/teacher/lessons")}; GET и PUT {c("/teacher/lessons/{id}/attendance")} с ревизией',
            srv='посещаемость → баллы: общее проведение, одна транзакция на весь список',
            dbs=f'{c("attendances")}; {c("operations")} начисления + {c("ledger")} +П-1 → {c("ledger_apply")} → {c("balances")}',
            ft='ФТ-8, ФТ-12, ФТ-13, ФТ-16'),
    6: dict(who='Преподаватель до 23:59; позже администратор',
            req=f'PUT {c("/teacher/lessons/{id}/attendance")}; после полуночи POST {c("/admin/lessons/{id}/attendance-corrections")} с причиной',
            srv='посещаемость: отмена начисления на полную сумму',
            dbs=f'{c("operations")} компенсации ({c("original_operation_id")}) + {c("ledger")} −сумма; баланс может стать отрицательным',
            ft='ФТ-15, ФТ-16'),
    7: dict(who='Студент, кабинет студента',
            req=f'GET {c("/student/balance")}, GET {c("/student/movements")}, GET {c("/student/attendance")}',
            srv=f'баллы: доступно, задолженность, история; {c("worker")}: сверка раз в час',
            dbs=f'{c("balances")}, {c("v_point_history")}, {c("v_student_attendance")}; {c("ReconcileStudent")} → {c("checked_at")}',
            ft='ФТ-6, ФТ-7, ФТ-14'),
    8: dict(who='Сотрудник магазина, кабинет сотрудника',
            req=f'GET и POST {c("/shop/products")}, PATCH {c("/shop/products/{id}")} с {c("expected_stock")}, PUT {c("…/photo")}',
            srv='каталог; фото: сначала объект в MinIO, затем ключ в базе',
            dbs=f'{c("products")}: название, описание, {c("photo_path")} (ключ S3), цена, остаток, на продаже',
            ft='ФТ-17'),
    9: dict(who='Студент, кабинет студента',
            req=f'GET {c("/showcase")}; POST {c("/student/orders")} с {c("expected_price")} и ключом; GET {c("/student/orders")}',
            srv='заказы: блокировки баланса и товара, код выдачи; цена изменилась — 409',
            dbs=f'{c("orders")}, {c("order_events")} placed, {c("operations")} оплаты + {c("ledger")} −цена; остаток −1',
            ft='ФТ-17, ФТ-18'),
    10: dict(who='Студент называет код; сотрудник магазина',
             req=f'GET {c("/shop/orders/by-code/{code}")}; POST {c("/shop/orders/{id}/issue")}',
             srv='заказы: поиск по коду, сверка ФИО, выдача; не свой заказ',
             dbs=f'{c("order_events")} issued, следующая {c("revision")}; движений баллов нет',
             ft='ФТ-19'),
    11: dict(who='Студент до выдачи; сотрудник магазина в течение 14 дней',
             req=f'POST {c("/student/orders/{id}/cancel")}; POST {c("/shop/orders/{id}/return")}',
             srv='заказы → баллы: компенсирующая операция; срок П-3 проверяет Go',
             dbs=f'{c("order_events")} cancelled или returned; {c("operations")} + {c("ledger")} +цена; остаток +1',
             ft='ФТ-20'),
    12: dict(who='База данных и сервер, сами',
             req='отдельного запроса нет: запись идёт внутри каждого шага 0–11',
             srv=f'лог событий после COMMIT: {c("app-api.log")}, {c("app-worker.log")}',
             dbs=f'{c("audit_row()")} → {c("audit_log")}: было, стало, {c("user_id")}, {c("db_user")}, причина',
             ft='ФТ-9, ТС-8'),
}
d.extra_css += '''
.trh{position:absolute;display:flex;align-items:center;font-weight:700;color:#274668;font-size:15.5px;line-height:1.2;padding-left:14px}
.trc{position:absolute;padding:8px 9px 6px 11px;font-size:14.4px;line-height:1.33;color:#27384F;border-left:1.5px solid #DCE4EE;overflow-wrap:break-word}
.trc code{font-size:.88em;color:#12345C}
.trc.who{font-weight:600;color:#0F1B2D}
.trc.ft{font-weight:650;color:#51627A;display:flex;align-items:center}
.trbg{position:absolute;border-radius:12px}
.trs{position:absolute;text-align:center;font-weight:750;color:#0B1F3A;letter-spacing:-.01em;line-height:1.15}
.trn{position:absolute;transform:translate(-50%,-50%);border-radius:50%;display:grid;place-items:center;color:#fff;font-weight:800;
  font-variant-numeric:tabular-nums;letter-spacing:-.02em;box-shadow:0 0 0 5px #fff, 0 6px 14px -4px rgba(11,31,58,.45)}
.trg{position:absolute;transform:translateX(-50%);font-size:12.5px;font-weight:750;letter-spacing:.09em;text-transform:uppercase;white-space:nowrap}
'''
tx0 = M + HDW
YL = TRY + 78                        # station line
cxs = [tx0 + colw * (i + .5) for i in range(13)]
groups = []
for i in range(13):
    sub = STEP_SUB[i]
    if groups and groups[-1][0] == sub:
        groups[-1][2] = i
    else:
        groups.append([sub, i, i])
for gi, (sub, a, b) in enumerate(groups):
    name, col = SUB[sub]
    gx0 = cxs[a] if gi == 0 else tx0 + colw * a
    gx1 = cxs[b] if gi == len(groups) - 1 else tx0 + colw * (b + 1)
    d.shapes.append(f'<line x1="{gx0:.1f}" y1="{YL}" x2="{gx1:.1f}" y2="{YL}" stroke="{col}" stroke-width="8"/>')
    d.over.append(f'<div class="trg" style="left:{(tx0 + colw * a + tx0 + colw * (b + 1)) / 2:.1f}px;top:{TRY + 34}px;color:{col}">{name}</div>')
for s, cxx in zip(STEPS, cxs):
    col = SUB[STEP_SUB[s['n']]][1]
    d.over.append(f'<div class="trn" style="left:{cxx:.1f}px;top:{YL}px;width:44px;height:44px;background:{col};font-size:20.5px">{s["n"]}</div>')
    d.over.append(f'<div class="trs" data-fit="trs{s["n"]}" style="left:{cxx - colw / 2 + 6:.1f}px;top:{YL + 32}px;width:{colw - 12:.1f}px;height:44px;font-size:16.5px;'
                  f'display:flex;align-items:center;justify-content:center">{s["full"]}</div>')
ry = YL + 84
for ri, (key, title, rh) in enumerate(TROWS):
    bg = '#F2F6FC' if ri % 2 == 0 else '#FBFCFE'
    d.under.append(f'<div class="trbg" style="left:{M}px;top:{ry}px;width:{W - 2 * M}px;height:{rh}px;background:{bg}"></div>')
    d.over.append(f'<div class="trh" style="left:{M}px;top:{ry}px;width:{HDW}px;height:{rh}px">{title}</div>')
    for i in range(13):
        cell = re.sub(r'(?<![<a-zа-я0-9])/(?=[a-z{])', '/<wbr>', TR[i][key]) if key == 'req' else TR[i][key]
        cell = re.sub(r'(?<=[a-z}])/(?=[a-z{])', '/<wbr>', cell) if key == 'req' else cell
        d.over.append(f'<div class="trc {key}" data-fit="tr-{key}-{i}" style="left:{tx0 + colw * i:.1f}px;top:{ry}px;width:{colw:.1f}px;height:{rh}px">{cell}</div>')
    ry += rh + 6
TRB = ry

# ------------------------------------------------------------------ composition panels
ATTR_PHYSICAL = [
    [('A', 'Доступ и служебное', None, [
        ('users', f'{K("id")} · email · password_hash · full_name · is_active · created_at · must_change_password · consent_at · consent_version'),
        ('roles', f'{K("id")} · code · name'),
        ('user_roles', f'{K("user_id")} {F("users")} · {K("role_id")} {F("roles")} · assigned_at'),
        ('parameters', f'{K("code")} · value'),
        ('audit_log', f'{K("id")} · table_name · record_id · old_value · new_value <span class="ty">jsonb</span> · changed_at · user_id {F("users")} · db_user'),
        ('sessions', f'{K("token_hash")} · user_id {F("users")} · created_at · expires_at · last_seen_at'),
        ('auth_codes', f'{K("email, purpose")} · code_mac · issued_at · expires_at · consumed_at · счётчики ошибок'),
    ])],
    [('B', 'Вуз', None, [
        ('faculties', f'{K("id")} · name · mai_code'),
        ('groups', f'{K("id")} · number · course · faculty_id {F("faculties")}'),
        ('students', f'{K("id")} {F("users")} · group_id {F("groups")}'),
        ('balances', f'{K("student_id")} {F("students")} · value · updated_at · checked_at'),
    ]), ('D', 'Баллы', None, [
        ('operations', f'{K("id")} · type · student_id {F("students")} · attendance_id {F("attendances")} · order_id {F("orders")} · user_id · db_user · idempotency_key · original_operation_id {F("operations")} · created_at · creation_xid'),
        ('ledger', f'{K("id")} · operation_id {F("operations")} · student_id {F("students")} · amount · created_at'),
    ])],
    [('C', 'Расписание и посещаемость', None, [
        ('teachers', f'{K("id")} · full_name · email · mai_code (GUID) · user_id {F("users")}'),
        ('subjects', f'{K("id")} · name'),
        ('time_slots', f'{K("slot_no")} · starts_at · ends_at'),
        ('lessons', f'{K("id")} · lesson_date · kind · room · mai_code · teacher_id {F("teachers")} · subject_id {F("subjects")} · slot_no {F("time_slots")} · attendance_submitted_at · attendance_version · creation_xid'),
        ('lesson_groups', f'{K("lesson_id")} {F("lessons")} · {K("group_id")} {F("groups")}'),
        ('attendances', f'{K("id")} · status · marked_at · (lesson_id, group_id) {F("lesson_groups")} · student_id {F("students")}'),
    ])],
    [('E', 'Магазин', None, [
        ('products', f'{K("id")} · name · description · photo_path · price · stock · on_sale'),
        ('orders', f'{K("id")} · pickup_code · purchase_price · created_at · student_id {F("students")} · product_id {F("products")}'),
        ('order_events', f'{K("id")} · order_id {F("orders")} · event_type · revision · occurred_at · user_id {F("users")}'),
    ])], [('·', 'Перечисления и файлы', None, [
        ('attendance_status', 'present · absent'),
        ('lesson_kind', 'lecture · practice · lab'),
        ('order_event_type', 'placed · issued · cancelled · returned'),
        ('operation_type', 'attendance_award · attendance_reversal · order_purchase · order_cancel · order_refund'),
        ('вне БД', 'объекты S3 — фото · /var/log/bs — логи JSON'),
    ])],
]
PY = TRB + 26
PH2 = 392
AW2 = 2330
attr_panel(d, M, PY, AW2, PH2, 'Атрибутивный состав: таблицы и столбцы базы данных mai_points', ATTR_PHYSICAL,
           widths=[520, 470, 560, 360, 284], gap=20, fs=14.2, hs=16, mono=True,
           note='буквы A–E — блоки таблиц в базе данных на схеме · <u>подчёркнут</u> первичный ключ · <span class="fk">→</span> внешний ключ')
tech_panel(d, M + AW2 + 22, PY, W - 2 * M - AW2 - 22, PH2, 'Технический состав: оборудование и программные средства', [
    ('monitor-smartphone', 'Устройство пользователя', 'смартфон или ПК; браузер с WasmGC: Chrome и Edge 119+, Firefox 120+, Safari 18.2+'),
    ('app-window', 'Клиент', 'Kotlin, Compose Multiplatform, Kotlin/Wasm; статические файлы HTML, JS, <code>.wasm</code> в <code>/srv/app</code>'),
    ('laptop', 'Узел стенда', 'ноутбук команды: 4 ядра, 8 ГБ ОЗУ; Docker Engine 24+ или Docker Desktop, compose v2'),
    ('server', 'Узел при внедрении', 'сервер МАИ: Linux, 4 vCPU, 8 ГБ ОЗУ, диск 200 ГБ; тот же compose'),
    ('boxes', 'Образы', '<code>caddy:2</code> · <code>bs-server</code>: Go 1.24+, один файл <code>bsserver</code> · <code>postgres:16</code> · <code>minio/minio</code> · <code>axllent/mailpit</code>'),
    ('component', 'Библиотеки сервера', 'chi v5 · pgx v5 · sqlc · goose · Argon2id · minio-go · go-mail'),
    ('hard-drive', 'Тома и каталоги', '<code>bs_pgdata</code> · <code>bs_minio</code> · <code>bs_logs</code> · <code>caddy_data</code>; <code>./import</code> · <code>./demo</code> · <code>./secrets</code>'),
    ('network', 'Порты и протоколы', 'наружу 443 и 80; внутри сети 8080, 5432, 9000, 1025; Mailpit 8025 на localhost. HTTPS (TLS 1.2 и 1.3, HTTP/2), REST и JSON, SQL, S3 API, SMTP'),
], fs=14.5, ns=15.5, top=54, cols=2, gap=26)

H = d.h = int(PY + PH2 + 40)
out = sys.argv[1] if len(sys.argv) > 1 else 'd2.html'
d.save(out, 'Solution: весь путь в деталях')
print(W, H)
