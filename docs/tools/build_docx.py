"""Build the GOST 7.32-2017 formatted DOCX of the explanatory note from its plain-text source.

Usage: python3 build_docx.py <source.md> <out.docx> [pages.json]
pages.json maps heading bookmark -> page number (from a LibreOffice pass); total page count under "__total__".
"""
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

SRC, OUT = sys.argv[1], sys.argv[2]
PAGES = json.load(open(sys.argv[3], encoding="utf-8")) if len(sys.argv) > 3 and sys.argv[3] != "-" else {}
import os
SUMMARY = os.environ.get("DOC_KIND") == "summary"

FONT = "Times New Roman"
SIZE = Pt(14)
INDENT = Cm(1.25)

H1_TITLES = {
    "Вербальное описание системы", "Анализ окружения и требования", "Концепция применения",
    "Облик и замысел системы, логическая архитектура", "Solution",
    "Программа и методика испытаний", "Планирование",
}
STRUCT = {
    "Реферат": "РЕФЕРАТ",
    "Термины домена": "ТЕРМИНЫ И ОПРЕДЕЛЕНИЯ",
    "Сокращения": "ПЕРЕЧЕНЬ СОКРАЩЕНИЙ И ОБОЗНАЧЕНИЙ",
    "Введение": "ВВЕДЕНИЕ",
    "Заключение": "ЗАКЛЮЧЕНИЕ",
    "Список использованных источников": "СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ",
}
SKIP = {"Термины и сокращения", "Приложения", "Список рисунков приведён в приложении А."}

doc = Document()

# ---------- styles and page ----------
st = doc.styles["Normal"]
st.font.name = FONT
st.font.size = SIZE
st.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
pf = st.paragraph_format
pf.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
pf.space_before = Pt(0)
pf.space_after = Pt(0)
pf.first_line_indent = INDENT
pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
pf.widow_control = True

for name in ("Heading 1", "Heading 2", "Heading 3"):
    h = doc.styles[name]
    h.font.name = FONT
    h.font.size = SIZE
    h.font.bold = True
    h.font.italic = False
    h.font.color.rgb = RGBColor(0, 0, 0)
    rpr = h.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    for a in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rfonts.set(qn(a), FONT)
    for a in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        if rfonts.get(qn(a)) is not None:
            del rfonts.attrib[qn(a)]
    p = h.paragraph_format
    p.first_line_indent = INDENT
    p.left_indent = Cm(0)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
    p.space_before = Pt(12)
    p.space_after = Pt(12)
    p.keep_with_next = True

for lvl in (1, 2, 3):
    try:
        t = doc.styles[f"TOC {lvl}"]
    except KeyError:
        from docx.enum.style import WD_STYLE_TYPE
        t = doc.styles.add_style(f"TOC {lvl}", WD_STYLE_TYPE.PARAGRAPH)
        t.base_style = doc.styles["Normal"]
    t.font.name = FONT
    t.font.size = SIZE
    tp = t.paragraph_format
    tp.first_line_indent = Cm(0)
    tp.left_indent = Cm(0.5 * (lvl - 1))
    tp.alignment = WD_ALIGN_PARAGRAPH.LEFT
    tp.line_spacing_rule = WD_LINE_SPACING.SINGLE
    tp.space_after = Pt(4)

sec = doc.sections[0]
sec.page_height, sec.page_width = Cm(29.7), Cm(21.0)
sec.left_margin, sec.right_margin = Cm(3.0), Cm(1.5)
sec.top_margin, sec.bottom_margin = Cm(2.0), Cm(2.0)
sec.footer_distance = Cm(1.0)
sec.different_first_page_header_footer = True


def add_field(par, instr, cached=""):
    r = par.add_run()
    b = OxmlElement("w:fldChar"); b.set(qn("w:fldCharType"), "begin"); r._r.append(b)
    r2 = par.add_run()
    it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = instr; r2._r.append(it)
    r3 = par.add_run()
    s = OxmlElement("w:fldChar"); s.set(qn("w:fldCharType"), "separate"); r3._r.append(s)
    r4 = par.add_run(cached)
    r5 = par.add_run()
    e = OxmlElement("w:fldChar"); e.set(qn("w:fldCharType"), "end"); r5._r.append(e)
    return r4


fp = sec.footer.paragraphs[0]
fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
fp.paragraph_format.first_line_indent = Cm(0)
add_field(fp, "PAGE", "2")


# ---------- helpers ----------
def para(text="", style=None, bold=False, align=None, indent=None, page_break=False, keep=False, size=None, mono=False, spacing=None):
    p = doc.add_paragraph(style=style)
    if text:
        r = p.add_run(text)
        r.bold = bold
        if size:
            r.font.size = size
        if mono:
            r.font.name = "Courier New"
            r._r.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "Courier New")
    f = p.paragraph_format
    if align is not None:
        f.alignment = align
    if indent is not None:
        f.first_line_indent = indent
    if page_break:
        f.page_break_before = True
    if keep:
        f.keep_with_next = True
    if spacing is not None:
        f.line_spacing_rule = spacing
    return p


bm_id = [0]
toc = []  # (level, text, bookmark)


def bookmark(p, name):
    bm_id[0] += 1
    s = OxmlElement("w:bookmarkStart"); s.set(qn("w:id"), str(bm_id[0])); s.set(qn("w:name"), name)
    e = OxmlElement("w:bookmarkEnd"); e.set(qn("w:id"), str(bm_id[0]))
    p._p.insert(1 if p._p.pPr is not None else 0, s)
    p._p.append(e)


def heading(text, level, struct=False, page_break=False, sub=None):
    p = doc.add_paragraph(style=f"Heading {level}")
    p.add_run(text)
    f = p.paragraph_format
    if struct:
        f.alignment = WD_ALIGN_PARAGRAPH.CENTER
        f.first_line_indent = Cm(0)
    if page_break:
        f.page_break_before = True
        f.space_before = Pt(0)
    name = f"_Toc{len(toc) + 1:04d}"
    bookmark(p, name)
    toc.append((level, text if not sub else f"{text} {sub}", name))
    return p


# ---------- title page ----------
def tl(text, bold=False, align=WD_ALIGN_PARAGRAPH.CENTER, before=0, size=None):
    p = para(text, bold=bold, align=align, indent=Cm(0), size=size)
    p.paragraph_format.space_before = Pt(before)
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
    return p

tl("Министерство науки и высшего образования Российской Федерации")
tl("Федеральное государственное бюджетное образовательное учреждение высшего образования")
tl("«МОСКОВСКИЙ АВИАЦИОННЫЙ ИНСТИТУТ")
tl("(национальный исследовательский университет)»")
tl("(МАИ)")
tl("ТЕЗИСЫ К ЗАЩИТЕ ПРОЕКТА" if SUMMARY else "ПОЯСНИТЕЛЬНАЯ ЗАПИСКА", bold=True, before=150)
tl("краткое изложение пояснительной записки" if SUMMARY else "к эскизному и техническому проекту", before=6)
tl("БАЛЬНАЯ СИСТЕМА МОТИВАЦИИ СТУДЕНТОВ", bold=True, before=24)
tl("по дисциплинам «IT проекты» и «Базы данных»", before=6)
for i, line in enumerate(["Руководитель ____________________ [ФИО]",
                          "Исполнители ____________________ Д. Александров",
                          "____________________ Р. Ковалёв",
                          "____________________ А. Мизинцев",
                          "____________________ Г. Демидов"]):
    p = tl(line, align=WD_ALIGN_PARAGRAPH.RIGHT, before=120 if i == 0 else 10)
tl("Москва 2026", before=110)

# ---------- read source ----------
L = open(SRC, encoding="utf-8").read().split("\n")
L = L[1:]  # drop title line

def kind(l):
    if not l.strip():
        return ("blank", 0, "")
    m = re.match(r"^( *)(.*)$", l)
    ind, rest = len(m.group(1)), m.group(2)
    if rest.startswith("• "):
        return ("bul", 1 if ind <= 4 else 2, rest[2:])
    if rest.startswith("◦ ") or rest.startswith("▪ "):
        return ("bul", 2 if ind <= 8 else 3, rest[2:])
    mn = re.match(r"^(\d+)\. (.*)$", rest)
    if mn and ind >= 4:
        return ("num", 1 if ind <= 4 else 2, mn.group(2))
    if ind >= 6:
        return ("code", 0, l[8:] if l.startswith(" " * 8) else l.strip())
    if ind == 4:
        return ("para", 0, rest)
    return ("text", 0, rest)

K = [kind(l) for l in L]
out = []  # intermediate blocks: dicts


def is_subhead(i, text):
    nxt = next((k for k in K[i + 1:] if k[0] != "blank"), None)
    if nxt is None or len(text) > 100:
        return False
    if text.startswith(("Рисунок", "Рисунки")):
        return False
    if re.match(r"^\d+\. ", text):
        return True
    if not re.search(r"[.:;,!?»)]$", text):
        return True
    if len(text) < 60 and text.endswith(".") and ". " not in text and nxt[0] in ("bul", "num"):
        return True
    return False


i = 0
in_sources = False
while i < len(L):
    t, lvl, text = K[i]
    if t == "blank":
        i += 1; continue
    if t == "text":
        s = text.strip()
        image = re.fullmatch(r"!\[([^\]]*)\]\(([^)]+)\)", s)
        if image:
            out.append({"t": "image", "path": unquote(image.group(2).strip("<>"))})
            i += 1; continue
        if s in SKIP:
            i += 1; continue
        if s in STRUCT:
            out.append({"t": "struct", "text": STRUCT[s]})
            in_sources = s == "Список использованных источников"
            i += 1; continue
        if s.startswith("Приложение А."):
            out.append({"t": "appendix", "letter": "А", "title": s.split(".", 1)[1].strip()})
            in_sources = False
            i += 1; continue
        m1 = re.match(r"^(\d+)\. (.+)$", s)
        if m1 and (m1.group(2) in H1_TITLES or (SUMMARY and len(s) < 100)):
            out.append({"t": "h", "lvl": 1, "text": f"{m1.group(1)} {m1.group(2)}"}); i += 1; continue
        m3 = re.match(r"^(\d+\.\d+\.\d+[а-я]?)\. (.+)$", s)
        if m3 and len(s) < 140:
            out.append({"t": "h", "lvl": 3, "text": f"{m3.group(1)} {m3.group(2)}"}); i += 1; continue
        m2 = re.match(r"^(\d+\.\d+)\. (.+)$", s)
        if m2 and len(s) < 140:
            out.append({"t": "h", "lvl": 2, "text": f"{m2.group(1)} {m2.group(2)}"}); i += 1; continue
        if in_sources and re.match(r"^\d+\. ", s):
            out.append({"t": "src", "text": s}); i += 1; continue
        if s.startswith(("Рисунок ", "Рисунки ")):
            out.append({"t": "caption", "text": s}); i += 1; continue
        if is_subhead(i, s):
            out.append({"t": "sub", "text": s}); i += 1; continue
        out.append({"t": "p", "text": s}); i += 1; continue
    if t == "para":
        out.append({"t": "p", "text": text}); i += 1; continue
    if t == "code":
        out.append({"t": "code", "text": text}); i += 1; continue
    # list group: collect consecutive list lines (bul/num of any level), allowing no blanks
    grp = []
    while i < len(L) and K[i][0] in ("bul", "num"):
        grp.append(K[i]); i += 1
    out.append({"t": "list", "items": grp})


# ---------- list simplification (fewer bullets) ----------
def strip_end(s):
    return re.sub(r"[;,.]\s*$", "", s.strip())


def mergeable(items):
    if any(k[1] != 1 for k in items):
        return False
    if len(items) > 10:
        return False
    for k in items:
        s = k[2]
        if len(s) > 160 or s.startswith("☐") or ";" in strip_end(s):
            return False
    return True


blocks = []
for b in out:
    if b["t"] != "list":
        blocks.append(b); continue
    items = b["items"]
    if items[0][0] == "bul" and all(k[0] == "bul" for k in items) and mergeable(items):
        texts = [k[2].strip() for k in items]
        prev = blocks[-1] if blocks else None
        if prev and prev["t"] in ("p", "sub") and prev["text"].rstrip().endswith(":"):
            joined = "; ".join(strip_end(x) for x in texts) + "."
            if prev["t"] == "sub":
                prev["tail"] = joined
            else:
                prev["text"] = prev["text"].rstrip() + " " + joined
            continue
        sentences = all(x[:1].isupper() and x.endswith(".") for x in texts)
        if sentences:
            blocks.append({"t": "p", "text": " ".join(texts)})
        else:
            j = "; ".join(strip_end(x) for x in texts) + "."
            blocks.append({"t": "p", "text": j[:1].upper() + j[1:]})
        continue
    blocks.append(b)

# ---------- reorder: Реферат first, then Содержание, then the rest ----------
ref_start = next((k for k, b in enumerate(blocks) if b["t"] == "struct" and b["text"] == "РЕФЕРАТ"), None)
if ref_start is None:
    referat, rest = [], blocks
else:
    ref_end = next(k for k, b in enumerate(blocks) if k > ref_start and b["t"] in ("struct", "h"))
    referat = blocks[ref_start:ref_end]
    rest = blocks[:ref_start] + blocks[ref_end:]

total = PAGES.get("__total__")
for b in referat:
    if b["t"] == "p" and "___ с." in b["text"] and total:
        b["text"] = b["text"].replace("___ с.", f"{total} с.")
    if b["t"] == "p" and b["text"].startswith("Пояснительная записка:"):
        b["first"] = True

LETTERS = "абвгдежиклмнпрстуфхцшщэюя"


def render(b):
    t = b["t"]
    if "text" in b and t != "code":
        b["text"] = b["text"].replace(" - ", " — ")
    if t == "struct":
        heading(b["text"], 1, struct=True, page_break=True)
    elif t == "appendix":
        p = heading(f"ПРИЛОЖЕНИЕ {b['letter']}", 1, struct=True, page_break=True, sub=f"{b['title']}")
        p.paragraph_format.space_after = Pt(0)
        q = para("(справочное)", align=WD_ALIGN_PARAGRAPH.CENTER, indent=Cm(0), keep=True)
        q2 = para(b["title"], bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, indent=Cm(0), keep=True)
        q2.paragraph_format.space_after = Pt(12)
    elif t == "h":
        heading(b["text"], b["lvl"], page_break=b["lvl"] == 1)
    elif t == "sub":
        p = doc.add_paragraph()
        r = p.add_run(b["text"].rstrip(":") if b.get("tail") else b["text"])
        r.bold = True
        if b.get("tail"):
            p.add_run(": " + b["tail"])
        else:
            p.paragraph_format.keep_with_next = True
        p.paragraph_format.space_before = Pt(6)
    elif t == "p":
        p = para(b["text"])
        if b["text"].isupper():
            p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
        if b.get("first"):
            p.paragraph_format.space_after = Pt(0)
    elif t == "image":
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.keep_with_next = True
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(0)
        p.add_run().add_picture(str(Path(SRC).parent / b["path"]), width=Cm(16.5))
    elif t == "caption":
        p = para(b["text"], align=WD_ALIGN_PARAGRAPH.CENTER, indent=Cm(0))
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(6)
    elif t == "code":
        p = para(b["text"], mono=True, size=Pt(10), indent=Cm(0), spacing=WD_LINE_SPACING.SINGLE)
        p.paragraph_format.left_indent = INDENT
        p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    elif t == "src":
        para(b["text"])
    elif t == "list":
        cnt = {1: 0, 2: 0, 3: 0}
        top = [k for k in b["items"] if k[1] == 1 and k[0] == "bul"]
        prose = bool(top) and all(x[2].strip()[:1].isupper() and x[2].strip().endswith(".") for x in top)
        for k in b["items"]:
            if prose and k[1] == 1 and k[0] == "bul":
                para(k[2].strip())
                cnt[2] = cnt[3] = 0
                continue
            kk, lvl, text = k
            for deeper in range(lvl + 1, 4):
                cnt[deeper] = 0
            cnt[lvl] += 1
            if kk == "num":
                mark = f"{cnt[lvl]})"
            elif lvl == 1:
                mark = "–"
            elif lvl == 2:
                mark = f"{LETTERS[(cnt[lvl] - 1) % len(LETTERS)]})"
            else:
                mark = "–"
            p = para(f"{mark} {text.strip()}")
            p.paragraph_format.first_line_indent = INDENT
            p.paragraph_format.left_indent = Cm(0.75 * (lvl - 1))


for b in referat:
    render(b)

# ---------- table of contents ----------
toc_par_heading = para("СОДЕРЖАНИЕ", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, indent=Cm(0), page_break=True)
toc_par_heading.paragraph_format.space_after = Pt(12)
toc_anchor = doc.add_paragraph()  # placeholder; TOC entries inserted after rendering the body

body_start = len(doc.paragraphs)
for b in rest:
    render(b)

# build TOC entries and move them right after the anchor
usable = sec.page_width - sec.left_margin - sec.right_margin
entries = []
first = True
for lvl, text, name in toc:
    if name == toc[0][2] and text == "РЕФЕРАТ":
        pass
    p = doc.add_paragraph(style=f"TOC {lvl}")
    p.paragraph_format.tab_stops.add_tab_stop(usable, WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
    if first:
        rb = p.add_run()
        b_ = OxmlElement("w:fldChar"); b_.set(qn("w:fldCharType"), "begin"); rb._r.append(b_)
        ri = p.add_run()
        it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = ' TOC \\o "1-3" \\h \\z \\u '; ri._r.append(it)
        rs = p.add_run()
        s_ = OxmlElement("w:fldChar"); s_.set(qn("w:fldCharType"), "separate"); rs._r.append(s_)
        first = False
    hl = OxmlElement("w:hyperlink"); hl.set(qn("w:anchor"), name); hl.set(qn("w:history"), "1")
    for piece in (text, "\t"):
        r = OxmlElement("w:r")
        rpr = OxmlElement("w:rPr")
        rf = OxmlElement("w:rFonts")
        for a in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
            rf.set(qn(a), FONT)
        rpr.append(rf)
        r.append(rpr)
        if piece == "\t":
            r.append(OxmlElement("w:tab"))
        else:
            tt = OxmlElement("w:t"); tt.set(qn("xml:space"), "preserve"); tt.text = piece; r.append(tt)
        hl.append(r)
    # page reference field inside the hyperlink
    def fld(parent, typ=None, instr=None, txt=None):
        r = OxmlElement("w:r")
        if typ:
            f = OxmlElement("w:fldChar"); f.set(qn("w:fldCharType"), typ); r.append(f)
        if instr:
            it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = instr; r.append(it)
        if txt is not None:
            tt = OxmlElement("w:t"); tt.text = txt; r.append(tt)
        parent.append(r)
    fld(hl, "begin"); fld(hl, instr=f" PAGEREF {name} \\h "); fld(hl, "separate")
    fld(hl, txt=str(PAGES.get(name, "0000"))); fld(hl, "end")
    p._p.append(hl)
    entries.append(p)
re_ = OxmlElement("w:r"); e_ = OxmlElement("w:fldChar"); e_.set(qn("w:fldCharType"), "end"); re_.append(e_)
entries[-1]._p.append(re_)

anchor = toc_anchor._p
for p in entries:
    anchor.addprevious(p._p)
anchor.getparent().remove(anchor)

doc.core_properties.title = "Пояснительная записка. Балльная система мотивации студентов"
doc.core_properties.author = "Команда проекта"
doc.save(OUT)
json.dump([name for _, _, name in toc], open(OUT + ".toc.json", "w"), ensure_ascii=False)
json.dump([[lvl, text, name] for lvl, text, name in toc], open(OUT + ".toc.json", "w", encoding="utf-8"), ensure_ascii=False)
print("ok", len(toc), "toc entries,", len(doc.paragraphs), "paragraphs")
