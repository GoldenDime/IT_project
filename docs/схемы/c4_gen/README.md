# Генераторы схем C4 и «весь путь»

Python строит HTML+SVG, `shot.js` (Node, Playwright) снимает PNG и PDF.

- `p6/l1.py`, `p6/l2.py` — C4 контекст (03) и контейнеры (04).
- `p71/l3api.py`, `p71/l3wk.py` — C4 компоненты API-сервера (06) и фоновых задач (07).
- `p75/dep.py` — C4 развёртывание (10).
- `arch-path/d1.py` — «Архитектура: весь путь» (05), шаги 0–12 и составы в `common.py`; `arch-path/d2.py` — Solution, схема связей (12).

Запуск: `python3 p6/l1.py /abs/l1.html && node p6/shot.js /abs/l1.html out.png <W> <H> --scale 2`.
Для «весь путь»: `mkdir -p out && bash arch-path/run.sh d1 2` (PDF: добавить `--pdf out.pdf` в вызов shot.js).
