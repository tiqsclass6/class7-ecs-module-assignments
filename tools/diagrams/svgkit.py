"""Tiny dark-mode animated infographic SVG engine (no dependencies).

Animation model: every edge/node may carry a step number.  A bright overlay pulses on its step,
in order, then the cycle repeats (one rest slot at the end).  Works inside <img> on GitHub
(CSS animation only, no script).  prefers-reduced-motion turns the animation off.
"""
import html

FONT = 'ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif'
MONO = 'ui-monospace,SFMono-Regular,Consolas,Menlo,monospace'
BG, PANEL, BORDER, TXT, MUT = "#0d1117", "#161b22", "#30363d", "#e6edf3", "#8b949e"
COL = {"blue": "#58a6ff", "green": "#3fb950", "red": "#f85149", "amber": "#d29922",
       "purple": "#bc8cff", "teal": "#39c5cf", "gray": "#8b949e", "pink": "#f778ba"}
KIND = {"actor": "blue", "svc": "blue", "policy": "purple", "data": "teal", "log": "amber",
        "secret": "teal", "deny": "red", "ok": "green", "gray": "gray", "decision": "amber",
        "state": "blue", "warn": "amber"}
ECOL = {"flow": "blue", "allow": "green", "deny": "red", "log": "amber", "secret": "teal",
        "ctrl": "purple", "muted": "gray"}



ICONS = {
 "person": '<circle cx="12" cy="8" r="3.6"/><path d="M5 20c0-4 3-6 7-6s7 2 7 6"/>',
 "alb": '<circle cx="5" cy="12" r="2"/><circle cx="19" cy="5" r="2"/><circle cx="19" cy="12" r="2"/><circle cx="19" cy="19" r="2"/><path d="M7 12L17 5M7 12H17M7 12L17 19"/>',
 "nat": '<path d="M3 12H15M11 8L15 12L11 16M20 5V19"/>',
 "rack": '<rect x="4" y="4" width="16" height="6" rx="1.5"/><rect x="4" y="14" width="16" height="6" rx="1.5"/><circle cx="7.5" cy="7" r=".9" fill="currentColor"/><circle cx="7.5" cy="17" r=".9" fill="currentColor"/>',
 "terminal": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M7 10L10 12.5L7 15M12 15H17"/>',
 "shield": '<path d="M12 3L19 6V12c0 4.5-3 7.5-7 9c-4-1.5-7-4.5-7-9V6Z"/><path d="M8.5 12L11 14.5L15.5 9.5"/>',
 "bank": '<path d="M3 9L12 4L21 9Z"/><path d="M6 11V17M10 11V17M14 11V17M18 11V17M3 20H21"/>',
 "graph": '<circle cx="6" cy="6" r="2.4"/><circle cx="18" cy="6" r="2.4"/><circle cx="12" cy="18" r="2.4"/><path d="M8.4 6H15.6M7 8L11 16M17 8L13 16"/>',
 "db": '<ellipse cx="12" cy="6" rx="7" ry="3"/><path d="M5 6V18a7 3 0 0 0 14 0V6M5 12a7 3 0 0 0 14 0"/>',
 "ledger": '<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M9 8H15M9 12H15M9 16H13"/>',
 "lambda": '<path d="M6 4L16 20M11 12L5 20"/>',
 "package": '<path d="M12 3L20 7.5V16.5L12 21L4 16.5V7.5Z"/><path d="M4 7.5L12 12L20 7.5M12 12V21"/>',
 "key": '<circle cx="8" cy="15" r="3.6"/><path d="M10.6 12.4L19 4M16 7L18.5 9.5M13.5 9.5L15.5 11.5"/>',
 "badge": '<rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="9" cy="11" r="2"/><path d="M6 16c.6-2 4.4-2 6 0M14 10H18M14 13H17"/>',
 "gear": '<circle cx="12" cy="12" r="3"/><path d="M12 3V6M12 18V21M3 12H6M18 12H21M5.6 5.6L7.8 7.8M16.2 16.2L18.4 18.4M5.6 18.4L7.8 16.2M16.2 7.8L18.4 5.6"/>',
 "scale": '<path d="M12 4V20M7 20H17M4 7H20M6 7L3 14a3 2 0 0 0 6 0ZM18 7L15 14a3 2 0 0 0 6 0Z"/>',
 "ban": '<circle cx="12" cy="12" r="8.5"/><path d="M6 6L18 18"/>',
 "checkcircle": '<circle cx="12" cy="12" r="8.5"/><path d="M8 12.5L11 15.5L16.5 9"/>',
 "xcircle": '<circle cx="12" cy="12" r="8.5"/><path d="M9 9L15 15M15 9L9 15"/>',
 "flag": '<path d="M5 21V4M5 4H17L14 8L17 12H5"/>',
 "pen": '<path d="M4 20L8 19L19 8L16 5L5 16ZM14 7L17 10"/>',
 "funnel": '<path d="M4 5H20L14 12V19L10 17V12Z"/>',
 "link": '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7L12 6.3M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7L12 17.7"/>',
 "checklist": '<path d="M4 6L6 8L9 5M4 14L6 16L9 13M12 7H20M12 15H20"/>',
 "clipboard": '<rect x="5" y="4" width="14" height="17" rx="2"/><rect x="9" y="2" width="6" height="4" rx="1"/><path d="M9 12H15M9 16H13"/>',
 "flask": '<path d="M9 3H15M10 3V9L4 19a2 2 0 0 0 2 3H18a2 2 0 0 0 2-3L14 9V3M7 15H17"/>',
 "power": '<path d="M12 3V12M6.3 6.5a8 8 0 1 0 11.4 0"/>',
 "docx": '<path d="M6 3H14L19 8V21H6Z"/><path d="M10 12L15 17M15 12L10 17"/>',
 "signal": '<circle cx="12" cy="17" r="1.6"/><path d="M7.5 13a6 6 0 0 1 9 0M4.5 10a10 10 0 0 1 15 0"/>',
 "lock": '<rect x="6" y="11" width="12" height="9" rx="2"/><path d="M8.5 11V8a3.5 3.5 0 0 1 7 0V11"/>',
 "refresh": '<path d="M20 12a8 8 0 1 1-2.5-5.8M20 4V8.5H15.5"/>',
 "alert": '<path d="M12 3L22 20H2Z"/><path d="M12 10V14M12 17V17.5"/>',
 "eyeoff": '<path d="M3 12s3.5-6 9-6 9 6 9 6-3.5 6-9 6-9-6-9-6ZM4 4L20 20"/><circle cx="12" cy="12" r="2.5"/>',
 "logs": '<rect x="4" y="3" width="16" height="18" rx="2"/><path d="M8 8H16M8 12H16M8 16H13"/>',
}

def esc(s):
    return html.escape(str(s), quote=True)


def wrap(text, maxc):
    out = []
    for para in str(text).split("\n"):
        line = ""
        for w in para.split():
            if line and len(line) + 1 + len(w) > maxc:
                out.append(line)
                line = w
            else:
                line = (line + " " + w).strip()
        out.append(line)
    return out or [""]


def rpath(pts, r=9):
    """Orthogonal polyline with rounded corners."""
    if len(pts) < 3:
        return "M%.1f %.1f L%.1f %.1f" % (pts[0] + pts[-1])
    d = "M%.1f %.1f" % pts[0]
    for i in range(1, len(pts) - 1):
        (x0, y0), (x1, y1), (x2, y2) = pts[i - 1], pts[i], pts[i + 1]
        l1 = abs(x1 - x0) + abs(y1 - y0)
        l2 = abs(x2 - x1) + abs(y2 - y1)
        rr = min(r, l1 / 2, l2 / 2)
        ax = x1 - (rr if x1 > x0 else -rr if x1 < x0 else 0)
        ay = y1 - (rr if y1 > y0 else -rr if y1 < y0 else 0)
        bx = x1 + (rr if x2 > x1 else -rr if x2 < x1 else 0)
        by = y1 + (rr if y2 > y1 else -rr if y2 < y1 else 0)
        d += " L%.1f %.1f Q%.1f %.1f %.1f %.1f" % (ax, ay, x1, y1, bx, by)
    d += " L%.1f %.1f" % pts[-1]
    return d


def point_at(pts, f):
    segs = []
    tot = 0
    for a, b in zip(pts, pts[1:]):
        l = abs(b[0] - a[0]) + abs(b[1] - a[1])
        segs.append((a, b, l))
        tot += l
    t = tot * f
    for a, b, l in segs:
        if t <= l or (a, b, l) == segs[-1]:
            k = 0 if l == 0 else min(1, t / l)
            return a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k
        t -= l


class Dia:
    def __init__(self, w, h, title, subtitle="", slot=1.25, legend=None, note=True):
        self.w, self.h, self.title, self.subtitle = w, h, title, subtitle
        self.slot, self.legend, self.note = slot, legend or [], note
        self.nodes, self.edges, self.zones, self.extra, self.lines = {}, [], [], [], []

    # ---------- primitives ----------
    def zone(self, x, y, w, h, label, color="gray", dash=True, fill=0.05):
        self.zones.append((x, y, w, h, label, color, dash, fill))

    def lifeline(self, x, y1, y2):
        self.lines.append((x, y1, y2))

    def node(self, id, x, y, w, h, title, sub="", kind="svc", shape=None, tfs=13, sfs=11, step=None, icon=None):
        self.nodes[id] = dict(id=id, x=x, y=y, w=w, h=h, title=title, sub=sub, kind=kind,
                              shape=shape or ("data" if kind == "data" else "rect"), tfs=tfs, sfs=sfs, step=step, icon=icon)

    def port(self, nid, side, f=0.5):
        n = self.nodes[nid]
        x, y, w, h = n["x"], n["y"], n["w"], n["h"]
        return {"l": (x, y + h * f), "r": (x + w, y + h * f), "t": (x + w * f, y), "b": (x + w * f, y + h)}[side]

    def edge(self, a, b, label="", kind="flow", step=None, s="r", d="l", sf=0.5, df=0.5, via=None,
             pts=None, lpos=0.5, lxy=None, dash=False, lmax=112, noarrow=False, nobadge=False):
        if pts is None:
            p0, p1 = self.port(a, s, sf), self.port(b, d, df)
            if via:
                pts = [p0] + list(via) + [p1]
            else:
                hs, hd = s in "lr", d in "lr"
                if hs and hd:
                    if abs(p0[1] - p1[1]) < 1:
                        pts = [p0, p1]
                    else:
                        mx = (p0[0] + p1[0]) / 2
                        pts = [p0, (mx, p0[1]), (mx, p1[1]), p1]
                elif not hs and not hd:
                    if abs(p0[0] - p1[0]) < 1:
                        pts = [p0, p1]
                    else:
                        my = (p0[1] + p1[1]) / 2
                        pts = [p0, (p0[0], my), (p1[0], my), p1]
                elif hs:
                    pts = [p0, (p1[0], p0[1]), p1]
                else:
                    pts = [p0, (p0[0], p1[1]), p1]
        self.edges.append(dict(a=a, b=b, label=label, kind=kind, step=step, pts=pts, lpos=lpos, lxy=lxy,
                               dash=dash, lmax=lmax, noarrow=noarrow, nobadge=nobadge))

    def chip(self, x, y, text, color="gray", w=None, fs=11):
        w = w or (len(text) * 6.2 + 18)
        c = COL[color]
        self.extra.append(
            '<rect x="%.1f" y="%.1f" width="%.1f" height="22" rx="11" fill="%s" fill-opacity=".14" stroke="%s" stroke-opacity=".8"/>'
            '<text x="%.1f" y="%.1f" font-size="%d" font-weight="600" fill="%s" text-anchor="middle">%s</text>'
            % (x, y, w, c, c, x + w / 2, y + 15, fs, c, esc(text)))

    def text(self, x, y, text, fs=12, color=MUT, anchor="start", weight="400", mono=False):
        self.extra.append('<text x="%.1f" y="%.1f" font-size="%d" fill="%s" text-anchor="%s" font-weight="%s"%s>%s</text>'
                          % (x, y, fs, color, anchor, weight, (' font-family=\'%s\'' % MONO) if mono else "", esc(text)))

    # ---------- render ----------
    def render(self):
        steps = [e["step"] for e in self.edges if e["step"]] + [n["step"] for n in self.nodes.values() if n["step"]]
        N = max(steps) if steps else 0
        slots = N + 1
        T = slots * self.slot
        W = 100.0 / slots
        css = (
            "text{font-family:%s}" % FONT
            + ".hl{opacity:0;animation:hl %.2fs linear infinite}" % T
            + "@keyframes hl{0%%{opacity:0}2%%{opacity:1}%.2f%%{opacity:1}%.2f%%{opacity:0}100%%{opacity:0}}" % (W, W + 4)
            + ".fl{stroke-dasharray:7 6;animation:dash 1.4s linear infinite}"
            + ".mv{stroke-dasharray:11 9;animation:dash .55s linear infinite}"
            + "@keyframes dash{to{stroke-dashoffset:-13}}"
            + "@media (prefers-reduced-motion:reduce){*{animation:none!important}.hl{opacity:0}}"
        )
        defs = ['<filter id="glow" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="3.2" result="b"/>'
                '<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>']
        for k, c in COL.items():
            defs.append('<marker id="ah-%s" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="7.5" markerHeight="7.5" orient="auto">'
                        '<path d="M0 0L10 5L0 10z" fill="%s"/></marker>' % (k, c))
        defs.append('<linearGradient id="bgg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0d1117"/>'
                    '<stop offset="1" stop-color="#0a0e14"/></linearGradient>')

        # node step derivation
        for n in self.nodes.values():
            if n["step"]:
                continue
            inc = [e["step"] for e in self.edges if e["b"] == n["id"] and e["step"]]
            out = [e["step"] for e in self.edges if e["a"] == n["id"] and e["step"]]
            if inc:
                n["step"], n["late"] = min(inc), True
            elif out:
                n["step"], n["late"] = min(out), False

        o = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" role="img" aria-label="%s">'
             % (self.w, self.h, self.w, self.h, esc(self.title)),
             "<title>%s</title><desc>%s</desc>" % (esc(self.title), esc(self.subtitle)),
             "<style>%s</style><defs>%s</defs>" % (css, "".join(defs)),
             '<rect width="%d" height="%d" rx="14" fill="url(#bgg)"/>' % (self.w, self.h),
             '<rect x=".5" y=".5" width="%d" height="%d" rx="14" fill="none" stroke="%s"/>' % (self.w - 1, self.h - 1, BORDER),
             '<text x="28" y="40" font-size="20" font-weight="700" fill="%s">%s</text>' % (TXT, esc(self.title))]
        if self.subtitle:
            o.append('<text x="28" y="62" font-size="12.5" fill="%s">%s</text>' % (MUT, esc(self.subtitle)))

        for (x, y, w, h, label, color, dash, fill) in self.zones:
            c = COL[color]
            o.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="14" fill="%s" fill-opacity="%.2f" stroke="%s" stroke-opacity=".55"%s/>'
                     % (x, y, w, h, c, fill, c, ' stroke-dasharray="6 5"' if dash else ""))
            if label:
                o.append('<text x="%.1f" y="%.1f" font-size="11" font-weight="700" letter-spacing=".6" fill="%s" fill-opacity=".95">%s</text>'
                         % (x + 14, y + 18, c, esc(label.upper())))
        for (x, y1, y2) in self.lines:
            o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-dasharray="3 5"/>' % (x, y1, x, y2, BORDER))

        # base edges
        for e in self.edges:
            c = COL[ECOL[e["kind"]]]
            cls = "" if e["dash"] or e["kind"] in ("log", "secret") else ' class="fl"'
            dash = ' stroke-dasharray="3 5"' if (e["dash"] or e["kind"] in ("log", "secret")) else ""
            mk = "" if e["noarrow"] else ' marker-end="url(#ah-%s)"' % ECOL[e["kind"]]
            e["d"] = rpath([tuple(p) for p in e["pts"]])
            o.append('<path d="%s" fill="none" stroke="%s" stroke-opacity=".62" stroke-width="2"%s%s%s/>' % (e["d"], c, dash, cls, mk))

        # nodes
        for n in self.nodes.values():
            o.append(self._node_svg(n))

        # overlays
        for e in self.edges:
            if not e["step"]:
                continue
            c = COL[ECOL[e["kind"]]]
            dly = (e["step"] - 1) * self.slot
            mk = "" if e["noarrow"] else ' marker-end="url(#ah-%s)"' % ECOL[e["kind"]]
            o.append('<path d="%s" fill="none" stroke="%s" stroke-width="3.6" filter="url(#glow)" class="hl mv" style="animation-delay:%.2fs"%s/>'
                     % (e["d"], c, dly, mk))
        for n in self.nodes.values():
            if not n.get("step"):
                continue
            c = COL[KIND[n["kind"]]]
            dly = (n["step"] - 1) * self.slot + (0.5 * self.slot if n.get("late") else 0)
            o.append(self._node_outline(n, c, dly))

        # labels + badges on top
        for e in self.edges:
            o.append(self._label_svg(e))
        o.extend(self.extra)
        # legend
        lx, ly = 28, self.h - 26
        for (ck, dash, text) in self.legend:
            c = COL[ck]
            o.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-width="2.4"%s/>'
                     % (lx, ly, lx + 26, ly, c, ' stroke-dasharray="3 4"' if dash else ""))
            o.append('<text x="%d" y="%d" font-size="11.5" fill="%s">%s</text>' % (lx + 33, ly + 4, MUT, esc(text)))
            lx += 33 + len(text) * 6.1 + 26
        if self.note and N:
            o.append('<text x="%d" y="%d" font-size="11" fill="%s" text-anchor="end">Animated: a bright pulse follows the numbered steps in order, then repeats.</text>'
                     % (self.w - 28, self.h - 22, MUT))
        o.append("</svg>")
        return "\n".join(o)

    def _node_outline(self, n, c, dly):
        x, y, w, h = n["x"], n["y"], n["w"], n["h"]
        st = 'class="hl" style="animation-delay:%.2fs" fill="none" stroke="%s" stroke-width="3" filter="url(#glow)"' % (dly, c)
        sh = n["shape"]
        if sh == "diamond":
            return '<polygon points="%.1f,%.1f %.1f,%.1f %.1f,%.1f %.1f,%.1f" %s/>' % (x + w / 2, y, x + w, y + h / 2, x + w / 2, y + h, x, y + h / 2, st)
        if sh == "dot":
            return '<circle cx="%.1f" cy="%.1f" r="%.1f" %s/>' % (x + w / 2, y + h / 2, w / 2, st)
        rx = h / 2 if sh == "pill" else 10
        return '<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%.1f" %s/>' % (x, y, w, h, rx, st)

    def _node_svg(self, n):
        x, y, w, h = n["x"], n["y"], n["w"], n["h"]
        c = COL[KIND[n["kind"]]]
        sh = n["shape"]
        fill = PANEL
        out = []
        dash = ' stroke-dasharray="5 4"' if n["kind"] in ("secret", "warn") else ""
        if sh == "dot":
            out.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="%s"/>' % (x + w / 2, y + h / 2, w / 2, TXT))
            return "".join(out)
        if sh == "enddot":
            out.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="none" stroke="%s" stroke-width="2"/><circle cx="%.1f" cy="%.1f" r="%.1f" fill="%s"/>'
                       % (x + w / 2, y + h / 2, w / 2, TXT, x + w / 2, y + h / 2, w / 2 - 5, TXT))
            return "".join(out)
        if sh == "diamond":
            out.append('<polygon points="%.1f,%.1f %.1f,%.1f %.1f,%.1f %.1f,%.1f" fill="%s" stroke="%s" stroke-width="1.8"/>'
                       % (x + w / 2, y, x + w, y + h / 2, x + w / 2, y + h, x, y + h / 2, fill, c))
        elif sh == "data":
            ry = 9
            out.append('<path d="M%.1f %.1f a%.1f %d 0 0 1 %.1f 0 v%.1f a%.1f %d 0 0 1 -%.1f 0z" fill="%s" stroke="%s" stroke-width="1.8"/>'
                       % (x, y + ry, w / 2, ry, w, h - 2 * ry, w / 2, ry, w, fill, c))
            out.append('<path d="M%.1f %.1f a%.1f %d 0 0 0 %.1f 0" fill="none" stroke="%s" stroke-opacity=".7" stroke-width="1.4"/>'
                       % (x, y + ry, w / 2, ry, w, c))
        else:
            rx = h / 2 if sh == "pill" else 10
            out.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%.1f" fill="%s" stroke="%s" stroke-width="1.8"%s/>'
                       % (x, y, w, h, rx, fill, c, dash))
            if sh != "pill":
                out.append('<rect x="%.1f" y="%.1f" width="5" height="%.1f" rx="2.5" fill="%s"/>' % (x + 1, y + 10, h - 20, c))
        # text
        usable = w - (36 if sh in ("pill", "diamond") else 30)
        if sh == "diamond":
            usable = w * 0.52
        tl = wrap(n["title"], max(6, int(usable / (n["tfs"] * 0.57))))
        sl = wrap(n["sub"], max(6, int(usable / (n["sfs"] * 0.55)))) if n["sub"] else []
        lh1, lh2 = n["tfs"] + 4, n["sfs"] + 3.5
        total = len(tl) * lh1 + (len(sl) * lh2 + 3 if sl else 0)
        cy = y + h / 2 + (4 if sh == "data" else 0)
        ty = cy - total / 2 + n["tfs"] - 1
        cx = x + w / 2 + (2 if sh not in ("pill", "diamond", "data") else 0)
        for ln in tl:
            out.append('<text x="%.1f" y="%.1f" font-size="%s" font-weight="700" fill="%s" text-anchor="middle">%s</text>' % (cx, ty, n["tfs"], TXT, esc(ln)))
            ty += lh1
        ty += 1
        for ln in sl:
            out.append('<text x="%.1f" y="%.1f" font-size="%s" fill="%s" text-anchor="middle">%s</text>' % (cx, ty, n["sfs"], MUT, esc(ln)))
            ty += lh2
        if n.get("icon"):
            ix, iy = (x + w / 2, y) if sh == "diamond" else (x + 24, y + (2 if sh == "data" else 0))
            out.append('<g transform="translate(%.1f %.1f)"><circle r="15" fill="%s" stroke="%s" stroke-width="1.8"/>'
                       '<g transform="translate(-9 -9) scale(.75)" fill="none" stroke="%s" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" color="%s">%s</g></g>'
                       % (ix, iy, BG, c, c, c, ICONS[n["icon"]]))
        return "".join(out)

    def _label_svg(self, e):
        out = ""
        col = COL[ECOL[e["kind"]]]
        lines = wrap(e["label"], int(e["lmax"] / 5.7)) if e["label"] else []
        if e["lxy"]:
            lx, ly = e["lxy"]
        else:
            lx, ly = point_at([tuple(p) for p in e["pts"]], e["lpos"])
        bw = (max((len(l) for l in lines), default=0) * 5.7 + 14) if lines else 0
        bh = len(lines) * 13.5 + 8 if lines else 0
        badge = bool(e["step"]) and not e.get("nobadge")
        total_w = bw + (22 if badge else 0)
        if not lines and not badge:
            return ""
        left = lx - total_w / 2
        if lines:
            out += ('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%.1f" fill="%s" fill-opacity=".96" stroke="%s" stroke-opacity=".9"/>'
                    % (left, ly - bh / 2, total_w, bh, min(10, bh / 2), BG, col))
            for i, l in enumerate(lines):
                out += ('<text x="%.1f" y="%.1f" font-size="10.5" fill="%s" text-anchor="middle">%s</text>'
                        % (left + (22 if badge else 0) + bw / 2, ly - bh / 2 + 4 + 10.5 + i * 13.5, TXT, esc(l)))
        if badge:
            bx = (left + 11) if lines else lx
            out += ('<circle cx="%.1f" cy="%.1f" r="9" fill="%s"/><text x="%.1f" y="%.1f" font-size="10.5" font-weight="800" fill="%s" text-anchor="middle">%s</text>'
                    % (bx, ly, col, bx, ly + 3.8, BG, e["step"]))
        return out
