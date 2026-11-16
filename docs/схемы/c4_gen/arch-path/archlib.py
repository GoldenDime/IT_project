#!/usr/bin/env python3
"""archlib: a small layout library for C4-style "whole path" diagrams.

A diagram is an HTML page with absolutely positioned blocks plus SVG layers for
shapes and arrows. Every coordinate is explicit, so the picture is deterministic;
text fitting and overlaps are verified in the browser by shot.js (--check).

Layers, bottom to top: zones, shapes (svg), blocks, arrows (svg), labels/badges.
"""
import math
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ICON_DIR = os.environ.get('ARCH_ICONS', os.path.join(HERE, 'icons'))

# Functional subsystems (ФД): key -> (name, colour). A step badge takes the colour
# of the subsystem that owns the step.
SUB = {
    'acc': ('Учётные записи', '#6D3FD6'),
    'sch': ('Расписание', '#0E7490'),
    'att': ('Посещаемость', '#2B8A3E'),
    'pts': ('Баллы', '#D9480F'),
    'shop': ('Магазин', '#C2255C'),
    'ops': ('Сопровождение', '#4B5563'),
}
STEP_SUB = {0: 'ops', 1: 'sch', 2: 'acc', 3: 'acc', 4: 'acc', 5: 'att', 6: 'att',
            7: 'pts', 8: 'shop', 9: 'shop', 10: 'shop', 11: 'shop', 12: 'ops'}

INK = '#0F1B2D'
ARROW = '#33435A'
ARROW_SOFT = '#7C8A9E'

_icon_cache = {}


def icon(name, size=24, stroke=2.0, color='currentColor', cls=''):
    """Inline a lucide icon (ISC licence) as an <svg> element."""
    if name not in _icon_cache:
        with open(os.path.join(ICON_DIR, name + '.svg'), encoding='utf-8') as fh:
            raw = fh.read()
        inner = re.search(r'<svg[^>]*>(.*)</svg>', raw, re.S).group(1)
        _icon_cache[name] = re.sub(r'\s+', ' ', inner).strip()
    return (f'<svg class="ic {cls}" xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
            f'viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="{stroke}" '
            f'stroke-linecap="round" stroke-linejoin="round">{_icon_cache[name]}</svg>')


def badge(n, size=None, cls=''):
    """Step badge: a circle with the step number, coloured by subsystem."""
    sub = STEP_SUB[n]
    st = f' style="width:{size}px;height:{size}px;font-size:{size * 0.52:.1f}px"' if size else ''
    return f'<span class="bd {cls}" data-sub="{sub}"{st}>{n}</span>'


def badges(steps, size=None):
    return '<span class="bds">' + ''.join(badge(n, size) for n in steps) + '</span>'


class Box:
    """Axis-aligned rectangle with edge anchors."""

    def __init__(self, x, y, w, h, id=None, kind='box'):
        self.x, self.y, self.w, self.h, self.id, self.kind = x, y, w, h, id, kind

    @property
    def x2(self):
        return self.x + self.w

    @property
    def y2(self):
        return self.y + self.h

    @property
    def cx(self):
        return self.x + self.w / 2

    @property
    def cy(self):
        return self.y + self.h / 2

    def L(self, f=.5, d=0):
        return (self.x - d, self.y + self.h * f)

    def R(self, f=.5, d=0):
        return (self.x2 + d, self.y + self.h * f)

    def T(self, f=.5, d=0):
        return (self.x + self.w * f, self.y - d)

    def B(self, f=.5, d=0):
        return (self.x + self.w * f, self.y2 + d)

    def Tx(self, x):
        return (x, self.y)

    def Bx(self, x):
        return (x, self.y2)

    def Ly(self, y):
        return (self.x, y)

    def Ry(self, y):
        return (self.x2, y)


class Cyl(Box):
    """Cylinder (data store). Top and bottom edges are elliptical arcs."""

    def __init__(self, x, y, w, h, ry, id=None):
        super().__init__(x, y, w, h, id, 'cyl')
        self.ry = ry

    def _dy(self, x):
        t = (x - self.cx) / (self.w / 2)
        t = max(-1.0, min(1.0, t))
        return self.ry * math.sqrt(1 - t * t)

    def Tx(self, x):
        return (x, self.y + self.ry - self._dy(x))

    def Bx(self, x):
        return (x, self.y2 - self.ry + self._dy(x))

    def T(self, f=.5, d=0):
        px = self.x + self.w * f
        return (px, self.Tx(px)[1] - d)

    def B(self, f=.5, d=0):
        px = self.x + self.w * f
        return (px, self.Bx(px)[1] + d)


def stack(x, y, w, heights, gap):
    """Vertical stack of rectangles: returns [(x, y, w, h), ...]."""
    out = []
    cy = y
    for h in heights:
        out.append((x, cy, w, h))
        cy += h + gap
    return out


def row(x, y, widths, h, gap):
    out = []
    cx = x
    for w in widths:
        out.append((cx, y, w, h))
        cx += w + gap
    return out


def _fmt(v):
    return f'{v:.1f}'.rstrip('0').rstrip('.')


def rounded_path(pts, r=16):
    """SVG path through pts with rounded corners."""
    d = f'M{_fmt(pts[0][0])},{_fmt(pts[0][1])}'
    for i in range(1, len(pts) - 1):
        p0, p1, p2 = pts[i - 1], pts[i], pts[i + 1]
        d1 = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        d2 = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
        rr = min(r, d1 / 2, d2 / 2)
        a = (p1[0] + (p0[0] - p1[0]) * rr / d1, p1[1] + (p0[1] - p1[1]) * rr / d1)
        b = (p1[0] + (p2[0] - p1[0]) * rr / d2, p1[1] + (p2[1] - p1[1]) * rr / d2)
        d += f' L{_fmt(a[0])},{_fmt(a[1])} Q{_fmt(p1[0])},{_fmt(p1[1])} {_fmt(b[0])},{_fmt(b[1])}'
    d += f' L{_fmt(pts[-1][0])},{_fmt(pts[-1][1])}'
    return d


def _head(tip, frm, length=15, width=12):
    """Arrowhead polygon at `tip`, pointing away from `frm`. Returns (svg points, line end)."""
    dx, dy = tip[0] - frm[0], tip[1] - frm[1]
    n = math.hypot(dx, dy) or 1.0
    ux, uy = dx / n, dy / n
    px, py = -uy, ux
    base = (tip[0] - ux * length, tip[1] - uy * length)
    notch = (tip[0] - ux * length * 0.72, tip[1] - uy * length * 0.72)
    p = [tip,
         (base[0] + px * width / 2, base[1] + py * width / 2),
         notch,
         (base[0] - px * width / 2, base[1] - py * width / 2)]
    return ' '.join(f'{_fmt(a)},{_fmt(b)}' for a, b in p), notch


CSS = r'''
*{box-sizing:border-box}
html,body{margin:0;padding:0}
body{position:relative;background:#fff;color:#0F1B2D;font-family:'Inter','DejaVu Sans',sans-serif;
  -webkit-font-smoothing:antialiased;text-rendering:geometricPrecision;font-feature-settings:"cv11","calt"}
.layer{position:absolute;left:0;top:0}
svg.layer{overflow:visible;pointer-events:none}
.ic{display:block;flex:none}
.mono{font-family:'JetBrains Mono','DejaVu Sans Mono',monospace;font-feature-settings:"calt" 0}

/* header */
.title{position:absolute;font-family:'Inter Display','Inter',sans-serif;font-weight:800;letter-spacing:-.015em;color:#0B1F3A;white-space:nowrap}
.subtitle{position:absolute;color:#44546A;white-space:nowrap}
.subtitle b{color:#0F1B2D;font-weight:650}
.stamp{position:absolute;color:#6B7A90;white-space:nowrap}

/* zones */
.zone{position:absolute;border:2px dashed #A3B1C4;border-radius:26px;background:#F4F7FB}
.zone.sys{background:#F2F6FC;border-color:#8EA3BF}
.zone.soft{background:#FAFBFD;border:1.6px dashed #B9C4D3}
.zone.node{background:#F7F9FC;border:2px solid #C3CEDD}
.zone.net{background:#EEF3FA;border:2px dashed #9DB0C8}
.zone.plain{background:transparent;border:none}
.zt{position:absolute;display:flex;align-items:center;gap:9px;color:#51627A;font-weight:650;letter-spacing:.07em;text-transform:uppercase;white-space:nowrap}
.zt .zs{font-weight:500;letter-spacing:0;text-transform:none;color:#6B7A90}
.zt.strong{color:#274668}

/* person (C4: head + body) */
.person{position:absolute}
.person .pbody{position:absolute;left:0;right:0;bottom:0;border-radius:20px;background:#0B3D75;color:#fff;
  display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;
  box-shadow:0 12px 22px -14px rgba(11,31,58,.55)}
.person .phead{position:absolute;left:50%;top:0;border-radius:50%;background:#0B3D75;color:#fff;
  display:grid;place-items:center;box-shadow:0 0 0 4px #fff}
.person .nm{font-weight:700;line-height:1.15}
.person .ds{opacity:.9;line-height:1.25;margin-top:4px}
.person.grey .pbody,.person.grey .phead{background:#5E6B7D}

/* containers */
.ct{position:absolute;border-radius:20px;background:#2C6FBB;color:#fff;box-shadow:0 14px 26px -16px rgba(11,31,58,.5)}
.ct.ext{background:#6B7686}
.ct.svc{background:#fff;border:2.4px solid #2C6FBB;box-shadow:0 12px 22px -18px rgba(11,31,58,.5)}
.ct.future{background:#fff;color:#51627A;border:2px dashed #9AA8BA;box-shadow:none}
.hd.dark{color:#3D4E66}
.hd.dark .ico{background:#EEF2F7;color:#51627A}
.hd.svc{color:#12345C}
.hd.svc .ico{background:#E3EDFA;color:#1F5FA8}
.hd.svc .sv{background:#E3EDFA;color:#1F5FA8}
.hd.svc .tp{color:#44546A;opacity:1}
code{font-family:'JetBrains Mono','DejaVu Sans Mono',monospace;font-size:.9em;font-feature-settings:"calt" 0;letter-spacing:-.01em}
.hd{position:absolute;display:flex;align-items:center;gap:14px;color:#fff}
.ico{flex:none;border-radius:13px;background:rgba(255,255,255,.17);display:grid;place-items:center;color:#fff}
.hd .nm{font-weight:700;line-height:1.14;letter-spacing:-.005em}
.hd .tp{opacity:.9;line-height:1.25;margin-top:3px}
.hd .sv{font-family:'JetBrains Mono',monospace;font-weight:700;background:rgba(255,255,255,.2);border-radius:7px;padding:1px 8px;margin-right:8px;letter-spacing:0}
.cdesc{position:absolute;line-height:1.3;color:#fff}
.cdesc.dark{color:#33435A}

/* chips (parts inside a container) */
.chip{position:absolute;background:#fff;color:#0F1B2D;border-radius:13px;display:flex;flex-direction:column;justify-content:center;
  box-shadow:0 1px 0 rgba(11,31,58,.08)}
.chip .crow{display:flex;align-items:center;justify-content:space-between;gap:10px}
.chip .ctt{font-weight:650;line-height:1.18;letter-spacing:-.003em}
.chip .csub{color:#44546A;line-height:1.28;margin-top:3px}
.chip.tint{background:#E7F0FB}
.chip.ghost{background:rgba(255,255,255,.14);color:#fff;box-shadow:none}
.chip.ghost .csub{color:rgba(255,255,255,.92)}
.chip.line{background:#fff;border:1.5px solid #C9D4E3;box-shadow:none}

/* step badges */
.bd{display:inline-grid;place-items:center;flex:none;width:28px;height:28px;border-radius:50%;color:#fff;font-weight:750;
  font-size:14.5px;line-height:1;font-variant-numeric:tabular-nums;letter-spacing:-.02em;box-shadow:0 0 0 2px #fff}
.bds{display:inline-flex;gap:5px;flex:none;align-items:center}
.bd[data-sub=acc]{background:#6D3FD6}.bd[data-sub=sch]{background:#0E7490}.bd[data-sub=att]{background:#2B8A3E}
.bd[data-sub=pts]{background:#D9480F}.bd[data-sub=shop]{background:#C2255C}.bd[data-sub=ops]{background:#4B5563}

/* arrow labels */
.lb{position:absolute;transform:translate(-50%,-50%);background:#fff;border:1px solid #D3DBE6;border-radius:10px;
  color:#1B2A40;text-align:center;white-space:nowrap;line-height:1.26;box-shadow:0 2px 6px -3px rgba(11,31,58,.25)}
.lb .p{color:#66768C}
.lb .bds{vertical-align:middle;margin-left:7px}
.lb.bare{background:rgba(255,255,255,.94);border:none;box-shadow:none}
.note{position:absolute;color:#44546A;line-height:1.32}
.note b{color:#0F1B2D;font-weight:650}
'''


class Diagram:
    def __init__(self, w, h, base=16):
        self.w, self.h, self.base = w, h, base
        self.under, self.shapes, self.blocks, self.arrows, self.over = [], [], [], [], []
        self.base_svg = []   # svg drawn below everything (system boundary, node frames)
        self.boxes = []      # Box objects that arrows must not cross
        self.paths = []      # (pts, tag) for the python-side crossing check
        self.extra_css = ''

    # ---------- registration ----------
    def reg(self, box):
        self.boxes.append(box)
        return box

    # ---------- text ----------
    def text(self, x, y, html, cls='note', size=None, w=None, style=''):
        st = f'left:{x}px;top:{y}px;'
        if size:
            st += f'font-size:{size}px;'
        if w:
            st += f'width:{w}px;'
        self.over.append(f'<div class="{cls}" style="{st}{style}">{html}</div>')

    # ---------- zones ----------
    def zone(self, x, y, w, h, title=None, sub=None, cls='', ico=None, tsize=15, tpos='tl', tdx=22, tdy=14):
        self.under.append(f'<div class="zone {cls}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px"></div>')
        if title:
            ic = icon(ico, int(tsize * 1.25), 2.1) if ico else ''
            sb = f'<span class="zs">{sub}</span>' if sub else ''
            if tpos == 'tl':
                pos = f'left:{x + tdx}px;top:{y + tdy}px;'
            elif tpos == 'tr':
                pos = f'right:{self.w - (x + w) + tdx}px;top:{y + tdy}px;'
            elif tpos == 'bl':
                pos = f'left:{x + tdx}px;top:{y + h - tdy - tsize * 1.4}px;'
            else:
                pos = f'right:{self.w - (x + w) + tdx}px;top:{y + h - tdy - tsize * 1.4}px;'
            self.under.append(f'<div class="zt {cls}" style="{pos}font-size:{tsize}px">{ic}<span>{title}</span>{sb}</div>')
        return Box(x, y, w, h, None, 'zone')

    # ---------- people ----------
    def person(self, id, x, y, w, h, name, desc, ico, tone='', head=48, nm=20, ds=15, over=18):
        """C4 person. (x, y, w, h) is the whole shape; the head overlaps the body by `over` px."""
        body_top = head - over
        self.blocks.append(
            f'<div class="person {tone}" data-id="{id}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px">'
            f'<div class="pbody" data-fit="{id}" style="top:{body_top}px;padding:{over + 4}px 12px 9px">'
            f'<div class="nm" style="font-size:{nm}px">{name}</div><div class="ds" style="font-size:{ds}px">{desc}</div></div>'
            f'<div class="phead" style="width:{head}px;height:{head}px;margin-left:{-head / 2}px">{icon(ico, int(head * .5), 2)}</div></div>')
        return self.reg(Box(x, y + body_top, w, h - body_top, id, 'person'))

    # ---------- containers ----------
    def _hd(self, x, y, w, hd, name, tech, ico, nm, tp, svc=None, icosz=46, pad=20):
        ic = f'<div class="ico" style="width:{icosz}px;height:{icosz}px">{icon(ico, int(icosz * .56), 2)}</div>' if ico else ''
        sv = f'<span class="sv" style="font-size:{tp}px">{svc}</span>' if svc else ''
        tpx = f'<div class="tp" style="font-size:{tp}px">{sv}{tech}</div>' if (tech or svc) else ''
        return (f'<div class="hd" style="left:{x + pad}px;top:{y}px;width:{w - 2 * pad}px;height:{hd}px">{ic}'
                f'<div><div class="nm" style="font-size:{nm}px">{name}</div>{tpx}</div></div>')

    def container(self, id, x, y, w, h, name, tech, ico=None, kind='', hd=84, nm=23, tp=15, svc=None,
                  desc=None, dsz=15.5, icosz=46, pad=20):
        self.blocks.append(f'<div class="ct {kind}" data-id="{id}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px"></div>')
        self.blocks.append(self._hd(x, y, w, hd, name, tech, ico, nm, tp, svc, icosz, pad).replace(
            '<div class="hd"', f'<div class="hd{" dark" if kind == "future" else (" svc" if kind == "svc" else "")}" data-fit="{id}-hd"'))
        if desc:
            dark = ' dark' if kind == 'future' else ''
            self.blocks.append(f'<div class="cdesc{dark}" data-fit="{id}-ds" style="left:{x + pad}px;top:{y + hd - 4}px;'
                               f'width:{w - 2 * pad}px;height:{h - hd - 8}px;font-size:{dsz}px">{desc}</div>')
        return self.reg(Box(x, y, w, h, id, 'ct'))

    def cylinder(self, id, x, y, w, h, name, tech, ico='database', ry=24, hd=78, nm=23, tp=15, fill='#2C6FBB',
                 top='#4C8AD0', icosz=46, pad=24):
        rx = w / 2
        self.shapes.append(
            f'<g filter="url(#sh)"><path d="M{x},{y + ry} A{rx},{ry} 0 0 1 {x + w},{y + ry} L{x + w},{y + h - ry} '
            f'A{rx},{ry} 0 0 1 {x},{y + h - ry} Z" fill="{fill}"/></g>'
            f'<ellipse cx="{x + rx}" cy="{y + ry}" rx="{rx}" ry="{ry}" fill="{top}"/>'
            f'<path d="M{x},{y + ry} A{rx},{ry} 0 0 0 {x + w},{y + ry}" fill="none" stroke="rgba(255,255,255,.55)" stroke-width="1.6"/>')
        self.blocks.append(self._hd(x, y + 2 * ry, w, hd, name, tech, ico, nm, tp, None, icosz, pad).replace(
            '<div class="hd"', f'<div class="hd cylhd" data-fit="{id}-hd"'))
        return self.reg(Cyl(x, y, w, h, ry, id))

    def chip(self, id, x, y, w, h, title, sub=None, steps=(), cls='', tt=17.5, st=15, pad='8px 14px', bsize=None):
        b = badges(steps, bsize) if steps else ''
        sb = f'<div class="csub" style="font-size:{st}px">{sub}</div>' if sub else ''
        self.blocks.append(
            f'<div class="chip {cls}" data-id="{id}" data-fit="{id}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;padding:{pad}">'
            f'<div class="crow"><div class="ctt" style="font-size:{tt}px">{title}</div>{b}</div>{sb}</div>')
        return Box(x, y, w, h, id, 'chip')

    def html(self, x, y, w, h, inner, cls='', fit=None, layer='blocks', style=''):
        f = f' data-fit="{fit}"' if fit else ''
        getattr(self, layer).append(
            f'<div class="{cls}"{f} style="position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{h}px;{style}">{inner}</div>')
        return Box(x, y, w, h, fit, 'html')

    # ---------- arrows ----------
    def arrow(self, pts, dashed=False, color=ARROW, width=2.6, head=True, tail=False, r=16, tag=None, hl=15, hw=12):
        pts = [(float(a), float(b)) for a, b in pts]
        self.paths.append((pts, tag))
        line = list(pts)
        extra = ''
        if head:
            poly, end = _head(pts[-1], pts[-2], hl, hw)
            line[-1] = end
            extra += f'<polygon points="{poly}" fill="{color}"/>'
        if tail:
            poly, end = _head(pts[0], pts[1], hl, hw)
            line[0] = end
            extra += f'<polygon points="{poly}" fill="{color}"/>'
        dash = ' stroke-dasharray="9 7"' if dashed else ''
        self.arrows.append(
            f'<path d="{rounded_path(line, r)}" fill="none" stroke="{color}" stroke-width="{width}" '
            f'stroke-linecap="round" stroke-linejoin="round"{dash}/>{extra}')

    def label(self, cx, cy, text, steps=(), size=15.5, cls='', pad='3px 10px', bsize=None, anchor='c'):
        b = badges(steps, bsize) if steps else ''
        tr = {'c': 'translate(-50%,-50%)', 'l': 'translate(0,-50%)', 'r': 'translate(-100%,-50%)'}[anchor]
        self.over.append(f'<div class="lb {cls}" style="left:{cx}px;top:{cy}px;font-size:{size}px;padding:{pad};transform:{tr}">{text}{b}</div>')

    def badge_row(self, x, y, steps, size=None, anchor='l'):
        tr = {'c': 'translate(-50%,-50%)', 'l': 'translate(0,-50%)', 'r': 'translate(-100%,-50%)'}[anchor]
        self.over.append(f'<div class="bdrow" style="position:absolute;left:{x}px;top:{y}px;transform:{tr};line-height:0">{badges(steps, size)}</div>')

    # ---------- checks ----------
    def check_paths(self):
        """Report arrow segments that pass through a registered box they do not start or end at."""
        issues = []
        for pts, tag in self.paths:
            for b in self.boxes:
                ends = [pts[0], pts[-1]]
                touching = any(b.x - 3 <= px <= b.x2 + 3 and b.y - 3 <= py <= b.y2 + 3 for px, py in ends)
                for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
                    if _seg_hits(x1, y1, x2, y2, b.x + 2, b.y + 2, b.x2 - 2, b.y2 - 2):
                        if touching:
                            # allowed only for the first/last segment that ends on this box
                            continue
                        issues.append(f'arrow {tag or pts[0]} crosses box {b.id}')
                        break
        return issues

    # ---------- output ----------
    def render(self, title='diagram'):
        w, h = self.w, self.h
        defs = ('<defs><filter id="sh" x="-10%" y="-10%" width="120%" height="130%">'
                '<feDropShadow dx="0" dy="10" stdDeviation="9" flood-color="#0B1F3A" flood-opacity=".22"/></filter></defs>')
        return (f'<!doctype html><html lang="ru"><head><meta charset="utf-8"><title>{title}</title>'
                f'<style>{CSS}{self.extra_css}body{{width:{w}px;height:{h}px;font-size:{self.base}px}}</style></head><body>'
                f'<svg class="layer" id="base" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{"".join(self.base_svg)}</svg>'
                f'<div class="layer" id="under" style="width:{w}px;height:{h}px">{"".join(self.under)}</div>'
                f'<svg class="layer" id="shapes" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{defs}{"".join(self.shapes)}</svg>'
                f'<div class="layer" id="blocks" style="width:{w}px;height:{h}px">{"".join(self.blocks)}</div>'
                f'<svg class="layer" id="arrows" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{"".join(self.arrows)}</svg>'
                f'<div class="layer" id="over" style="width:{w}px;height:{h}px">{"".join(self.over)}</div>'
                f'</body></html>')

    def save(self, path, title='diagram'):
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write(self.render(title))
        for msg in self.check_paths():
            print('CHECK:', msg)


def _seg_hits(x1, y1, x2, y2, rx1, ry1, rx2, ry2):
    """True if segment (x1,y1)-(x2,y2) intersects the open rectangle."""
    if rx2 <= rx1 or ry2 <= ry1:
        return False
    # Liang–Barsky clipping
    dx, dy = x2 - x1, y2 - y1
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, x1 - rx1), (dx, rx2 - x1), (-dy, y1 - ry1), (dy, ry2 - y1)):
        if p == 0:
            if q < 0:
                return False
        else:
            t = q / p
            if p < 0:
                if t > t1:
                    return False
                t0 = max(t0, t)
            else:
                if t < t0:
                    return False
                t1 = min(t1, t)
    return t0 < t1
