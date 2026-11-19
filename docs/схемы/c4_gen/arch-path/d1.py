#!/usr/bin/env python3
"""D1. Архитектура: весь путь, укрупнённо (контейнеры C4 + шаги пути 0–12)."""
import sys

from archlib import Diagram, icon, badges, stack, ARROW_SOFT
from common import STEPS, band, legend, boundary_path, attr_panel, tech_panel, ATTR_LOGICAL

W, H = 2700, 2268
d = Diagram(W, H)
M = 44

# ------------------------------------------------------------------ header
d.over.append(f'<div class="title" style="left:{M}px;top:26px;font-size:41px">'
              'Архитектура: весь путь от расписания до выдачи мерча</div>')
d.over.append(f'<div class="subtitle" style="left:{M + 2}px;top:82px;font-size:18.5px">'
              '<b>Балльная система мотивации студентов</b> · МВП 0 · укрупнённая схема: '
              'контейнеры системы и её окружение; цветные кружки — шаги пути 0–12</div>')
d.over.append(f'<div class="stamp" style="right:{M}px;top:36px;font-size:15px;text-align:right;line-height:1.45">'
              'Нотация C4: контейнеры и сценарий<br>Версия 2.0 · 16.11.2026</div>')

# ------------------------------------------------------------------ route band
band(d, x0=M, x1=W - M, y=128, stations=STEPS, tsize=17.5)

# ------------------------------------------------------------------ geometry
ROW1_Y, ROW1_H = 616, 630
ROW2_Y, ROW2_H = 1312, 242
ROW3_Y = 1656
GAP12 = (ROW1_Y + ROW1_H + ROW2_Y) / 2 + 1          # middle of the gap between rows 1 and 2

# system boundary (L-shape) and the two deployment areas inside it
BX0, BY0, BX1, BY1 = 496, 540, 2666, 1590
NX, NY = 1222, 1270
d.base_svg.append(f'<path d="{boundary_path(BX0, BY0, BX1, BY1, NX, NY, 30)}" fill="#F7FAFE" stroke="#7F97B5" '
                'stroke-width="2.2" stroke-dasharray="11 8"/>')
d.under.append('<div class="area" style="left:508px;top:566px;width:570px;height:692px"></div>')
d.under.append('<div class="area" style="left:1234px;top:566px;width:1420px;height:1012px"></div>')
d.zone(508, 566, 570, 692, 'В браузере пользователя', cls='plain', ico='monitor-smartphone', tsize=14.5, tdx=24, tdy=13)
d.zone(1234, 566, 1420, 1012, 'На сервере', sub='· один узел, docker compose', cls='plain', ico='server', tsize=14.5,
       tdx=26, tdy=13, tpos='tr')
d.over.append('<div class="systab" style="left:540px;top:540px">'
              f'{icon("layers", 20, 2.2)}<span>Балльная система мотивации студентов</span><i>граница системы</i></div>')

# people zone
d.zone(M, 740, 284, 500, 'Пользователи', cls='soft', tsize=14.5, tdx=20, tdy=13)

# ------------------------------------------------------------------ client
CX, CW = 530, 526
client = d.container('client', CX, ROW1_Y, CW, ROW1_H, 'Клиентское приложение',
                     '[Kotlin/Wasm, Compose Multiplatform · в браузере]', ico='app-window', hd=92, nm=24, tp=14.5)
cx, cw = CX + 18, CW - 36
ch = stack(cx, ROW1_Y + 96, cw, [78, 134, 134, 134], 12)
d.chip('scr-common', *ch[0], 'Общие экраны', 'регистрация · вход · смена пароля · группа', steps=(2, 3, 4))
c_t = d.chip('scr-teacher', *ch[1], 'Кабинет преподавателя',
             'расписание по дням<br>список группы на отметку', steps=(5, 6), pad='8px 14px 8px 16px')
c_s = d.chip('scr-student', *ch[2], 'Кабинет студента',
             'баланс и история · посещаемость<br>витрина · мои заказы', steps=(7, 9, 11), pad='8px 14px 8px 16px')
c_m = d.chip('scr-shop', *ch[3], 'Кабинет сотрудника магазина',
             'каталог товаров<br>выдача и возврат по коду', steps=(8, 10, 11), pad='8px 14px 8px 16px')

# ------------------------------------------------------------------ people
PX, PW, PH, HEAD, OVER = 60, 250, 124, 44, 16


def person_at(id, chip, name, desc, ico):
    y = chip.cy - (HEAD - OVER) - (PH - (HEAD - OVER)) / 2
    return d.person(id, PX, round(y), PW, PH, name, desc, ico, head=HEAD, over=OVER, nm=20, ds=14.5)


p_t = person_at('teacher', c_t, 'Преподаватель', 'ведёт занятия,<br>отмечает посещаемость', 'presentation')
p_s = person_at('student', c_s, 'Студент', 'ходит на пары,<br>копит и тратит баллы', 'graduation-cap')
p_m = person_at('shopstaff', c_m, 'Сотрудник магазина', 'ведёт каталог,<br>выдаёт заказы', 'store')

for p, txt in ((p_t, 'отмечает<br>и исправляет'), (p_s, 'копит и тратит<br>баллы'), (p_m, 'ведёт каталог,<br>выдаёт по коду')):
    d.arrow([p.R(.5), client.Ly(p.cy)], tag=f'{p.id}->client')
    d.label((p.x2 + client.x) / 2 + 4, p.cy, txt, size=14.5, pad='3px 9px')

# physical hand-over (outside the system): student <-> shop staff
hx = p_s.x2 + 28
hy = (p_s.y2 + p_m.y) / 2 - 4
d.arrow([p_s.R(.8), (hx, p_s.y + p_s.h * .8), (hx, p_m.y + p_m.h * .2), p_m.R(.2)], dashed=True, color=ARROW_SOFT,
        tail=True, r=14, width=2.3, hl=13, hw=10, tag='handover')
d.badge_row(hx, hy, (10,), 24, anchor='c')
d.label(hx + 19, hy, 'называет код,<br>получает мерч', size=14, cls='bare', pad='1px 3px', anchor='l')

# ------------------------------------------------------------------ API server
AX, AW = 1256, 560
api = d.container('api', AX, ROW1_Y, AW, ROW1_H, 'API-сервер', '[Go · REST, JSON]', ico='server', hd=88, nm=24, tp=15)
ax, aw = AX + 18, AW - 36
mods = [
    ('Учётные записи и преподаватели', 'регистрация, вход, привязка по GUID', (2, 3, 4)),
    ('Расписание преподавателя', 'занятия преподавателя на день', (5,)),
    ('Посещаемость', 'список на отметку, отметка, исправление', (5, 6)),
    ('Баллы: общее проведение', 'операции и движения, баланс, история', (5, 6, 7, 9, 11)),
    ('Каталог', 'товары, витрина, фото в S3', (8,)),
    ('Заказы', 'покупка, выдача, отмена, возврат', (9, 10, 11)),
]
ms = stack(ax, ROW1_Y + 92, aw, [68] * 6, 9)
for (t, s, st), r in zip(mods, ms):
    d.chip('mod-' + t, *r, t, s, steps=st, tt=17.5, st=14.5)
my = ms[-1][1] + 68 + 11
d.chip('mod-common', ax, my, aw, ROW1_Y + ROW1_H - 16 - my,
       'Общее для всех модулей', 'сессии и права · коды (HMAC) · почта · параметры<br>административный API /api/v1/admin/* · лог событий',
       cls='ghost', tt=15, st=14.5, pad='6px 14px')

# ------------------------------------------------------------------ database
DX, DW = 2002, 628
db = d.cylinder('db', DX, ROW1_Y, DW, ROW1_H, 'База данных', '[PostgreSQL 16 · 22 таблицы, технические триггеры]', ry=26, hd=72, nm=24, tp=15)
dx, dw = DX + 22, DW - 44
groups = [
    ('Доступ и служебное', 'пользователи · роли · параметры · журнал · сессии · коды', (0, 2, 3, 4, 12), 66),
    ('Вуз', 'факультеты · группы · студенты · балансы', (1, 2, 7), 66),
    ('Расписание и посещаемость', 'преподаватели · предметы · пары · занятия<br>группы на занятии · посещения', (0, 1, 3, 5, 6), 86),
    ('Баллы', 'операции и движения: начисление, оплата, отмена', (5, 6, 7, 9, 11), 66),
    ('Магазин', 'товары · заказы · события заказов', (8, 9, 10, 11), 66),
]
gs = stack(dx, ROW1_Y + 52 + 74, dw, [g[3] for g in groups], 9)
for (t, s, st, _), r in zip(groups, gs):
    d.chip('grp-' + t, *r, t, s, steps=st, tt=17.5, st=14.5, bsize=26)
gy = gs[-1][1] + gs[-1][3] + 10
d.chip('db-rules', dx, gy, dw, ROW1_Y + ROW1_H - 30 - gy, 'Технические механизмы базы данных',
       'ограничения целостности · неизменяемая история<br>проекция баланса из движений · журнал каждого изменения',
       cls='ghost', tt=15, st=14.5, pad='6px 14px')

# ------------------------------------------------------------------ row 2: files, worker, scripts
FX, FW = 1256, 350
files = d.cylinder('files', FX, ROW2_Y, FW, ROW2_H, 'Объекты и логи', '[S3 / MinIO · файлы логов]', ico='folder-open',
                   ry=17, hd=70, nm=20.5, tp=14, icosz=42, pad=18)
fs = stack(FX + 16, ROW2_Y + 34 + 76, FW - 32, [46, 46], 8)
d.chip('f-photo', *fs[0], 'фото товаров (S3)', steps=(8,), tt=15.5, pad='4px 12px', bsize=25)
d.chip('f-logs', *fs[1], 'логи приложения и импорта', steps=(1, 12), tt=15.5, pad='4px 12px', bsize=25)

WX, WW = 1700, 930
worker = d.container('worker', WX, ROW2_Y, WW, ROW2_H, 'Фоновые задачи', '[Go · тот же код, отдельный процесс]',
                     ico='cog', hd=78, nm=22, tp=14, icosz=44, pad=18)
ws = stack(WX + 16, ROW2_Y + 80, WW - 32, [46, 46, 46], 8)
for (t, s, st), r in zip((('Импорт расписания', 'ночью в 03:00, на 14 дней; сбой группы — откат', (1,)),
                          ('Ручной импорт', 'по команде администратора или из файла', (1,)),
                          ('Сверка балансов', 'раз в час, транзакция на студента; расхождение — в журнал', (7, 12))), ws):
    d.blocks.append(
        f'<div class="chip rowchip" data-id="w-{t}" data-fit="w-{t}" style="left:{r[0]}px;top:{r[1]}px;width:{r[2]}px;height:{r[3]}px">'
        f'<div class="ctt">{t}</div><div class="csub">{s}</div>{badges(st, 25)}</div>')

# ------------------------------------------------------------------ externals
mail = d.container('mail', 1256, 380, 300, 100, 'ПО ВУЗа', '[почта МАИ]', ico='mail', kind='ext',
                   hd=100, nm=22, tp=15, icosz=48)
sso = d.container('sso', 1640, 380, 300, 100, 'SSO МАИ', '[появится после МВП 0]', ico='key-round', kind='future',
                  hd=100, nm=22, tp=15, icosz=48)
site = d.container('site', 1664, ROW3_Y + 12, 370, 106, 'БД ВУЗа', '[сайт расписания МАИ]', ico='calendar-days',
                   kind='ext', hd=106, nm=22, tp=15, icosz=48)

p_adm = d.person('admin', 2060, 392, 270, 124, 'Администратор', 'роль admin: роли, параметры,<br>преподаватели, исправления', 'user-cog',
                 head=HEAD, over=OVER, nm=19, ds=14)
p_gov = d.person('gov', 2396, 392, 250, 124, 'Администрация МАИ', 'решает: баллы за пару,<br>срок возврата', 'landmark',
                 head=HEAD, over=OVER, nm=19, ds=14)

# ------------------------------------------------------------------ arrows between containers
ym = client.cy
xm = (client.x2 + api.x) / 2
d.arrow([client.R(.5), api.L(.5)], tag='client->api', width=3)
d.label(xm, ym, 'запросы API<br><span class="p">[REST, JSON по HTTPS,<br>токен сессии]</span>', size=14.5, pad='4px 10px')
d.badge_row(xm, ym - 58, (2, 3, 4, 5, 6), 24, anchor='c')
d.badge_row(xm, ym + 58, (7, 8, 9, 10, 11), 24, anchor='c')

d.arrow([api.R(.5), db.L(.5)], tag='api->db', width=3)
d.label((api.x2 + db.x) / 2, ym, 'SQL<br><span class="p">[одна транзакция<br>на операцию]</span>', size=14.5, pad='4px 10px')

# API -> mail, API -> SSO
xa = mail.cx
d.arrow([api.Tx(xa), mail.Bx(xa)], tag='api->mail')
d.label(xa, 511, 'письмо с кодом <span class="p">[SMTP, STARTTLS]</span>', size=14.5)
xs = sso.cx
d.arrow([api.Tx(xs), sso.Bx(xs)], dashed=True, color=ARROW_SOFT, tag='api->sso')
d.label(xs, 516, 'проверка учётной записи<br><span class="p">[OpenID Connect]</span>', size=14.5)

# mail -> people (delivery happens outside the system)
px_mid = M + 142
d.arrow([mail.L(.5), (px_mid, mail.cy), (px_mid, 740)], dashed=True, color=ARROW_SOFT, r=22, tag='mail->people')
d.label(770, mail.cy, 'письмо с кодом подтверждения приходит на почту пользователя', steps=(2, 3, 4), size=14.5, bsize=24)

# API -> files, worker -> files
xf = files.cx
d.arrow([api.Bx(xf), files.Tx(xf)], tag='api->files')
d.label(xf, GAP12, 'фото, события лога', size=14.5)
yw = ROW2_Y + 150
d.arrow([worker.Ly(yw), files.Ry(yw)], tag='worker->files')
d.label((files.x2 + worker.x) / 2, yw - 22, 'лог импорта', size=13.5, cls='bare', pad='1px 3px')

# worker -> DB, scripts -> DB
xw = 2316
d.arrow([worker.Tx(xw), db.Bx(xw)], tag='worker->db')
d.label(xw - 30, GAP12, 'импорт, сверка <span class="p">[SQL]</span>', size=14.5)
# worker -> site
xs2 = site.cx
d.arrow([worker.Bx(xs2), site.Tx(xs2)], tag='worker->site')
d.label(xs2, 1629, 'расписание групп <span class="p">[HTTPS, только чтение]</span>', steps=(1,), size=14.5, bsize=24)

# admin -> API (administrative routes), gov -> admin
ya = p_adm.cy
xc = 1958
d.arrow([p_adm.L(.5), (xc, ya), (xc, ROW1_Y + 40), (api.x2, ROW1_Y + 40)], r=16, tag='admin->api')
d.label(xc, 586, '/api/v1/admin/* <span class="p">[HTTPS]</span>', steps=(0, 3, 4, 6), size=14, bsize=22)
d.arrow([p_gov.L(.5), p_adm.R(.5)], dashed=True, color=ARROW_SOFT, tag='gov->admin')
d.label((p_gov.x + p_adm.x2) / 2, p_gov.cy, 'П-1,<br>П-3', size=13.5, pad='2px 7px')

# ------------------------------------------------------------------ how to read + legend
legend(d, M, 1306, 1132, 480)

# ------------------------------------------------------------------ composition panels
PY, PH2, AW2 = 1814, 416, 1720
attr_panel(d, M, PY, AW2, PH2, 'Атрибутивный состав: какие данные хранит система', ATTR_LOGICAL,
           widths=[425, 365, 450, 364], gap=20, fs=14.5,
           note='буквы A–E — блоки базы данных на схеме · <u>подчёркнут</u> ключ · <span class="fk">→</span> ссылка на сущность')
tech_panel(d, M + AW2 + 22, PY, W - 2 * M - AW2 - 22, PH2, 'Технический состав: на чём система работает', [
    ('monitor-smartphone', 'Устройство пользователя', 'смартфон или ПК; браузер с WasmGC: Chrome и Edge 119+, Firefox 120+, Safari 18.2+'),
    ('app-window', 'Клиентское приложение', 'Kotlin, Compose Multiplatform; сборка под веб Kotlin/Wasm, статические файлы'),
    ('server', 'API-сервер и фоновые задачи', 'Go 1.24+; один исполняемый файл <code>bsserver</code>, два процесса: <code>serve</code> и <code>worker</code>'),
    ('database', 'База данных', 'PostgreSQL 16; база <code>mai_points</code>, схема <code>mai</code>, миграции goose; роли mai_owner, mai_app, mai_admin'),
    ('folder-open', 'Объекты и логи', 'S3-совместимое хранилище (MinIO на стенде) для фото; логи — файлы JSON на диске'),
    ('hard-drive', 'Узел', 'один сервер: Docker Compose, обратный прокси Caddy 2 (TLS). На защите — ноутбук команды (4 ядра, 8 ГБ), при внедрении — сервер МАИ (Linux, 4 vCPU, 8 ГБ, 200 ГБ)'),
    ('network', 'Каналы связи', 'HTTPS 443 — клиент, административный API и сайт расписания; SMTP 587 — почта; порты базы данных и MinIO наружу закрыты'),
], fs=14, ns=15, top=54)

d.extra_css += '''
.area{position:absolute;border-radius:22px;background:#EAF1FA}
.systab{position:absolute;transform:translateY(-50%);display:flex;align-items:center;gap:9px;background:#fff;padding:5px 16px 5px 12px;
  border-radius:999px;border:2px solid #7F97B5;color:#1F3F66;font-weight:700;font-size:16.5px;white-space:nowrap}
.systab i{font-style:normal;font-weight:500;color:#6B7A90;font-size:14px;margin-left:4px}
.rowchip{flex-direction:row;align-items:center;gap:10px;padding:4px 12px}
.rowchip .ctt{font-size:15.5px;white-space:nowrap}
.rowchip .csub{font-size:14px;margin:0 auto 0 0;white-space:nowrap;color:#5A6A80}
'''

out = sys.argv[1] if len(sys.argv) > 1 else 'd1.html'
d.save(out, 'Архитектура: весь путь')
print(W, H)
