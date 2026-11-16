from lib import *
import sys
import html as H
d = D(2400, 1700, "C4, развёртывание. «Балльная система мотивации студентов» (МВП 0): основной вариант — localhost, docker compose")
def node(x,y,w,h,label,sub,fill="#f4f7fb"):
    NODES.insert(0,f'<div style="position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{h}px;border:3px solid #555;border-radius:10px;background:{fill}"><div style="position:absolute;left:14px;top:8px;font-size:18px;font-weight:bold;color:#222">{H.escape(label)}</div><div style="position:absolute;left:14px;top:32px;right:14px;font-size:14px;color:#444">[{H.escape(sub)}]</div></div>')
NODES=[]
INF="#7aa9d6"; C["infra"]=INF
c1,c2,c3,W=710,1150,1560,360
r1,r2,r3=250,560,910
# order: inner node first inserted last -> use insert(0) so call outer last
node(670,160,1290,1080,"docker compose: проект bs, сеть bs_internal","наружу открыт только proxy: порты 443 и 80",fill="#ffffff")
node(640,60,1350,1430,"Демо-стенд / сервер","ноутбук команды: 4 ядра, 8 ГБ, Docker Desktop или Docker Engine 24+, compose v2, TZ Europe/Moscow · при внедрении — сервер МАИ: Linux, 4 vCPU, 8 ГБ, 200 ГБ")
node(40,300,540,300,"Устройство пользователя","смартфон или ПК; браузер с WasmGC: Chrome/Edge 119+, Firefox 120+, Safari 18.2+")
d.box("users",90,80,440,150,"person","Студент, преподаватель, сотрудник магазина","Люди","Работают в браузере своего устройства")
d.box("cl",80,385,460,190,"container","Клиентское приложение","Kotlin/Wasm, Compose Multiplatform",
 "Выполняется в браузере, хранит только токен сессии. На демо — браузер того же ноутбука: https://localhost","Интерфейс к процессам ДПД 1–5")
d.box("px",c1,r1,W,190,"infra","Обратный прокси (proxy)","caddy:2; порты 443, 80 → 443",
 "TLS (localhost — tls internal), статика клиента, /api/* и /healthz, /readyz → api:8080, заголовки CSP, nosniff")
d.box("api",c2,r1,W,190,"container","API-сервер (api)","bs-server, bsserver serve; :8080 только внутри",
 "REST, JSON; права на каждом запросе; пользовательские маршруты и /api/v1/admin/*; почтовый модуль","ДПД 1, 2.2, 3, 4.1–4.2, 5, 6.1–6.3")
d.box("wk",c3,r1,W,190,"container","Фоновые задачи (worker)","тот же образ, bsserver worker",
 "Импорт в 03:00 и вручную (bsserver import [--file]) с сохранением связи по GUID, сверка балансов раз в час","ДПД 2.1, 4.3")
d.box("mig",c1,r2+20,W,170,"infra","Миграции (migrate)","bs-server, bsserver migrate up; разовый",
 "Миграции goose и сид под mai_owner; api и worker стартуют только после успеха")
d.box("db",c2,r2,W,230,"db","PostgreSQL 16 (db)","postgres:16; том bs_pgdata; :5432 внутри",
 "БД mai_points, схема mai: 22 таблицы; триггеры аудита, защиты истории, ledger_apply. Роли mai_owner, mai_app, mai_admin","Хранилища D1–D13; ДПД 6.4")
d.box("fs",c3,r2,W,230,"db","S3 / MinIO (minio) и логи","minio; тома bs_minio, bs_logs; :9000 внутри",
 "Фото — объекты S3 с уникальным ключом (пишет api); /var/log/bs — app-api.log, app-worker.log, import.log","Хранилища D14, D15")
d.box("sq",c1,r3,W,190,"infra","Технический bootstrap","db/admin/bootstrap_admin.sql; psql",
 "Назначение роли admin под персональным логином mai_admin; прямой SQL попадает в аудит")
d.box("mp",c3,r3,W,190,"infra","Перехватчик почты (mailpit)","только профиль demo и dev",
 "На демо api шлёт письма сюда (SMTP :1025) вместо почты МАИ; просмотр http://localhost:8025")
d.box("adm",c1,1300,400,150,"person","Администратор","учётная запись admin; технический доступ — терминал хоста","Административный API; docker compose ps / logs / exec / run")
d.box("mai",2050,r1,320,190,"ext","Сайт расписания МАИ","Внешняя система: public.mai.ru","groups.json и <md5 номера группы>.json")
d.box("mail",2050,r2,320,190,"ext","Почта МАИ","Внешняя система: SMTP","Учётная запись системы (Д-13); на демо не используется")
d.box("sso",2050,r3,320,190,"ext","SSO МАИ","Внешняя система, при внедрении","api → OpenID Connect; ключ сопоставления — почта",dashed=True)

d.arrow([d.anchor("users","b"),d.anchor("cl","t",0.48)],"Работают в кабинетах <i>[экраны]</i>",lp=(380,262),lw=200)
d.arrow([d.anchor("cl","r"),(615,480),(615,345),d.anchor("px","l")],"HTTPS 443, TLS 1.2/1.3 <i>[REST, JSON; Bearer-токен]</i>",lp=(612,260),lw=190)
d.arrow([d.anchor("px","r"),d.anchor("api","l")],"/api/* <i>[HTTP]</i>",lw=74)
d.arrow([d.anchor("api","b",0.5),d.anchor("db","t",0.5)],"SQL <i>[mai_app]</i>",lw=110)
d.arrow([d.anchor("wk","b",0.2),(1632,500),(1530,500),(1530,620),d.anchor("db","r",0.26)],"SQL: импорт, сверка",lp=(1581,500),lw=100)
d.arrow([d.anchor("wk","b",0.75),d.anchor("fs","t",0.75)],"import.log",lw=86)
d.arrow([d.anchor("mig","r"),d.anchor("db","l",0.43)],"DDL, сид",lw=70)
d.arrow([d.anchor("sq","r",0.3),(1110,967),(1110,740),d.anchor("db","l",0.78)],"SQL <i>[mai_admin]</i>",lp=(1110,850),lw=76)
d.arrow([d.anchor("adm","t",0.45),d.anchor("sq","b",0.5)],"bootstrap admin, import --file",lw=150)
d.arrow([d.anchor("adm","l",0.3),(655,1345),(655,400),(710,400)],"/api/v1/admin/* <i>[HTTPS 443, Bearer]</i>",lp=(655,1200),lw=120)
d.arrow([d.anchor("api","r",0.9),(1545,421),(1545,700),(1560,700)],"фото <i>[S3 API :9000]</i>",lp=(1545,560),lw=90)
d.arrow([d.anchor("wk","r",0.3),(2050,307)],"HTTPS 443, чтение",lp=(1985,290),lw=110)
d.arrow([d.anchor("api","t",0.85),(1456,212),(2020,212),(2020,655),d.anchor("mail","l")],"SMTP 587, STARTTLS <i>[сервер МАИ]</i>",lp=(2020,470),lw=120)
d.legend(1960,1520,[(C["person"],"человек",False),(C["container"],"контейнер C4 уровня 2",False),(INF,"сервис развёртывания",False),(C["ext"],"внешняя система",False),("#d9d9d9","после МВП 0",True)])
d.divs.append('<div style="position:absolute;left:40px;top:1520px;width:1880px;font-size:15px;line-height:1.45;color:#222;border:1px solid #bbb;border-radius:6px;padding:10px 14px;background:#fafafa;box-sizing:border-box"><b>Сети и порты.</b> Снаружи доступны только 443 и 80 у proxy. api :8080 и db :5432 — только сеть bs_internal (у разработчика db ещё на 127.0.0.1:5432). Исходящие: worker → public.mai.ru:443, api → почта МАИ :587. minio :9000 — только внутри. Секреты — файлы secrets/*.txt через docker secrets (/run/secrets), в репозиторий не попадают.<br><b>Внедрение в МАИ.</b> Тот же compose без mailpit на сервере МАИ, сертификат домена МАИ, реальная почта, администратор по SSH. Резервное копирование PostgreSQL и фото — на этапе эксплуатации; учебный стенд воспроизводится из миграций, seed и тестовых данных.</div>')
h=d.html(); i=h.index("<svg width=\"2400\""); h=h[:i]+"".join(NODES)+h[i:]
open(sys.argv[1] if len(sys.argv)>1 else "dep.html","w").write(h)
