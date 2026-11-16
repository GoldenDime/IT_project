#!/usr/bin/env python3
"""Shared content of both diagrams: the 13 steps of the path, the route band, the legend."""
import math

from archlib import SUB, STEP_SUB, icon, badge, badges

# Steps of the path, as in docs/need-to-approve/3. Тех проект/путь-пользователя.md (v2.0).
STEPS = [
    dict(n=0, title='Подготовка', full='Подготовка', actor='Администратор',
         cap='Сид: роли, параметры П-1…П-4, слоты пар; bootstrap первого admin'),
    dict(n=1, title='Расписание', full='Расписание', actor='Сервер, ночью в 03:00',
         cap='Импорт с сайта МАИ на 14 дней; сбой группы — откат, занятия не удаляются'),
    dict(n=2, title='Регистрация', full='Регистрация студента', actor='Студент',
         cap='Почта МАИ и случайный код (хранится HMAC); группа → студент и баланс 0'),
    dict(n=3, title='Подключение', full='Подключение преподавателя', actor='Администратор',
         cap='Аккаунт, роль teacher, связь по GUID МАИ, временный пароль'),
    dict(n=4, title='Регистрация', full='Регистрация сотрудника магазина', actor='Сотрудник магазина',
         cap='Регистрация по почте; роль shop выдаёт администратор'),
    dict(n=5, title='Отметка', full='Отметка', actor='Преподаватель',
         cap='Список групп занятия; присутствующим операция +1 балл'),
    dict(n=6, title='Исправление', full='Исправление', actor='Преподаватель',
         cap='До полуночи; отмена на полную сумму, баланс может уйти в минус'),
    dict(n=7, title='Баланс и история', full='Баланс и история', actor='Студент',
         cap='Баллы, задолженность, история; сверка с движениями раз в час'),
    dict(n=8, title='Каталог', full='Каталог', actor='Сотрудник магазина',
         cap='Товары магазина: фото в S3, цена, остаток'),
    dict(n=9, title='Покупка', full='Покупка', actor='Студент',
         cap='Баллы и остаток одной транзакцией; заказ с кодом выдачи'),
    dict(n=10, title='Выдача', full='Выдача', actor='Студент и сотрудник',
         cap='Студент показывает код, сотрудник сверяет ФИО и выдаёт мерч'),
    dict(n=11, title='Отмена или возврат', full='Отмена или возврат', actor='Студент или сотрудник',
         cap='До выдачи — студент, после — 14 дней; компенсирующая операция'),
    dict(n=12, title='Журнал', full='Журнал', actor='База данных, сама',
         cap='Триггер пишет каждое изменение: что было, что стало, кто и когда'),
]

BAND_CSS = '''
.rg{position:absolute;transform:translateX(-50%);font-size:13px;font-weight:750;letter-spacing:.09em;text-transform:uppercase;white-space:nowrap}
.rb{position:absolute;transform:translate(-50%,-50%);border-radius:50%;display:grid;place-items:center;color:#fff;font-weight:800;
  font-variant-numeric:tabular-nums;letter-spacing:-.02em;box-shadow:0 0 0 5px #fff, 0 6px 14px -4px rgba(11,31,58,.45)}
.st{position:absolute;text-align:center}
.stt{font-weight:750;line-height:1.2;color:#0B1F3A;letter-spacing:-.01em}
.sta{font-weight:650;line-height:1.3;margin-top:2px}
.stc{color:#44546A;line-height:1.3;margin-top:5px;text-wrap:balance}
'''


def band(d, x0, x1, y, stations, tsize=18.5, asize=14, csize=14.5, bsz=46, text_h=128, line_w=8):
    """Route band: a coloured line with numbered stations and a short caption under each."""
    if BAND_CSS not in d.extra_css:
        d.extra_css += BAND_CSS
    n = len(stations)
    step = (x1 - x0) / n
    yl = y + 54
    cxs = [x0 + step * (i + .5) for i in range(n)]
    groups = []
    for i, s in enumerate(stations):
        sub = STEP_SUB[s['n']]
        if groups and groups[-1][0] == sub:
            groups[-1][2] = i
        else:
            groups.append([sub, i, i])
    for gi, (sub, a, b) in enumerate(groups):
        name, col = SUB[sub]
        gx0 = cxs[a] if gi == 0 else x0 + step * a
        gx1 = cxs[b] if gi == len(groups) - 1 else x0 + step * (b + 1)
        d.shapes.append(f'<line x1="{gx0:.1f}" y1="{yl}" x2="{gx1:.1f}" y2="{yl}" stroke="{col}" stroke-width="{line_w}" stroke-linecap="butt"/>')
        mid = (x0 + step * a + x0 + step * (b + 1)) / 2
        d.over.append(f'<div class="rg" style="left:{mid:.1f}px;top:{y}px;color:{col}">{name}</div>')
    for s, cx in zip(stations, cxs):
        col = SUB[STEP_SUB[s['n']]][1]
        d.over.append(f'<div class="rb" style="left:{cx:.1f}px;top:{yl}px;width:{bsz}px;height:{bsz}px;background:{col};'
                      f'font-size:{bsz * .47:.1f}px">{s["n"]}</div>')
        d.over.append(
            f'<div class="st" data-fit="st{s["n"]}" style="left:{cx - step / 2 + 4:.1f}px;top:{yl + bsz / 2 + 13}px;width:{step - 8:.1f}px;height:{text_h}px">'
            f'<div class="stt" style="font-size:{tsize}px">{s["title"]}</div>'
            f'<div class="sta" style="font-size:{asize}px;color:{col}">{s["actor"]}</div>'
            f'<div class="stc" style="font-size:{csize}px">{s["cap"]}</div></div>')
    return yl


def closed_rounded(pts, r):
    """Closed rectilinear polygon with rounded corners."""
    n = len(pts)
    segs = []
    for i in range(n):
        p0, p1, p2 = pts[i - 1], pts[i], pts[(i + 1) % n]
        d1 = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        d2 = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
        rr = min(r, d1 / 2, d2 / 2)
        a = (p1[0] + (p0[0] - p1[0]) * rr / d1, p1[1] + (p0[1] - p1[1]) * rr / d1)
        b = (p1[0] + (p2[0] - p1[0]) * rr / d2, p1[1] + (p2[1] - p1[1]) * rr / d2)
        segs.append((a, p1, b))
    out = f'M{segs[0][2][0]:.1f},{segs[0][2][1]:.1f}'
    for a, p1, b in segs[1:] + segs[:1]:
        out += f' L{a[0]:.1f},{a[1]:.1f} Q{p1[0]:.1f},{p1[1]:.1f} {b[0]:.1f},{b[1]:.1f}'
    return out + ' Z'


def boundary_path(x0, y0, x1, y1, nx, ny, r=28):
    """L-shaped system boundary: full width on top, a notch cut out of the bottom-left corner."""
    return closed_rounded([(x0, y0), (x1, y0), (x1, y1), (nx, y1), (nx, ny), (x0, ny)], r)


LEGEND_CSS = '''
.pn{position:absolute;border-radius:22px;background:#FBFCFE;border:1.5px solid #DCE3EC}
.pnt{position:absolute;font-size:13.5px;font-weight:750;letter-spacing:.09em;text-transform:uppercase;color:#51627A;white-space:nowrap}
.how{position:absolute;color:#33435A;line-height:1.42}
.how b{color:#0F1B2D;font-weight:650}
.ex{position:absolute;display:flex;align-items:center;gap:6px;white-space:nowrap}
.ex .exn{font-weight:700;color:#0B1F3A;margin:0 8px 0 5px;display:inline-block}
.ex .pl{border-radius:9px;padding:4px 10px;background:#E3EDFA;color:#12345C;font-weight:550}
.ex .pl.p{background:#0B3D75;color:#fff}
.ex .pl.e{background:#6B7686;color:#fff}
.ex .pl i{font-style:normal;font-weight:400;opacity:.82}
.ex .ch{color:#7C8A9E;display:flex}
.lgr{position:absolute;display:flex;align-items:center;white-space:nowrap;color:#1B2A40}
.lgr .lgi{display:inline-flex;align-items:center;gap:9px}
.lgr .lgh{font-weight:650;color:#0F1B2D}
.lgr .sw{flex:none;display:inline-flex}
.dot{display:inline-block;width:16px;height:16px;border-radius:50%;flex:none}
'''


def legend(d, x, y, w, h, fs=15.5):
    # Bottom-left panel: how to read the diagram (worked examples) and the legend.
    if LEGEND_CSS not in d.extra_css:
        d.extra_css += LEGEND_CSS
    d.under.append(f'<div class="pn" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px"></div>')
    px = x + 28
    d.over.append(f'<div class="pnt" style="left:{px}px;top:{y + 22}px">Как читать схему</div>')
    d.over.append(
        f'<div class="how" style="left:{px}px;top:{y + 50}px;width:{w - 56}px;font-size:{fs + .5}px">'
        'Найдите шаг на линии пути вверху. Кружки с тем же номером на схеме показывают, <b>кто начинает шаг</b>, '
        '<b>какая часть системы его выполняет</b> и <b>какие данные он меняет</b>. Три примера:</div>')
    ch = f'<span class="ch">{icon("chevron-right", 19, 2.4)}</span>'

    def ex(yy, n, name, parts, nw):
        items = ch.join(f'<span class="pl {c}">{t}</span>' for t, c in parts)
        d.over.append(f'<div class="ex" style="left:{px}px;top:{yy}px;font-size:{fs - .5}px">{badge(n)}'
                      f'<span class="exn" style="width:{nw}px">{name}</span>{items}</div>')

    nw = 94
    ex(y + 118, 1, 'Расписание', [('Фоновые задачи <i>· импорт</i>', ''), ('БД ВУЗа <i>· сайт расписания</i>', 'e'),
                                  ('База данных <i>· вуз, расписание</i>', '')], nw)
    ex(y + 164, 5, 'Отметка', [('Преподаватель', 'p'), ('Кабинет преподавателя', ''), ('API-сервер <i>· посещаемость</i>', ''),
                               ('База данных <i>· посещения, баллы</i>', '')], nw)
    ex(y + 210, 9, 'Покупка', [('Студент', 'p'), ('Кабинет студента', ''), ('API-сервер <i>· заказы</i>', ''),
                               ('База данных <i>· магазин, баллы</i>', '')], nw)

    # ---- legend
    ly = y + 270
    d.under.append(f'<div style="position:absolute;left:{px}px;top:{ly - 10}px;width:{w - 56}px;border-top:1.5px solid #DCE3EC"></div>')
    d.over.append(f'<div class="pnt" style="left:{px}px;top:{ly + 10}px">Условные обозначения</div>')

    def lgrow(yy, items, gap=30, head=None):
        hh = f'<span class="lgh" style="margin-right:{gap - 8}px">{head}</span>' if head else ''
        inner = ''.join(f'<span class="lgi" style="margin-right:{gap}px"><span class="sw">{sw}</span><span>{text}</span></span>'
                        for sw, text in items)
        d.over.append(f'<div class="lgr" style="left:{px}px;top:{yy}px;height:34px;font-size:{fs}px">{hh}{inner}</div>')

    lgrow(ly + 42, [(f'<span class="dot" style="background:{SUB[k][1]}"></span>', SUB[k][0])
                    for k in ('ops', 'sch', 'acc', 'att', 'pts', 'shop')], gap=24, head='Цвет шага — подсистема:')
    person = ('<svg width="34" height="34" viewBox="0 0 34 34"><rect x="2" y="12" width="30" height="20" rx="6" fill="#0B3D75"/>'
              '<circle cx="17" cy="9" r="7" fill="#0B3D75" stroke="#fff" stroke-width="2"/></svg>')
    ct = '<svg width="38" height="26" viewBox="0 0 38 26"><rect x="1" y="1" width="36" height="24" rx="6" fill="#2C6FBB"/></svg>'
    part = ('<svg width="38" height="26" viewBox="0 0 38 26"><rect x="1" y="1" width="36" height="24" rx="6" fill="#2C6FBB"/>'
            '<rect x="6" y="7" width="26" height="12" rx="4" fill="#fff"/></svg>')
    cyl = ('<svg width="34" height="30" viewBox="0 0 34 30"><path d="M2,7 A15,5 0 0 1 32,7 L32,23 A15,5 0 0 1 2,23 Z" fill="#2C6FBB"/>'
           '<ellipse cx="17" cy="7" rx="15" ry="5" fill="#4C8AD0"/></svg>')
    ext = '<svg width="38" height="26" viewBox="0 0 38 26"><rect x="1" y="1" width="36" height="24" rx="6" fill="#6B7686"/></svg>'
    fut = ('<svg width="38" height="26" viewBox="0 0 38 26"><rect x="1.5" y="1.5" width="35" height="23" rx="6" fill="#fff" '
           'stroke="#9AA8BA" stroke-width="2" stroke-dasharray="5 4"/></svg>')
    lgrow(ly + 90, [(person, 'человек'), (ct, 'контейнер системы'), (part, 'его часть'), (cyl, 'хранилище данных'),
                    (ext, 'внешняя система'), (fut, 'после МВП 0')], gap=26)
    solid = ('<svg width="54" height="16" viewBox="0 0 54 16"><line x1="2" y1="8" x2="42" y2="8" stroke="#33435A" stroke-width="2.6" '
             'stroke-linecap="round"/><polygon points="53,8 39,2.5 43,8 39,13.5" fill="#33435A"/></svg>')
    dash = ('<svg width="54" height="16" viewBox="0 0 54 16"><line x1="2" y1="8" x2="42" y2="8" stroke="#7C8A9E" stroke-width="2.4" '
            'stroke-dasharray="7 5" stroke-linecap="round"/><polygon points="53,8 39,2.5 43,8 39,13.5" fill="#7C8A9E"/></svg>')
    bnd = ('<svg width="54" height="22" viewBox="0 0 54 22"><rect x="2" y="2" width="50" height="18" rx="7" fill="#F7FAFE" stroke="#7F97B5" '
           'stroke-width="2" stroke-dasharray="7 5"/></svg>')
    lgrow(ly + 138, [(solid, 'обращение: что передаётся <span style="color:#66768C">[как]</span>'),
                     (dash, 'вне системы или после МВП 0'), (bnd, 'граница системы')], gap=34)


# ---------------------------------------------------------------------------
# Composition panels: attribute composition (what data the system keeps) and
# technical composition (what the system runs on).
PANEL_CSS = '''
.acol{position:absolute}
.ablk{margin-bottom:13px}
.ah{display:flex;align-items:center;gap:9px;font-weight:700;color:#12345C;margin-bottom:6px;white-space:nowrap}
.ah .al{flex:none;display:grid;place-items:center;width:23px;height:23px;border-radius:7px;background:#2C6FBB;color:#fff;font-size:13px;font-weight:750}
.ah .al.g{background:#6B7686}
.ah i{font-style:normal;font-weight:500;color:#6B7A90}
.ae{line-height:1.36;margin:0 0 5px 0;color:#3A4A60;padding-left:12px;border-left:2.5px solid #D5DFEC}
.ae b{color:#0F1B2D;font-weight:650;margin-right:5px}
.ae u{text-decoration-thickness:1.6px;text-underline-offset:3px;color:#0F1B2D}
.ae .fk{color:#1F5FA8;white-space:nowrap}
.ae .ty{color:#8493A8}
.ae.m{font-family:'JetBrains Mono','DejaVu Sans Mono',monospace;font-feature-settings:"calt" 0;letter-spacing:-.02em}
.ae.m b{font-weight:700;margin-right:7px}
.pnn{position:absolute;color:#66768C;white-space:nowrap}
.pnn u{text-decoration-thickness:1.6px;text-underline-offset:3px}
.pnn .fk{color:#1F5FA8}
.trw{display:flex;gap:13px;align-items:flex-start;margin-bottom:7px}
.trw .ti{flex:none;width:34px;height:34px;border-radius:10px;background:#E3EDFA;color:#1F5FA8;display:grid;place-items:center;margin-top:1px}
.trw .tn{font-weight:650;color:#0F1B2D;line-height:1.25}
.trw .tx{color:#3A4A60;line-height:1.34;margin-top:1px}
'''


def _panel(d, x, y, w, h, title, note=None, nsize=14):
    for css in (LEGEND_CSS, PANEL_CSS):
        if css not in d.extra_css:
            d.extra_css += css
    d.under.append(f'<div class="pn" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px"></div>')
    d.over.append(f'<div class="pnt" style="left:{x + 28}px;top:{y + 22}px">{title}</div>')
    if note:
        d.over.append(f'<div class="pnn" style="right:{d.w - (x + w) + 28}px;top:{y + 21}px;font-size:{nsize}px">{note}</div>')


def attr_panel(d, x, y, w, h, title, cols, widths=None, fs=14.5, hs=15.5, gap=30, note=None, mono=False, top=58):
    """cols: list of columns; a column is a list of (letter, name, hint, [(entity, attrs_html), ...])."""
    _panel(d, x, y, w, h, title, note)
    inner = w - 56
    n = len(cols)
    if not widths:
        widths = [(inner - gap * (n - 1)) / n] * n
    cx = x + 28
    for ci, (col, cw) in enumerate(zip(cols, widths)):
        html = ''
        for letter, name, hint, ents in col:
            g = ' g' if not letter.isalpha() or letter == '·' else ''
            hi = f' <i>{hint}</i>' if hint else ''
            html += f'<div class="ablk"><div class="ah" style="font-size:{hs}px"><span class="al{g}">{letter}</span><span>{name}{hi}</span></div>'
            for ent, attrs in ents:
                html += f'<div class="ae{" m" if mono else ""}" style="font-size:{fs}px"><b>{ent}</b>{attrs}</div>'
            html += '</div>'
        d.over.append(f'<div class="acol" data-fit="acol{ci}-{title[:6]}" style="left:{cx:.0f}px;top:{y + top}px;width:{cw:.0f}px;height:{h - top - 14}px">{html}</div>')
        cx += cw + gap


def tech_panel(d, x, y, w, h, title, rows, fs=14.5, ns=15.5, note=None, top=58, cols=1, gap=30):
    """rows: [(icon, name, text_html), ...]; split into `cols` columns."""
    _panel(d, x, y, w, h, title, note)
    inner = w - 56
    cw = (inner - gap * (cols - 1)) / cols
    per = -(-len(rows) // cols)
    for ci in range(cols):
        html = ''
        for ico, name, text in rows[ci * per:(ci + 1) * per]:
            html += (f'<div class="trw"><div class="ti">{icon(ico, 19, 2)}</div><div><div class="tn" style="font-size:{ns}px">{name}</div>'
                     f'<div class="tx" style="font-size:{fs}px">{text}</div></div></div>')
        d.over.append(f'<div class="acol" data-fit="tcol{ci}-{title[:6]}" style="left:{x + 28 + ci * (cw + gap):.0f}px;top:{y + top}px;width:{cw:.0f}px;height:{h - top - 12}px">{html}</div>')


def K(s):
    return f'<u>{s}</u>'


def F(s):
    return f'<span class="fk">→ {s}</span>'


# Logical level (names of ER v2.0, Russian): for the large-scale diagram.
ATTR_LOGICAL = [
    [('A', 'Доступ и служебное', None, [
        ('Пользователь', f'{K("id")} · почта (логин) · хеш пароля · ФИО · активен · создан · сменить пароль · согласие: время, версия'),
        ('Роль', f'{K("id")} · код (teacher, shop, admin) · название'),
        ('Имеет роль', f'{K("пользователь")} {F("Пользователь")} · {K("роль")} {F("Роль")} · назначено'),
        ('Параметр', f'{K("код")} (П-1…П-4) · значение'),
        ('Запись журнала', f'{K("id")} · таблица · id записи · было · стало · когда · кто {F("Пользователь")} · логин БД'),
        ('Сессия', f'<span class="ty">(техническая)</span> {K("хеш токена")} · {F("Пользователь")} · создана · истекает'),
        ('Код подтверждения', f'<span class="ty">(техническая)</span> {K("почта, назначение")} · HMAC кода · срок · погашен · ошибки'),
    ])],
    [('B', 'Вуз', None, [
        ('Факультет', f'{K("id")} · название · код МАИ'),
        ('Группа', f'{K("id")} · номер · курс · {F("Факультет")}'),
        ('Студент', f'{K("id")} = id пользователя {F("Пользователь")} · {F("Группа")}'),
        ('Баланс', f'{K("студент")} {F("Студент")} · значение (может быть меньше 0) · обновлено · сверено'),
    ]), ('D', 'Баллы', None, [
        ('Операция баллов', f'{K("id")} · тип · {F("Студент")} · основание {F("Посещение")} или {F("Заказ")} · ключ идемпотентности · компенсирует {F("Операция баллов")}'),
        ('Движение баллов', f'{K("id")} · {F("Операция баллов")} · {F("Студент")} · сумма (плюс или минус) · создано'),
    ])],
    [('C', 'Расписание и посещаемость', None, [
        ('Преподаватель', f'{K("id")} · ФИО · почта · GUID МАИ · {F("Пользователь")}'),
        ('Предмет', f'{K("id")} · название'),
        ('Пара', f'{K("номер")} · начало · конец'),
        ('Занятие', f'{K("id")} · дата · вид · аудитория · {F("Преподаватель")} · {F("Предмет")} · {F("Пара")} · ведомость: отправлена, ревизия'),
        ('Группа на занятии', f'{K("занятие")} {F("Занятие")} · {K("группа")} {F("Группа")}'),
        ('Посещение', f'{K("id")} · статус (присутствовал, пропуск) · отмечено · {F("Группа на занятии")} · {F("Студент")}'),
    ])],
    [('E', 'Магазин', None, [
        ('Товар', f'{K("id")} · название · описание · ключ фото · цена (больше 0) · остаток (не меньше 0) · на продаже'),
        ('Заказ', f'{K("id")} · код выдачи · цена покупки · создан · {F("Студент")} · {F("Товар")}'),
        ('Событие заказа', f'{K("id")} · {F("Заказ")} · тип (оформлен, выдан, отменён, возвращён) · ревизия · когда · кто {F("Пользователь")}'),
    ]), ('·', 'Вне базы данных', None, [
        ('Объекты S3', 'фото товаров (JPEG или PNG, до 5 МБ), уникальный ключ'),
        ('Файлы логов', 'лог приложения и лог импорта (строки JSON)'),
    ])],
]
