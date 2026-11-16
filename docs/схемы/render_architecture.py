"""Render project diagrams for the Go services and administrative API.

Run with Python 3, Pillow and reportlab. Existing diagram basenames are preserved.
Detailed Solution is owned by the separate render_solution.py generator.
The ER SVG renderer supports the deterministic primitives emitted by render_er.py.
"""
from pathlib import Path
import html
import math
import xml.etree.ElementTree as ET

from PIL import Image, ImageDraw, ImageFont
from reportlab.pdfgen import canvas as pdf_canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

ROOT = Path(__file__).resolve().parent
FONTS = Path('/System/Library/Fonts/Supplemental')
if not (FONTS / 'Arial.ttf').exists():
    FONTS = Path('/usr/share/fonts/truetype/dejavu')
REGULAR = FONTS / ('Arial.ttf' if (FONTS / 'Arial.ttf').exists() else 'DejaVuSans.ttf')
BOLD = FONTS / ('Arial Bold.ttf' if (FONTS / 'Arial Bold.ttf').exists() else 'DejaVuSans-Bold.ttf')
pdfmetrics.registerFont(TTFont('Diagram', str(REGULAR)))
pdfmetrics.registerFont(TTFont('DiagramBold', str(BOLD)))


def font(size, bold=False):
    return ImageFont.truetype(str(BOLD if bold else REGULAR), size)


def wrap(text, width, size=28, bold=False):
    face = font(size, bold)
    result = []
    for paragraph in text.split('\n'):
        current = ''
        for word in paragraph.split():
            candidate = (current + ' ' + word).strip()
            if current and face.getlength(candidate) > width:
                result.append(current)
                current = word
            else:
                current = candidate
        result.append(current)
    return result


class Drawing:
    def __init__(self, width, height, basename, pdf=False):
        self.width = width
        self.height = height
        self.basename = basename
        self.image = Image.new('RGB', (width, height), '#ffffff')
        self.draw = ImageDraw.Draw(self.image)
        self.svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">', '<rect width="100%" height="100%" fill="white"/>']
        self.pdf = pdf_canvas.Canvas(str(ROOT / (basename + '.pdf')), pagesize=(width, height)) if pdf else None

    def rectangle(self, x, y, width, height, fill, stroke='#cad5e1'):
        self.draw.rectangle((x, y, x + width, y + height), fill=fill, outline=stroke, width=2)
        self.svg.append(f'<rect x="{x}" y="{y}" width="{width}" height="{height}" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')
        if self.pdf:
            self.pdf.setFillColor(fill)
            self.pdf.setStrokeColor(stroke)
            self.pdf.rect(x, self.height - y - height, width, height, fill=1, stroke=1)

    def text(self, x, y, text, size=28, bold=False, color='#172d45'):
        self.draw.text((x, y), text, font=font(size, bold), fill=color, anchor='lt')
        self.svg.append(f'<text x="{x}" y="{y}" font-family="Arial,DejaVu Sans,sans-serif" font-size="{size}" font-weight="{"bold" if bold else "normal"}" fill="{color}" dominant-baseline="text-before-edge">{html.escape(text)}</text>')
        if self.pdf:
            self.pdf.setFont('DiagramBold' if bold else 'Diagram', size)
            self.pdf.setFillColor(color)
            self.pdf.drawString(x, self.height - y - size * .83, text)

    def line(self, points, color='#64788e', arrow=False):
        self.draw.line(points, fill=color, width=3)
        coords = ' '.join(f'{x},{y}' for x, y in points)
        self.svg.append(f'<polyline points="{coords}" stroke="{color}" stroke-width="3" fill="none"/>')
        if self.pdf:
            self.pdf.setStrokeColor(color)
            self.pdf.setLineWidth(3)
            path = self.pdf.beginPath()
            path.moveTo(points[0][0], self.height-points[0][1])
            for x, y in points[1:
                ]:
                path.lineTo(x, self.height-y)
            self.pdf.drawPath(path)
        if arrow:
            x, y = points[-1]
            x0, y0 = points[-2]
            angle = math.atan2(y-y0, x-x0)
            tips = [(x-18*math.cos(angle-.45), y-18*math.sin(angle-.45)), (x,y), (x-18*math.cos(angle+.45), y-18*math.sin(angle+.45))]
            self.line(tips, color)

    def save(self):
        self.image.save(ROOT / (self.basename + '.png'), optimize=True)
        (ROOT / (self.basename + '.svg')).write_text('\n'.join(self.svg + ['</svg>']))
        if self.pdf:
            self.pdf.showPage()
            self.pdf.save()


def node(key, title, body, kind='service'):
    return (key, title, body, kind)


def graph(prefix, title, layers, edges, pdf=False):
    basename = next(p.stem for p in ROOT.glob(prefix + '*.png'))
    width = 2600
    height = 210 + len(layers)*400
    image = Drawing(width, height, basename, pdf)
    image.text(80, 44, title, 46, True)
    image.text(80, 110, 'МВП 0 · бизнес-сценарии Go · отдельный административный API', 28, color='#52687e')
    positions = {}
    for row, layer in enumerate(layers):
        card_width = (width-160-70*(len(layer)-1))/len(layer)
        for column, item in enumerate(layer):
            if prefix in ('4. Конструирование - 03', '3. Тех проект - 02') and item[0] == 'api':
                item = node('api', 'Система баллов МАИ', 'Учёт посещаемости, баллы и магазин, пользовательский и административный доступ')
            x = 80+column*(card_width+70)
            y = 200+row*400
            positions[item[0]] = (x,y,card_width,250,item)
    # Connections occupy the space between rows, beneath the cards.
    for source, target, label in edges:
        x,y,w,h,_ = positions[source]
        x2,y2,w2,h2,_ = positions[target]
        if y == y2:
            start = (x+w/2, y+h)
            end = (x2+w2/2, y2+h2)
            corridor = y+h+95
            points=[start,(start[0],corridor),(end[0],corridor),end]
            lx=(start[0]+end[0])/2-150
            ly=y+h+20
            label_width=300
        else:
            start=(x+w/2,y+h)
            end=(x2+w2/2,y2)
            mid=(start[1]+end[1])/2
            points=[start,(start[0],mid),(end[0],mid),end]
            lx=(start[0]+end[0])/2-180
            ly=mid-30
            label_width=360
        image.line(points, arrow=True)
        if label:
            rows=wrap(label,label_width,23)
            image.rectangle(lx-8,ly-5,label_width+16,len(rows)*29+8,'#ffffff','#ffffff')
            for i,text in enumerate(rows):
                image.text(lx,ly+29*i,text,23)
    colors={'service':'#e9f2fc','person':'#f0f3f7','database':'#fff1de','external':'#edf4ee','admin':'#e6eefc'}
    for x,y,w,h,(_,heading,body,kind) in positions.values():
        image.rectangle(x,y,w,h,colors[kind])
        titles=wrap(heading,w-50,31,True)
        for i,text in enumerate(titles):
            image.text(x+25,y+24+38*i,text,31,True)
        body_y=y+34+len(titles)*38
        body_lines=wrap(body,w-50,27)
        if body_y+len(body_lines)*33 > y+h-12:
            raise ValueError(f'Text overflow in {basename}: {heading}')
        for i,text in enumerate(body_lines):
            image.text(x+25,body_y+i*33,text,27)
    image.text(80,height-62,'PostgreSQL обеспечивает целостность и аудит · права и переходы проверяются сервисами Go',26,color='#52687e')
    image.save()
    print(basename)


def render_er_svg(path):
    tree=ET.fromstring(path.read_text())
    width,height=int(tree.attrib['width']),int(tree.attrib['height'])
    image=Image.new('RGB',(width,height),'white')
    draw=ImageDraw.Draw(image)
    for e in tree:
        tag=e.tag.rsplit('}',1)[-1]
        a=e.attrib
        color=a.get('fill','black')
        stroke=a.get('stroke')
        line_width=int(float(a.get('stroke-width','1')))
        if tag=='rect':
            if a.get('width')=='100%':
                continue
            x,y,w,h=[float(a.get(k,'0')) for k in ['x','y','width','height']]
            draw.rectangle((x,y,x+w,y+h),fill=None if color=='none' else color,outline=stroke,width=line_width)
        elif tag=='ellipse':
            x,y,rx,ry=[float(a[k]) for k in ['cx','cy','rx','ry']]
            draw.ellipse((x-rx,y-ry,x+rx,y+ry),fill=None if color=='none' else color,outline=stroke,width=line_width)
        elif tag in ('polyline','polygon'):
            points=[tuple(map(float,p.split(','))) for p in a['points'].split()]
            if tag=='polygon':
                draw.polygon(points,fill=None if color=='none' else color,outline=stroke,width=line_width)
            else:draw.line(points,fill=stroke,width=line_width)
        elif tag=='text':
            draw.text((float(a['x']),float(a['y'])),e.text or '',font=font(int(a['font-size']),a.get('font-weight')=='bold'),fill=color,anchor='lt')
    image.save(path.with_suffix('.png'),optimize=True)



def bpmn():
    basename = next(p.stem for p in ROOT.glob('3. Тех проект - 05*.png'))
    d = Drawing(3000, 1550, basename)
    d.text(70, 40, 'BPMN · Посещаемость, покупка и административное исправление', 44, True)
    d.text(70, 105, '15.11.2026 · сплошная линия — последовательность · пунктир — сообщение между участниками', 27)
    lanes = [('Преподаватель', 200), ('Администратор', 440), ('Система Go', 680), ('Студент', 960), ('Магазин', 1200)]
    for label, y in lanes:
        d.rectangle(65, y, 2870, 210, '#f4f7fb')
        d.rectangle(65, y, 320, 210, '#e2ebf7')
        for i, line in enumerate(wrap(label, 275, 28, True)):
            d.text(88, y+70+i*36, line, 28, True)
    def task(x, y, title, body):
        d.rectangle(x,y,540,150,'#ffffff','#6988a6')
        for i,line in enumerate(wrap(title,500,29,True)):
            d.text(x+20,y+18+i*35,line,29,True)
        for i,line in enumerate(wrap(body,500,25)):
            d.text(x+20,y+65+i*30,line,25)
    task(460,230,'Отправить ведомость','Статусы, ожидаемая ревизия, ключи')
    task(460,470,'Исправить посещение','/admin/*, причина и историческая группа')
    task(460,710,'Провести посещения','Права, ревизия, начисление или компенсация')
    task(1080,710,'Оформить покупку','Блокировки, заказ, оплата и остаток')
    task(1700,710,'Провести событие заказа','Выдача, отмена или полный возврат')
    task(1080,990,'Купить или отменить','Сессия студента и ключ операции')
    task(1700,1230,'Выдать или принять возврат','shop, чужой заказ, проверка срока')
    d.line([(1000,785),(1080,785)],arrow=True)
    d.line([(1620,785),(1700,785)],arrow=True)
    # Dashed message flows between BPMN pools.
    for points in [[(730,620),(730,710)],[(1350,990),(1350,860)],[(1970,1230),(1970,860)]]:
        (x,y),(x2,y2)=points
        length=math.hypot(x2-x,y2-y)
        for start in range(0,int(length),22):
            stop=min(start+12,length)
            d.line([(x+(x2-x)*start/length,y+(y2-y)*start/length),(x+(x2-x)*stop/length,y+(y2-y)*stop/length)])
        d.line([(x2,y2-15 if y2>y else y2+15),(x2,y2)],arrow=True)
    # A teacher message bypasses the independent administrative participant.
    teacher_message=[(1000,305),(2450,305),(2450,685),(1000,685),(1000,710)]
    for (x,y),(x2,y2) in zip(teacher_message,teacher_message[1:
        ]):
        length=math.hypot(x2-x,y2-y)
        for start in range(0,int(length),22):
            stop=min(start+12,length)
            d.line([(x+(x2-x)*start/length,y+(y2-y)*start/length),(x+(x2-x)*stop/length,y+(y2-y)*stop/length)])
    d.line([(1000,695),(1000,710)],arrow=True)
    for x, radius in [(420,15),(2310,19)]:
        d.draw.ellipse((x-radius,785-radius,x+radius,785+radius),fill='#ffffff',outline='#52687e',width=3)
        d.svg.append(f'<circle cx="{x}" cy="785" r="{radius}" fill="white" stroke="#52687e" stroke-width="3"/>')
    d.line([(435,785),(460,785)],arrow=True)
    d.line([(2240,785),(2290,785)],arrow=True)
    d.text(1050,320,'Сообщение ведомости',25)
    d.text(70,1470,'Каждый изменяющий сценарий Go фиксирует данные и аудит одной транзакцией PostgreSQL.',28)
    d.save()



def usecases():
    basename = next(p.stem for p in ROOT.glob('3. Тех проект - 01*.png'))
    bands = [
        ('Пользователь', [('ВИ-1','Зарегистрироваться'),('ВИ-2','Отправить код'),('ВИ-3','Войти')]),
        ('Студент', [('ВИ-4','Выбрать группу'),('ВИ-5','Баланс и история'),('ВИ-6','Посещаемость'),('ВИ-7','Витрина'),('ВИ-8','Купить товар'),('ВИ-9','Свои заказы'),('ВИ-10','Отменить заказ')]),
        ('Преподаватель', [('ВИ-11','Своё расписание'),('ВИ-12','Отметить посещаемость'),('ВИ-13','Исправить в день занятия')]),
        ('Магазин', [('ВИ-15','Вести каталог'),('ВИ-16','Найти заказ по коду'),('ВИ-17','Выдать заказ'),('ВИ-18','Принять возврат')]),
        ('Администратор', [('ВИ-19','Назначить роль'),('ВИ-20','Изменить параметры'),('ВИ-21','Исправить данные'),('ВИ-22','Смотреть аудит'),('ВИ-23','Подключить преподавателя'),('ВИ-24','Запустить импорт')]),
        ('Таймер', [('ВИ-24','Импорт в 03:00'),('ВИ-25','Сверка раз в час')]),
        ('Общие сценарии', [('ВИ-14','Начислить или отменить баллы')]),
    ]
    height=350+sum(80+math.ceil(len(cases)/3)*220 for _,cases in bands)
    d=Drawing(2600,height,basename)
    d.text(70,40,'UML · Варианты использования МВП 0',46,True)
    d.text(70,110,'Администратор работает через API · бизнес-сценарии выполняются общими сервисами Go',28)
    d.rectangle(470,180,2060,height-300,'#ffffff','#64788e')
    d.text(500,195,'Система баллов МАИ',30,True)
    y=265
    for actor,cases in bands:
        rows=math.ceil(len(cases)/3)
        cy=y+70
        if actor!='Общие сценарии':
            d.draw.ellipse((190,cy-58,230,cy-18),outline='#314b65',width=3)
            d.svg.append(f'<circle cx="210" cy="{cy-38}" r="20" stroke="#314b65" fill="white" stroke-width="3"/>')
            for points in [[(210,cy-18),(210,cy+45)],[(165,cy+5),(255,cy+5)],[(210,cy+45),(170,cy+90)],[(210,cy+45),(250,cy+90)]]:
                d.line(points)
            label=wrap(actor,350,28,True)
            for i,line in enumerate(label):
                d.text(60,cy+110+i*35,line,28,True)
        for i,(code,title) in enumerate(cases):
            row,column=divmod(i,3)
            x=530+column*650
            top=y+row*220
            if actor!='Общие сценарии':
                d.line([(300,cy+10),(430,cy+10),(430,top-30),(x+280,top-30),(x+280,top)])
            d.draw.ellipse((x,top,x+570,top+160),fill='#e9f2fc',outline='#6988a6',width=2)
            d.svg.append(f'<ellipse cx="{x+285}" cy="{top+80}" rx="285" ry="80" fill="#e9f2fc" stroke="#6988a6" stroke-width="2"/>')
            text_lines=[code]+wrap(title,440,29)
            for j,line in enumerate(text_lines):
                size=26 if j==0 else 29
                left=x+(570-font(size,j==0).getlength(line))/2
                d.text(left,top+80-len(text_lines)*18+j*36,line,size,j==0)
        y+=80+rows*220
    d.text(70,height-85,'Включения и расширения, внешняя почта и источник расписания раскрыты в описании ВИ и потоках КД.',25)
    d.save()


def main():
    users=node('users','Студент · преподаватель · магазин','Пользовательские кабинеты, сессия, собственные данные','person')
    admin=node('admin','Администратор','Личная сессия, отдельные административные маршруты','admin')
    api=node('api','API-сервер Go','Права, бизнес-сценарии, транзакции, общая логика проведения')
    db=node('db','PostgreSQL 16','mai_points · ограничения, ledger, проекция balances, аудит','database')
    worker=node('worker','Worker Go','Импорт в 03:00, сверка раз в час, транзакция на студента')
    files=node('files','S3 / MinIO и логи','Фото: объекты MinIO; JSON-логи в отдельном томе','database')
    mai=node('mai','Расписание МАИ','HTTPS, только чтение, GUID преподавателя','external')
    mail=node('mail','Почта МАИ','SMTP, коды регистрации и сброса пароля','external')
    policy=node('policy','Администрация МАИ','Решения о ставке П-1 и сроке возврата П-3','person')
    context_edges=[('users','api','HTTPS, КД 1–21'),('admin','api','Admin API, КД 22–28'),('policy','api','Решения, КД 31'),('api','mai','Расписание, КД 29'),('api','mail','Письмо, КД 30')]
    if False: graph('4. Конструирование - 03','C4 · Контекст системы',[[users,admin,policy],[api],[mai,mail]],context_edges)
    client=node('client','Клиентское приложение','Kotlin/Wasm, кабинеты пользователей, REST API')
    if False: graph('4. Конструирование - 04','C4 · Контейнеры',[[client,admin],[api,worker],[db,files,mail,mai]], [('client','api','HTTPS, JSON'),('admin','api','/api/v1/admin/*'),('api','db','pgx.Tx, SQL'),('worker','db','Импорт и сверка'),('worker','mai','HTTPS'),('api','files','Фото и логи'),('api','mail','SMTP')])
    auth=node('auth','Аутентификация и права','Сессия, первый вход, предметные роли, административный доступ')
    handlers=node('handlers','HTTP-обработчики','Пользовательские маршруты и /admin/*, DTO, ответы')
    accounts=node('accounts','accounts · teachers','Регистрация, первый вход, роли, группы, GUID')
    attendance=node('attendance','attendance · schedule','Ведомость, ревизия, дневное окно, поздняя коррекция')
    shop=node('shop','shop','Каталог, покупка, выдача, отмена и возврат')
    points=node('points','points · общее проведение','Идемпотентность, операции, ledger и блокировка баланса')
    if False: graph('4. Конструирование - 06','C4 · Компоненты API-сервера',[[handlers,auth],[accounts,attendance,shop],[points],[db,files,mail]], [('auth','handlers','Проверенный исполнитель'),('handlers','accounts','Сценарий Go'),('handlers','attendance','Сценарий Go'),('handlers','shop','Сценарий Go'),('attendance','points','Одна транзакция'),('shop','points','Одна транзакция'),('points','db','Параметризованный SQL')])
    scheduler=node('scheduler','Планировщик Go','Один экземпляр задач, импорт 03:00, сверка раз в час')
    importer=node('importer','Сервис импорта Go','Загрузить, проверить, сопоставить, записать транзакцией')
    reconcile=node('reconcile','points.ReconcileStudent','FOR UPDATE balances, свежая сумма ledger, аудит, COMMIT')
    if False: graph('4. Конструирование - 07','C4 · Фоновые задачи',[[scheduler],[importer,reconcile],[mai,db,files]], [('scheduler','importer','03:00'),('scheduler','reconcile','Раз в час'),('importer','mai','HTTPS'),('importer','db','Одна транзакция записи'),('reconcile','db','Транзакция на студента'),('importer','files','import.log')])
    proxy=node('proxy','proxy · Caddy 2','HTTPS :443, статика клиента, /api/* → api:8080')
    infra=node('infra','Техническое обслуживание','migrate, demo seed, секреты, технический доступ')
    if False: graph('4. Конструирование - 10','C4 · Развёртывание',[[client,admin],[proxy],[api,worker],[db,files,infra]], [('client','proxy','HTTPS :443'),('admin','proxy','HTTPS, Bearer'),('proxy','api','HTTP :8080'),('api','db','SQL :5432, mai_app'),('worker','db','SQL, mai_app'),('api','files','Фото и логи'),('infra','db','Миграции и seed')])
    path_layers=[
      [node('prepare','Подготовка','Миграции, справочники и технический bootstrap администратора'),node('import','Расписание','Импорт Go в 03:00, группы, преподаватели, занятия'),node('signup','Учётные записи','Регистрация студента, группа, нулевой баланс')],
      [node('teacher','Подключение преподавателя','Администратор через API создаёт аккаунт и связь по GUID'),node('mark','Ведомость','Преподаватель передаёт статусы, ревизию и ключи операций'),node('award','Баллы','Go проводит operations и ledger, проекция синхронна')],
      [node('correct','Исправление','Дневное окно преподавателя, позднее исправление через /admin/*'),node('history','Баланс и история','Учётный баланс, доступные баллы, задолженность, компенсации'),node('catalog','Каталог','Магазин ведёт товары, цены, фото и остатки')],
      [node('buy','Покупка','Go блокирует баланс и товар, создаёт заказ и оплату'),node('issue','Выдача','shop проверяет чужой заказ и сохраняет событие'),node('return','Отмена и возврат','Полная компенсация, остаток, событие и аудит атомарны')],
      [node('audit','Аудит и сопровождение','Триггер сохраняет user_id администратора и db_user сервера'),node('check','Сверка','Worker Go, отдельная транзакция на каждого студента')]
    ]
    graph('4. Конструирование - 05','Архитектура · Путь от расписания до выдачи',path_layers, [('import','mark','Загруженное занятие'),('mark','award','Одна транзакция'),('award','history','После COMMIT'),('history','buy','Достаточный баланс'),('buy','issue','Код выдачи'),('issue','return','В пределах П-3'),('return','audit','Общая транзакция')],pdf=True)
    # КД, ФД, ДПД, ВИ МВП 0 and ER Chen are drawn by render_mvp0.py in Gane-Sarson, UML and Chen notations.
    # BPMN МВП 0 is maintained as a separate drawing.
    if False: graph('3. Тех проект - 02','Контекстная диаграмма · МВП 0',[[users,admin,policy],[api],[mai,mail]],context_edges)
    if False: graph('3. Тех проект - 03','Функциональная диаграмма · МВП 0',[[api],[accounts,attendance,shop],[points,worker,node('admincase','Сопровождение','Роли, параметры и исправления через /admin/*')]], [('api','accounts','Учётные записи'),('api','attendance','Расписание и отметки'),('api','shop','Магазин'),('attendance','points','Баллы'),('shop','points','Баллы')])
    if False: graph('3. Тех проект - 04','Потоки данных · МВП 0',[[users,admin],[accounts,attendance,shop],[node('data','PostgreSQL · D2–D13','Пользователи, роли, группы, занятия, посещения, баллы, товары, заказы, аудит','database'),files]], [('users','attendance','Ведомость'),('users','shop','Заказ'),('admin','accounts','Роли и аккаунты'),('admin','attendance','Позднее исправление'),('attendance','data','Посещение и операции'),('shop','data','Заказ и операции'),('accounts','data','Учётные данные')])
    from render_states import main as render_states
    render_states()
    for path in ROOT.glob('*ER*табличная*.svg'):
        render_er_svg(path)


if __name__ == '__main__':
    main()
