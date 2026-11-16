import math, html
C = dict(comp="#85BBF0", person="#08427B", system="#1168BD", container="#438DD5", ext="#8C8C8C", db="#438DD5")
def esc(s): return html.escape(s)
class D:
    def __init__(s, w, h, title):
        s.w, s.h, s.title = w, h, title; s.divs=[]; s.svg=[]; s.boxes={}
    def box(s, key, x, y, w, h, kind, name, typ, desc, extra=None, dashed=False):
        s.boxes[key]=(x,y,w,h)
        bg = C[kind]; fg="#000" if kind=="comp" else "#fff"
        style = f"left:{x}px;top:{y}px;width:{w}px;height:{h}px;background:{bg};color:{fg};"
        if dashed: style += "border:3px dashed #555;background:#d9d9d9;color:#222;"
        cls = "box"
        if kind=="person": cls+=" person"
        if kind=="db": cls+=" db"
        if kind=="comp": cls+=" cmp"
        ex = f'<div class="ex">{esc(extra)}</div>' if extra else ""
        head = '<div class="head"></div>' if kind=="person" else ""
        s.divs.append(f'<div class="{cls}" style="{style}">{head}<div class="nm">{esc(name)}</div><div class="tp">[{esc(typ)}]</div><div class="ds">{esc(desc)}</div>{ex}</div>')
    def boundary(s, x,y,w,h,label):
        s.divs.append(f'<div class="bnd" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px"><div class="bl">{esc(label)}</div></div>')
    def anchor(s, key, side, f=0.5):
        x,y,w,h = s.boxes[key]
        return {"t":(x+w*f,y),"b":(x+w*f,y+h),"l":(x,y+h*f),"r":(x+w,y+h*f)}[side]
    def arrow(s, pts, label, lp=None, lw=230, dashed=False, both=False):
        d = "M"+" L".join(f"{a},{b}" for a,b in pts)
        da = ' stroke-dasharray="8 6"' if dashed else ''
        ms = ' marker-start="url(#as)"' if both else ''
        s.svg.append(f'<path d="{d}" fill="none" stroke="#555" stroke-width="2"{da} marker-end="url(#a)"{ms}/>')
        if lp is None:
            # middle of longest segment
            segs=list(zip(pts,pts[1:])); a,b=max(segs,key=lambda q:math.dist(*q))
            lp=((a[0]+b[0])/2,(a[1]+b[1])/2)
        lx,ly=lp
        s.divs.append(f'<div class="lab" style="left:{lx-lw/2}px;top:{ly}px;width:{lw}px;transform:translateY(-50%)">{label}</div>')
    def legend(s, x, y, items):
        h = '<div class="leg" style="left:%dpx;top:%dpx">'%(x,y) + '<b>Обозначения</b>'
        for col, t, dash in items:
            st = f"background:{col};" + ("border:2px dashed #555;" if dash else "")
            h += f'<div class="li"><span class="sw" style="{st}"></span>{esc(t)}</div>'
        h += '<div class="li"><svg width="46" height="12"><line x1="0" y1="6" x2="36" y2="6" stroke="#555" stroke-width="2" marker-end="url(#a)"/></svg>связь: что передаётся [как]</div></div>'
        s.divs.append(h)
    def html(s):
        css = """
body{margin:0;background:#fff;font-family:'DejaVu Sans',sans-serif}
.c{position:relative;width:%dpx;height:%dpx;background:#fff}
.box{position:absolute;box-sizing:border-box;border-radius:10px;padding:12px 14px;text-align:center;display:flex;flex-direction:column;justify-content:center;gap:4px;box-shadow:0 2px 0 rgba(0,0,0,.15)}
.person{border-radius:28px;padding-top:44px}
.head{position:absolute;left:50%%;top:-34px;width:62px;height:62px;margin-left:-31px;border-radius:50%%;background:#08427B;border:3px solid #fff}
.db{border-radius:50%% / 40px;padding-top:40px}
.nm{font-weight:bold;font-size:20px}
.tp{font-size:14px;opacity:.9}
.ds{font-size:15px;line-height:1.3}
.ex{font-size:13.5px;line-height:1.3;margin-top:4px;padding-top:5px;border-top:1px solid rgba(255,255,255,.5)}
.cmp .ex{border-top:1px solid rgba(0,0,0,.35);font-weight:bold}
.cmp .nm{font-size:18px}.cmp .ds{font-size:14px}
.bnd{position:absolute;border:3px dashed #888;border-radius:6px}
.bl{position:absolute;left:400px;top:-30px;font-size:17px;color:#444;font-weight:bold}
.lab{position:absolute;font-size:13.5px;line-height:1.28;color:#222;background:rgba(255,255,255,.93);text-align:center;padding:2px 4px;border-radius:4px}
.lab i{color:#666;font-style:normal}
.t{position:absolute;left:30px;top:16px;font-size:24px;font-weight:bold;color:#222}
.leg{position:absolute;font-size:14px;color:#222;border:1px solid #bbb;padding:10px 14px;border-radius:6px;background:#fafafa}
.li{display:flex;align-items:center;gap:8px;margin-top:6px}
.sw{display:inline-block;width:30px;height:16px;border-radius:3px;box-sizing:border-box}
"""%(s.w,s.h)
        svg = f'<svg width="{s.w}" height="{s.h}" style="position:absolute;left:0;top:0"><defs><marker id="a" markerWidth="12" markerHeight="10" refX="11" refY="5" orient="auto"><path d="M0,0 L12,5 L0,10 z" fill="#555"/></marker><marker id="as" markerWidth="12" markerHeight="10" refX="1" refY="5" orient="auto"><path d="M12,0 L0,5 L12,10 z" fill="#555"/></marker></defs>{"".join(s.svg)}</svg>'
        legsvg = '<svg width="0" height="0" style="position:absolute"><defs><marker id="a" markerWidth="12" markerHeight="10" refX="11" refY="5" orient="auto"><path d="M0,0 L12,5 L0,10 z" fill="#555"/></marker></defs></svg>'
        return f'<!doctype html><html><head><meta charset="utf-8"><style>{css}</style></head><body><div class="c"><div class="t">{esc(s.title)}</div>{svg}{"".join(s.divs)}</div></body></html>'

def _line(s, pts, dashed=False):
    d = "M"+" L".join(f"{a},{b}" for a,b in pts)
    da = ' stroke-dasharray="8 6"' if dashed else ''
    s.svg.append(f'<path d="{d}" fill="none" stroke="#555" stroke-width="2"{da}/>')
D.line = _line
def _note(s, x, y, w, text):
    s.divs.append(f'<div class="lab" style="left:{x}px;top:{y}px;width:{w}px;text-align:left">{text}</div>')
D.note = _note
