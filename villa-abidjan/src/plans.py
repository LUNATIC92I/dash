"""
Planches techniques 2D (A3 paysage, vectoriel) générées depuis model.py / geometry.py.
Chaque fonction sheet_xxx(c) dessine une planche complète sur un canvas ReportLab.
Unités de dessin : mm papier (c.scale(MM, MM)).
"""
from __future__ import annotations
import math, os
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.lib.colors import HexColor, Color, white, black

import model as M
import geometry as G
from style import *

register_fonts()
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CUT = {"RDC": 1.50, "R+1": 4.90, "TT": 8.00}
SIDEBAR_X = 342.0

# ============================================================================ outils de base
def fnt(c, size, w="Inter", color=INK):
    c.setFont(w, size)
    c.setFillColor(color)


def text(c, x, y, s, size=2.4, w="Inter", color=INK, anchor="l", rot=0):
    fnt(c, size, w, color)
    if rot:
        c.saveState(); c.translate(x, y); c.rotate(rot); x, y = 0, 0
    if anchor == "c":
        c.drawCentredString(x, y, s)
    elif anchor == "r":
        c.drawRightString(x, y, s)
    else:
        c.drawString(x, y, s)
    if rot:
        c.restoreState()


def wrap(c, x, y, s, width, size=2.2, w="Inter", color=INK, lead=1.35):
    from reportlab.pdfbase.pdfmetrics import stringWidth
    words, line, yy = s.split(), "", y
    for wd in words:
        t = (line + " " + wd).strip()
        if stringWidth(t, w, size) > width and line:
            text(c, x, yy, line, size, w, color); yy -= size * lead; line = wd
        else:
            line = t
    if line:
        text(c, x, yy, line, size, w, color); yy -= size * lead
    return yy


def fmt(v, d=2):
    return f"{v:.{d}f}".replace(".", ",")


def lw(c, w):
    c.setLineWidth(w)


def dash(c, on=True, pat=(1.2, 0.8)):
    c.setDash(list(pat)) if on else c.setDash()


class PlanView:
    """Projection plan : rue à gauche (nord), jardin à droite (sud), est en haut."""
    def __init__(self, ox, oy, k=10.0):
        self.ox, self.oy, self.k = ox, oy, k

    def p(self, x, y):
        return self.ox + y * self.k, self.oy + x * self.k

    def rect(self, x1, y1, x2, y2):
        X1, Y1 = self.p(min(x1, x2), min(y1, y2))
        return X1, Y1, abs(y2 - y1) * self.k, abs(x2 - x1) * self.k

    def fill(self, c, x1, y1, x2, y2, fill=None, stroke=None, w=0.1):
        r = self.rect(x1, y1, x2, y2)
        if fill is not None:
            c.setFillColor(fill)
        if stroke is not None:
            c.setStrokeColor(stroke); lw(c, w)
        c.rect(*r, fill=1 if fill is not None else 0, stroke=1 if stroke is not None else 0)

    def line(self, c, x1, y1, x2, y2):
        c.line(*self.p(x1, y1), *self.p(x2, y2))


# ============================================================================ cartouche
SHEETS = [
    ("A01", "Plan de situation", "Indicative"), ("A02", "Plan de masse et implantation", "1/100"),
    ("A03", "Plan coté du rez-de-chaussée", "1/100"), ("A04", "Plan coté de l'étage", "1/100"),
    ("A05", "Plan de toiture et toit-terrasse", "1/100"), ("A06", "Plan de circulation", "1/125"),
    ("A07", "Façades nord et sud", "1/100"), ("A08", "Façades est et ouest", "1/100"),
    ("A09", "Coupes longitudinale AA et transversale BB", "1/100"), ("A10", "Plan et tableau des menuiseries", "1/125"),
    ("A11", "Tableau des surfaces", "—"), ("A12", "Plan d'aménagement intérieur", "1/100"),
    ("A13", "Plan d'éclairage", "1/100"), ("A14", "Plan électrique prévisionnel", "1/100"),
    ("A15", "Plan de plomberie et évacuations", "1/100"), ("A16", "Plan de ventilation et climatisation", "1/100"),
]


def sheet_frame(c, num, title, scale, legend=None, notes=None, north_angle=90, show_north=True):
    W, H = 420, 297
    c.setFillColor(white); c.rect(0, 0, W, H, fill=1, stroke=0)
    c.setStrokeColor(INK); lw(c, 0.5); c.rect(8, 8, W - 16, H - 16)
    lw(c, 0.25); c.line(SIDEBAR_X - 4, 8, SIDEBAR_X - 4, H - 8)
    x0, x1 = SIDEBAR_X, W - 12
    # bandeau projet
    c.setFillColor(DARK); c.rect(SIDEBAR_X - 4, H - 50, W - 8 - (SIDEBAR_X - 4), 42, fill=1, stroke=0)
    text(c, x0, H - 22, "VILLA AURA", 8.5, "Display", white)
    text(c, x0, H - 28.5, "Villa contemporaine R+1 + toit-terrasse", 2.4, "Inter-Light", SAND)
    text(c, x0, H - 32.5, "Abidjan — Côte d'Ivoire · Parcelle 9,00 × 30,00 m", 2.4, "Inter-Light", SAND)
    c.setFillColor(BRONZE); c.rect(x0, H - 44, 30, 0.6, fill=1, stroke=0)
    text(c, x0, H - 41, "DOSSIER DE CONCEPTION · APS", 2.2, "Inter-Medium", HexColor("#c9b28f"))
    # titre planche
    yy = H - 62
    text(c, x0, yy, "PLANCHE", 2.2, "Inter-Medium", GREY)
    text(c, x1, yy - 9, num, 12, "Display", BRONZE, "r")
    yy = wrap(c, x0, yy - 6, title.upper(), 48, 3.4, "Inter-SemiBold", INK, 1.25)
    yy = min(yy, H - 82)
    c.setStrokeColor(LIGHT); lw(c, 0.25); c.line(x0, yy, x1, yy)
    info = [("Échelle", scale + (" (format A3)" if scale not in ("—", "Indicative") else "")), ("Phase", "APS — avant-projet sommaire"),
            ("Indice / date", "A — 27/11/2026"), ("Unités", "mètres · altitudes NGF/TN à rattacher")]
    yy -= 5
    for k, v in info:
        text(c, x0, yy, k.upper(), 1.8, "Inter-Medium", GREY); text(c, x0 + 20, yy, v, 2.2, "Inter", INK); yy -= 4.2
    c.line(x0, yy + 1, x1, yy + 1)
    yy -= 4
    if legend:
        text(c, x0, yy, "LÉGENDE", 2.2, "Inter-SemiBold", INK); yy -= 5
        for item in legend:
            yy = legend_item(c, x0, yy, *item)
        yy -= 1
        c.line(x0, yy + 1.5, x1, yy + 1.5); yy -= 4
    if notes:
        text(c, x0, yy, "NOTES", 2.2, "Inter-SemiBold", INK); yy -= 4.5
        for n in notes:
            yy = wrap(c, x0 + 2.5, yy, n, x1 - x0 - 3, 1.95, "Inter", GREY, 1.4)
            c.setFillColor(BRONZE); c.circle(x0 + 0.8, yy + 1.95 * 1.4 + 0.65, 0.45, fill=1, stroke=0)
            yy -= 1.0
    # pied de cartouche
    c.setFillColor(CREAM); c.rect(SIDEBAR_X - 4, 8, W - 8 - (SIDEBAR_X - 4), 28, fill=1, stroke=0)
    wrap(c, x0, 31, "Document de conception — non valable pour exécution. Dimensions structurelles, réseaux et altimétrie à valider par les bureaux d'études (structure, fluides) après études géotechnique et topographique.", x1 - x0, 1.85, "Inter", GREY, 1.35)
    text(c, x0, 13, "Équipe de conception VILLA AURA", 2.0, "Inter-SemiBold", INK)
    text(c, x1, 13, f"{num}", 2.0, "Inter-SemiBold", BRONZE, "r")
    if show_north:
        north_arrow(c, SIDEBAR_X - 18, 26, north_angle)


def legend_item(c, x, y, kind, label, color=INK, extra=None):
    c.saveState()
    if kind == "fill":
        c.setFillColor(color); c.setStrokeColor(INK); lw(c, 0.15); c.rect(x, y - 0.4, 6, 3, fill=1, stroke=1)
    elif kind == "line":
        c.setStrokeColor(color); lw(c, extra or 0.5); c.line(x, y + 1.1, x + 6, y + 1.1)
    elif kind == "dash":
        c.setStrokeColor(color); lw(c, extra or 0.35); dash(c, True, (1.2, 0.8)); c.line(x, y + 1.1, x + 6, y + 1.1)
    elif kind == "sym":
        c.translate(x + 3, y + 1.1); (extra(c, color) if color is not None else extra(c)); c.translate(-(x + 3), -(y + 1.1))
    c.restoreState()
    return wrap(c, x + 8.5, y, label, 60, 2.0, "Inter", INK, 1.3) - 1.2


def north_arrow(c, x, y, angle=90):
    """angle : direction du nord sur la feuille, en degrés (90 = haut, 180 = gauche)."""
    c.saveState(); c.translate(x, y); c.rotate(angle - 90)
    c.setStrokeColor(INK); lw(c, 0.3); c.circle(0, 0, 7, fill=0, stroke=1)
    p = c.beginPath(); p.moveTo(0, 6.2); p.lineTo(-2.2, -4); p.lineTo(0, -2.2); p.close()
    c.setFillColor(INK); c.drawPath(p, fill=1, stroke=0)
    p = c.beginPath(); p.moveTo(0, 6.2); p.lineTo(2.2, -4); p.lineTo(0, -2.2); p.close()
    c.setFillColor(white); c.drawPath(p, fill=1, stroke=1)
    c.restoreState()
    a = math.radians(angle)
    text(c, x + 10 * math.cos(a), y + 10 * math.sin(a) - 1.3, "N", 3.2, "Inter-Bold", INK, "c")


def scale_bar(c, x, y, k=10.0, meters=5, label=None):
    c.saveState(); lw(c, 0.2); c.setStrokeColor(INK)
    for i in range(meters):
        c.setFillColor(INK if i % 2 == 0 else white)
        c.rect(x + i * k, y, k, 1.4, fill=1, stroke=1)
    for i in range(meters + 1):
        text(c, x + i * k, y + 2.4, str(i), 1.9, "Inter", INK, "c")
    text(c, x + meters * k + 2, y + 0.1, "m", 2.0, "Inter", INK)
    if label:
        text(c, x, y - 3.5, label, 1.9, "Inter", GREY)
    c.restoreState()


def dim_h(c, x1, x2, y, ext_from=None, label=None, size=1.9, below=False):
    """cote horizontale en coordonnées papier ; ext_from = y d'origine des lignes d'attache."""
    c.saveState(); c.setStrokeColor(INK); lw(c, 0.13)
    c.line(x1 - 1.0, y, x2 + 1.0, y)
    if ext_from is not None:
        for xx in (x1, x2):
            c.line(xx, ext_from, xx, y + (1.2 if y > ext_from else -1.2))
    lw(c, 0.3)
    for xx in (x1, x2):
        c.line(xx - 0.7, y - 0.7, xx + 0.7, y + 0.7)
    c.restoreState()
    if label is not None and abs(x2 - x1) > 2.2:
        text(c, (x1 + x2) / 2, y + (0.7 if not below else -2.6), label, size, "Inter", INK, "c")
    elif label is not None:
        text(c, (x1 + x2) / 2, y + (2.9 if not below else -4.6), label, size * 0.85, "Inter", INK, "c")


def dim_v(c, y1, y2, x, ext_from=None, label=None, size=1.9, left=True):
    c.saveState(); c.setStrokeColor(INK); lw(c, 0.13)
    c.line(x, y1 - 1.0, x, y2 + 1.0)
    if ext_from is not None:
        for yy in (y1, y2):
            c.line(ext_from, yy, x + (1.2 if x > ext_from else -1.2), yy)
    lw(c, 0.3)
    for yy in (y1, y2):
        c.line(x - 0.7, yy - 0.7, x + 0.7, yy + 0.7)
    c.restoreState()
    if label is not None:
        off = -0.8 if left else 2.6
        if abs(y2 - y1) <= 2.2:
            off = -3.4 if left else 4.6
        text(c, x + off, (y1 + y2) / 2, label, size, "Inter", INK, "c", rot=90)


def chain_h(c, xs_model, view: PlanView, x_model_line, y_page, ext_from_page, size=1.8, below=False):
    pts = [view.p(x_model_line, v)[0] for v in xs_model]
    for a, b, va, vb in zip(pts, pts[1:], xs_model, xs_model[1:]):
        dim_h(c, a, b, y_page, ext_from_page, fmt(vb - va), size, below)


def chain_v(c, xs_model, view: PlanView, y_model_line, x_page, ext_from_page, size=1.8, left=True):
    pts = [view.p(v, y_model_line)[1] for v in xs_model]
    for a, b, va, vb in zip(pts, pts[1:], xs_model, xs_model[1:]):
        dim_v(c, a, b, x_page, ext_from_page, fmt(vb - va), size, left)


def level_mark(c, x, y, txt, size=1.9):
    c.saveState(); c.setStrokeColor(INK); c.setFillColor(white); lw(c, 0.2)
    c.circle(x, y, 1.6, fill=1, stroke=1)
    c.setFillColor(INK)
    p = c.beginPath(); p.moveTo(x, y); p.lineTo(x + 1.6, y); p.arcTo(x - 1.6, y - 1.6, x + 1.6, y + 1.6, 0, 90); p.close()
    c.drawPath(p, fill=1, stroke=0)
    p = c.beginPath(); p.moveTo(x, y); p.lineTo(x - 1.6, y); p.arcTo(x - 1.6, y - 1.6, x + 1.6, y + 1.6, 180, 90); p.close()
    c.drawPath(p, fill=1, stroke=0)
    c.restoreState()
    text(c, x + 2.3, y - 0.7, txt, size, "Inter-Medium", INK)


# ============================================================================ dessin d'un niveau
def walls_cut(level):
    cut = CUT[level]
    out = []
    for w in M.WALLS:
        if w.level != level and not (level == "TT" and w.kind == "parapet"):
            continue
        if w.kind == "glass":
            if w.z1 <= cut <= w.z2:
                out.append(("glass", (w.x1, w.y1, w.x2, w.y2)))
            continue
        for b in M.split_wall(w):
            if b[4] <= cut <= b[5]:
                out.append((w.kind, b[:4]))
            elif w.kind == "parapet" and level == "TT":
                out.append(("parapet_low", b[:4]))
    return out


def draw_site(c, v: PlanView, detail=True):
    ex = M.EXTERIOR
    W, D = M.SITE["width"], M.SITE["depth"]
    # sols
    v.fill(c, *ex["parking"], fill=HexColor("#ece9e3"))
    for q in ex["entry_path"]:
        v.fill(c, *q, fill=HexColor("#e6dccb"))
    v.fill(c, 7.0, 5.5, 8.8, 25.5, fill=HexColor("#eeebe4"))
    v.fill(c, *ex["terrace"], fill=HexColor("#e9dccb"))
    v.fill(c, 7.0, 25.5, 8.8, 27.8, fill=HexColor("#e9dccb"))
    v.fill(c, *ex["garden"], fill=HexColor("#dfe8d4"))
    v.fill(c, 8.3, 4.5, 8.8, 25.0, fill=HexColor("#d3e0c5"))
    wf = ex["water_feature"]
    v.fill(c, *wf, fill=HexColor("#cfe1ea"), stroke=BLUE, w=0.15)
    if detail:
        c.setStrokeColor(MID); lw(c, 0.08)
        y = 5.8
        while y < 25.2:
            v.fill(c, 7.2, y, 7.9, y + 0.5, stroke=MID, w=0.08); y += 0.8
        for q in ex["parking_places"]:
            v.fill(c, *q, stroke=GREY, w=0.12)
            px, py = v.p((q[0] + q[2]) / 2, (q[1] + q[3]) / 2)
            text(c, px, py - 0.8, "P", 3.0, "Inter-SemiBold", MID, "c")
        y = 25.7
        c.setStrokeColor(HexColor("#cdb89a")); lw(c, 0.06)
        while y < 27.8:
            v.line(c, 0.2, y, 8.8, y); y += 0.14
    # clôtures
    for (x1, y1, x2, y2) in [(8.8, 0.2, 9.0, 29.8), (0.0, 0.2, 0.2, 5.5), (0.0, 25.5, 0.2, 29.8), (0.0, 29.8, 9.0, 30.0),
                             (0.0, 0.0, 0.3, 0.25), (5.3, 0.0, 7.6, 0.25), (8.7, 0.0, 9.0, 0.25)]:
        v.fill(c, x1, y1, x2, y2, fill=HexColor("#8b8a86"))
    # portail télescopique + portillon
    cg, pg = ex["car_gate"], ex["ped_gate"]
    c.setStrokeColor(INK); lw(c, 0.35)
    v.line(c, cg["x1"], 0.11, cg["x2"], 0.11)
    dash(c, True, (1, 0.7)); lw(c, 0.15)
    for k in range(3):
        v.line(c, 5.4, 0.35 + k * 0.08, 7.3, 0.35 + k * 0.08)
    dash(c, False)
    lw(c, 0.3); v.line(c, pg["x1"], 0.12, pg["x1"], 1.2)
    c.setStrokeColor(GREY); lw(c, 0.12)
    cx, cy = v.p(pg["x1"], 0.12)
    c.arc(cx - 1.1 * v.k, cy - 1.1 * v.k, cx + 1.1 * v.k, cy + 1.1 * v.k, 0, 90)
    # arbres
    for (x, y, h, kind) in ex["trees"]:
        px, py = v.p(x, y)
        r = {"palmier": 1.8, "flamboyant": 1.9, "frangipanier": 1.0, "bananier": 1.0, "bambou": 0.5}[kind] * v.k
        c.setStrokeColor(GREEN); c.setFillColor(Color(0.31, 0.48, 0.23, alpha=0.12)); lw(c, 0.15)
        c.circle(px, py, r, fill=1, stroke=1)
        c.setFillColor(GREEN); c.circle(px, py, 0.4, fill=1, stroke=0)


def draw_level(c, v: PlanView, level, furniture=False, labels=True, light=False, room_fill=False, hide_doors=False):
    cut = CUT[level]
    ffl = M.LEVELS[level]["ffl"]
    # fonds de pièces
    if room_fill:
        for r in M.rooms_on(level):
            col = {"parquet": HexColor("#ead9c2"), "porcelaine": HexColor("#f1ede6"), "marbre": HexColor("#f4f2ee"), "pierre": HexColor("#e5ded2"),
                   "béton": HexColor("#dddbd7"), "bois": HexColor("#ead9c2"), "galets": HexColor("#dfe8d4"), "bois composite": HexColor("#e9dccb"),
                   "dalles sur plots": HexColor("#e4e1db"), "gravillons": HexColor("#e8e6e1")}.get(r.floor, white)
            for q in r.rects:
                v.fill(c, *q, fill=col)
    # escaliers
    draw_stairs(c, v, level, light)
    if level == "RDC":
        # projection de l'étage (porte-à-faux) et du balcon
        c.setStrokeColor(GREY); lw(c, 0.15); dash(c, True, (2, 1))
        v.fill(c, M.UP["x1"], M.UP["y1"], M.UP["x2"], M.GF["y1"], stroke=GREY, w=0.15)
        v.fill(c, M.BALCONY["x1"], M.BALCONY["y1"], M.BALCONY["x2"], M.BALCONY["y2"], stroke=GREY, w=0.15)
        dash(c, False)
        px, py = v.p(6.2, 4.75)
        text(c, px, py, "Porte-à-faux étage au-dessus", 1.6, "Inter", GREY, "c")
        px, py = v.p(6.2, 26.25)
        text(c, px, py, "Balcon au-dessus", 1.6, "Inter", GREY, "c")
    if level == "R+1":
        p = M.PATIO
        c.setStrokeColor(GREY); lw(c, 0.12)
        v.line(c, p["x1"], p["y1"], p["x2"], p["y2"]); v.line(c, p["x1"], p["y2"], p["x2"], p["y1"])
    # mobilier
    if furniture:
        draw_furniture(c, v, level)
    # murs coupés
    for kind, (x1, y1, x2, y2) in walls_cut(level):
        if kind == "glass":
            c.setStrokeColor(GLASS if not light else MID); lw(c, 0.18)
            if (x2 - x1) > (y2 - y1):
                v.line(c, x1, y1 + 0.03, x2, y1 + 0.03); v.line(c, x1, y2 - 0.03, x2, y2 - 0.03)
            else:
                v.line(c, x1 + 0.03, y1, x1 + 0.03, y2); v.line(c, x2 - 0.03, y1, x2 - 0.03, y2)
            continue
        if kind == "parapet_low":
            v.fill(c, x1, y1, x2, y2, fill=HexColor("#cfcdc8"), stroke=GREY, w=0.12)
            continue
        col = WALL if kind in ("ext", "party", "parapet") else WALL_INT
        if light:
            col = HexColor("#9e9c98") if kind in ("ext", "party", "parapet") else HexColor("#c2c0bb")
        v.fill(c, x1, y1, x2, y2, fill=col)
    # ouvertures
    for o in M.openings_on(level):
        draw_opening(c, v, o, cut, light, hide_doors)
    # étiquettes
    if labels:
        for r in M.rooms_on(level):
            room_label(c, v, r, furniture)


def draw_stairs(c, v, level, light=False):
    st = M.STAIR
    col = GREY if not light else MID
    c.setStrokeColor(col); lw(c, 0.12)
    if level in ("RDC", "R+1"):
        for i in range(10):
            y = st["y1"] + i * st["going"]
            v.line(c, 1.45, y, 2.6, y)
        for j in range(10):
            y = 16.3 - j * st["going"]
            v.line(c, 0.2, y, 1.3, y)
        v.fill(c, 0.2, 16.3, 2.6, 17.5, stroke=col, w=0.12)
        # ligne de foulée / flèche de montée
        c.setStrokeColor(INK); lw(c, 0.2)
        v.line(c, 2.03, st["y1"] + 0.1, 2.03, 16.6); v.line(c, 2.03, 16.6, 0.75, 16.6); v.line(c, 0.75, 16.6, 0.75, 13.9)
        ax, ay = v.p(0.75, 13.9)
        p = c.beginPath(); p.moveTo(ax - 1.2, ay - 0.6); p.lineTo(ax, ay); p.lineTo(ax - 1.2, ay + 0.6); c.drawPath(p, stroke=1, fill=0)
        sx, sy = v.p(2.03, st["y1"] + 0.1)
        c.setFillColor(INK); c.circle(sx, sy, 0.5, fill=1, stroke=0)
        text(c, sx + 1.2, sy - 2.6, "M", 1.8, "Inter-SemiBold", INK)
        text(c, *(lambda p: (p[0] + 4, p[1] + 1.0))(v.p(1.95, 15.0)), "20 × 17 cm / 28 cm", 1.4, "Inter", GREY, "c")
        # trait de coupe de l'escalier
        c.setStrokeColor(INK); lw(c, 0.18)
        v.line(c, 1.45, 15.4, 2.6, 15.0)
    elif level == "TT":
        v.fill(c, 0.2, 13.8, 2.6, 17.5, stroke=col, w=0.12)
        for j in range(10):
            y = 16.3 - j * st["going"]
            v.line(c, 0.2, y, 1.3, y)


def draw_opening(c, v, o, cut, light, hide_doors=False):
    ax = o.axis
    ffl = M.LEVELS[o.level]["ffl"]
    zs, zh = ffl + o.sill, ffl + o.head
    stroke = INK if not light else GREY
    a1, a2 = (o.x1, o.x2) if ax == "x" else (o.y1, o.y2)
    t1, t2 = (o.y1, o.y2) if ax == "x" else (o.x1, o.x2)
    tm = (t1 + t2) / 2

    def L(a, t, b, u):   # ligne dans le repère (axe, travers)
        if ax == "x":
            v.line(c, a, t, b, u)
        else:
            v.line(c, t, a, u, b)

    c.setStrokeColor(stroke)
    if o.kind in ("window", "glazed", "slider"):
        if zs > cut:          # imposte haute : traits interrompus
            lw(c, 0.15); dash(c, True, (1, 0.7)); L(a1, tm, a2, tm); dash(c, False)
            return
        lw(c, 0.12)
        L(a1, t1, a2, t1); L(a1, t2, a2, t2)
        L(a1, t1, a1, t2); L(a2, t1, a2, t2)
        c.setStrokeColor(GLASS if not light else MID); lw(c, 0.25)
        if o.kind == "slider":
            mid = (a1 + a2) / 2
            L(a1, tm - 0.03, mid + 0.1, tm - 0.03); L(mid - 0.1, tm + 0.03, a2, tm + 0.03)
        else:
            L(a1, tm, a2, tm)
        if o.sill > 0.2:
            c.setStrokeColor(stroke); lw(c, 0.1); L(a1, t1 - 0.06 if o.code.startswith("F") else t1, a2, t1 - 0.06)
    elif o.kind == "door" and not hide_doors:
        w = a2 - a1
        hinge = a1 if o.hinge == "a" else a2
        tip_t = (t2 if o.swing > 0 else t1) + o.swing * w
        base_t = t2 if o.swing > 0 else t1
        lw(c, 0.25); L(hinge, base_t, hinge, tip_t)
        other = a2 if o.hinge == "a" else a1
        lw(c, 0.1); c.setStrokeColor(GREY)
        # arc d'ouverture (approximé par segments)
        pts = []
        for k in range(13):
            ang = math.pi / 2 * k / 12
            da = math.cos(ang) * w * (1 if other > hinge else -1)
            dt = math.sin(ang) * w * o.swing
            pts.append((hinge + da, base_t + dt))
        for (p1, p2) in zip(pts, pts[1:]):
            L(p1[0], p1[1], p2[0], p2[1])
    elif o.kind == "pivot" and not hide_doors:
        w = a2 - a1
        piv = a1 + (0.25 * w if o.hinge == "a" else 0.75 * w)
        lw(c, 0.3)
        L(piv, tm - 0.25 * w * o.swing, piv, tm + 0.75 * w * o.swing)
        c.setStrokeColor(GREY); lw(c, 0.1); dash(c, True, (0.8, 0.6))
        pts = []
        for k in range(13):
            ang = math.pi / 2 * k / 12
            pts.append((piv + math.cos(ang) * 0.75 * w, tm + math.sin(ang) * 0.75 * w * o.swing))
        for (p1, p2) in zip(pts, pts[1:]):
            L(p1[0], p1[1], p2[0], p2[1])
        dash(c, False)
        if o.code == "P09":
            c.setStrokeColor(GLASS); lw(c, 0.25); L(a1, tm, a2, tm)
    elif o.kind == "slider" and not hide_doors:
        pass


def room_label(c, v, r, compact=False):
    big = max(r.rects, key=lambda q: (q[2] - q[0]) * (q[3] - q[1]))
    x, y = (big[0] + big[2]) / 2, (big[1] + big[3]) / 2
    if r.code == "R13":
        x, y = 3.5, 23.4
    if r.code == "E08":
        x, y = 4.6, 22.3
    if r.code in ("R10", "E09", "T01"):
        x, y = 2.05, 15.0
        return
    px, py = v.p(x, y)
    small = (big[2] - big[0]) < 1.7 or (big[3] - big[1]) < 1.7
    size = 1.75 if small else 2.15
    name = r.name if not small else r.name.replace("SdB ", "SdB\n")
    lines = name.split("\n")
    yy = py + (1.6 if not compact else 3.2)
    for ln in lines:
        text(c, px, yy, ln, size, "Inter-SemiBold", INK, "c"); yy -= size * 1.15
    text(c, px, yy - 0.2, f"{fmt(r.area)} m²", size * 0.9, "Inter", BRONZE, "c")
    if not small and not compact:
        hsp = M.LEVELS[r.level]["ceiling"]
        text(c, px, yy - 2.6, f"{r.floor} · HSP {fmt(hsp)}" if r.category != "exterieur" else r.floor, 1.5, "Inter", GREY, "c")


FURN_STYLE = {"rug": None}


def draw_furniture(c, v, level):
    c.setStrokeColor(HexColor("#8f8d88")); lw(c, 0.1)
    for code, label, lvl, x1, y1, x2, y2, h, rot in M.FURNITURE:
        if lvl != level:
            continue
        if code == "rug":
            c.setFillColor(HexColor("#f0e8dc")); v.fill(c, x1, y1, x2, y2, fill=HexColor("#efe7da"), stroke=HexColor("#cfc4b4"), w=0.08)
            continue
        fill = {"bed160": HexColor("#ffffff"), "bed180": HexColor("#ffffff"), "plant": HexColor("#dfe8d4"), "planter": HexColor("#dfe8d4")}.get(code, HexColor("#f7f6f3"))
        if code in ("island", "counter", "tall", "vanity", "vanity2", "media", "wardrobe", "closet", "sideboard", "bbq"):
            fill = HexColor("#e6e2db")
        if code == "plant":
            px, py = v.p((x1 + x2) / 2, (y1 + y2) / 2)
            c.setFillColor(HexColor("#dfe8d4")); c.setStrokeColor(GREEN); c.circle(px, py, (x2 - x1) * v.k * 0.6, fill=1, stroke=1)
            c.setStrokeColor(HexColor("#8f8d88"))
            continue
        v.fill(c, x1, y1, x2, y2, fill=fill, stroke=HexColor("#8f8d88"), w=0.1)
        if code in ("bed160", "bed180"):
            hw = rot == 0
            for k in range(2):
                py1 = y1 + 0.12 + k * (y2 - y1 - 0.24) / 2
                xx1, xx2 = (x1 + 0.12, x1 + 0.5) if hw else (x2 - 0.5, x2 - 0.12)
                v.fill(c, xx1, py1 + 0.03, xx2, py1 + (y2 - y1 - 0.24) / 2 - 0.03, stroke=HexColor("#8f8d88"), w=0.08)
            xx = x1 + 0.75 if hw else x2 - 0.75
            v.line(c, xx, y1, xx, y2)
        elif code in ("table", "outdoor_table"):
            n = max(2, int((x2 - x1) / 0.65))
            for side in (-1, 1):
                for k in range(n):
                    cx = x1 + (x2 - x1) * (k + 0.5) / n
                    cy = (y1 - 0.3) if side < 0 else (y2 + 0.3)
                    v.fill(c, cx - 0.2, cy - 0.2, cx + 0.2, cy + 0.2, fill=white, stroke=HexColor("#8f8d88"), w=0.08)
        elif code in ("shower",):
            v.line(c, x1, y1, x2, y2); v.line(c, x1, y2, x2, y1)
        elif code == "wc":
            px, py = v.p((x1 + x2) / 2, (y1 + y2) / 2)
            c.ellipse(px - (y2 - y1) * v.k * 0.35, py - (x2 - x1) * v.k * 0.3, px + (y2 - y1) * v.k * 0.35, py + (x2 - x1) * v.k * 0.3)
        elif code in ("island",):
            for k in range(3):
                px, py = v.p((x1 + x2) / 2, y1 + 0.3 + k * 0.8)
                c.circle(px, py, 1.0)


# ============================================================================ éléments symboliques (technique)
def sym_downlight(c, color=INK, s=1.0):
    c.setStrokeColor(color); c.setFillColor(white); lw(c, 0.15)
    c.circle(0, 0, 1.0 * s, fill=1, stroke=1); c.line(-0.7 * s, -0.7 * s, 0.7 * s, 0.7 * s); c.line(-0.7 * s, 0.7 * s, 0.7 * s, -0.7 * s)


def sym_pendant(c, color=INK, s=1.0):
    c.setStrokeColor(color); c.setFillColor(color); lw(c, 0.15); c.circle(0, 0, 1.0 * s, fill=1, stroke=1)


def sym_strip(c, color=ORANGE, s=1.0):
    c.setStrokeColor(color); lw(c, 0.5); c.line(-2.5, 0, 2.5, 0)


def sym_wall(c, color=INK, s=1.0):
    c.setStrokeColor(color); c.setFillColor(color); lw(c, 0.15)
    p = c.beginPath(); p.moveTo(-1.1, -0.6); p.lineTo(1.1, -0.6); p.lineTo(0, 0.9); p.close(); c.drawPath(p, fill=1, stroke=1)


def sym_uplight(c, color=GREEN, s=1.0):
    c.setStrokeColor(color); c.setFillColor(white); lw(c, 0.2); c.circle(0, 0, 0.9, fill=1, stroke=1); c.setFillColor(color); c.circle(0, 0, 0.35, fill=1, stroke=0)


def sym_switch(c, color=INK, s=1.0):
    c.setStrokeColor(color); lw(c, 0.15); c.setFillColor(white); c.circle(0, 0, 0.55, fill=1, stroke=1); c.line(0.4, 0.4, 1.2, 1.2)


def sym_socket(c, color=INK, s=1.0):
    c.setStrokeColor(color); lw(c, 0.15); c.arc(-0.9, -0.9, 0.9, 0.9, 0, 180); c.line(-0.9, 0, 0.9, 0); c.line(0, 0.9, 0, 1.4)


def sym_rj45(c, color=BLUE, s=1.0):
    c.setStrokeColor(color); c.setFillColor(color); lw(c, 0.15)
    p = c.beginPath(); p.moveTo(-0.9, -0.7); p.lineTo(0.9, -0.7); p.lineTo(0, 0.8); p.close(); c.drawPath(p, fill=0, stroke=1)
    text(c, 0, -0.45, "R", 0.9, "Inter-Bold", color, "c")


def sym_power(c, color=RED, s=1.0):
    c.setStrokeColor(color); c.setFillColor(color); lw(c, 0.15); c.rect(-0.9, -0.6, 1.8, 1.2, fill=0, stroke=1); c.line(-0.9, -0.6, 0.9, 0.6)


def sym_smoke(c, color=RED, s=1.0):
    c.setStrokeColor(color); lw(c, 0.15); c.setFillColor(white); c.circle(0, 0, 0.9, fill=1, stroke=1); text(c, 0, -0.45, "DF", 0.9, "Inter-Bold", color, "c")


def sym_cam(c, color=VIOLET, s=1.0):
    c.setStrokeColor(color); c.setFillColor(color); lw(c, 0.15)
    p = c.beginPath(); p.moveTo(-1, -0.5); p.lineTo(0.6, -0.5); p.lineTo(1.2, 0.0); p.lineTo(0.6, 0.5); p.lineTo(-1, 0.5); p.close(); c.drawPath(p, fill=1, stroke=0)


def sym_alarm(c, color=VIOLET, s=1.0):
    c.setStrokeColor(color); lw(c, 0.15); c.setFillColor(white)
    p = c.beginPath(); p.moveTo(0, 0); p.lineTo(-1.2, 1.0); p.lineTo(1.2, 1.0); p.close(); c.drawPath(p, fill=1, stroke=1)


def sym_split(c, color=CYAN, s=1.0):
    c.setStrokeColor(color); c.setFillColor(HexColor("#d9eef5")); lw(c, 0.2); c.rect(-2.0, -0.6, 4.0, 1.2, fill=1, stroke=1)
    text(c, 0, -0.45, "CLIM", 0.9, "Inter-Bold", color, "c")


def sym_fan(c, color=CYAN, s=1.0):
    c.setStrokeColor(color); lw(c, 0.2); c.setFillColor(white); c.circle(0, 0, 1.6, fill=1, stroke=1)
    for a in (90, 210, 330):
        r = math.radians(a); c.line(0, 0, 1.4 * math.cos(r), 1.4 * math.sin(r))


def sym_vmc(c, color=GREEN, s=1.0):
    c.setStrokeColor(color); lw(c, 0.2); c.setFillColor(white); c.rect(-0.9, -0.9, 1.8, 1.8, fill=1, stroke=1); c.line(-0.9, -0.9, 0.9, 0.9); c.line(-0.9, 0.9, 0.9, -0.9)


def sym_fixture(c, color=BLUE, s=1.0):
    c.setStrokeColor(color); c.setFillColor(color); c.circle(0, 0, 0.6, fill=1, stroke=0)


def sym_stack(c, color=HexColor("#7a5a2a"), s=1.0):
    c.setStrokeColor(color); c.setFillColor(white); lw(c, 0.3); c.circle(0, 0, 1.2, fill=1, stroke=1); c.setFillColor(color); c.circle(0, 0, 0.5, fill=1, stroke=0)


def sym_drain(c, color=BLUE, s=1.0):
    c.setStrokeColor(color); lw(c, 0.2); c.setFillColor(white); c.rect(-1.0, -1.0, 2.0, 2.0, fill=1, stroke=1); c.line(-1, 0, 1, 0); c.line(0, -1, 0, 1)


def sym_manhole(c, color=HexColor("#7a5a2a"), s=1.0):
    c.setStrokeColor(color); lw(c, 0.25); c.setFillColor(HexColor("#efe4d2")); c.rect(-1.3, -1.3, 2.6, 2.6, fill=1, stroke=1); text(c, 0, -0.5, "R", 1.3, "Inter-Bold", color, "c")


def sym_board(c, color=RED, s=1.0):
    c.setStrokeColor(color); c.setFillColor(color); c.rect(-1.6, -0.8, 3.2, 1.6, fill=1, stroke=0)


def put(c, v, x, y, fn, color=None):
    px, py = v.p(x, y)
    c.saveState(); c.translate(px, py)
    fn(c, color) if color is not None else fn(c)
    c.restoreState()


def tag(c, v, x, y, s, color=INK, size=1.5, dx=1.6, dy=0.3):
    px, py = v.p(x, y)
    text(c, px + dx, py + dy, s, size, "Inter-Medium", color)


# ============================================================================ planches
def setup(c, size=A3L):
    c.setPageSize(size)
    c.saveState(); c.scale(MM, MM)


def done(c):
    c.restoreState(); c.showPage()


def sheet_A01(c):
    setup(c)
    sheet_frame(c, "A01", "Plan de situation", "Indicative", north_angle=90,
                legend=[("fill", "Parcelle du projet (9,00 × 30,00 m)", SAND), ("fill", "Îlot bâti voisin (schématique)", HexColor("#e4e1db")), ("fill", "Voirie", HexColor("#cfcdc8")), ("fill", "Espace vert", HexColor("#dfe8d4"))],
                notes=["Plan de principe : la localisation exacte (commune, lotissement, n° de lot, ACD / titre foncier) doit être reportée à partir de l'extrait cadastral et du certificat d'urbanisme.",
                       "Hypothèse d'orientation : voie de desserte au nord de la parcelle, limites latérales est-ouest.",
                       "Les réseaux (CIE, SODECI, ONAS) et la largeur réelle de la voie sont à confirmer par un relevé topographique."])
    # quartier schématique : îlots 9 m × 30 m en bande
    ox, oy, k = 30, 40, 2.0      # 1 m = 2 mm (1/500)
    c.setFillColor(HexColor("#f2f0ec")); c.rect(20, 20, 312, 260, fill=1, stroke=0)
    c.setFillColor(HexColor("#cfcdc8"))
    for yy in (120, 196):
        c.rect(20, yy, 312, 14, fill=1, stroke=0)      # voies est-ouest
    c.rect(150, 20, 14, 260, fill=1, stroke=0)          # voie nord-sud
    lots = []
    for row, ybase in enumerate((134, 54)):
        for i in range(-6, 8):
            x = 160 + i * 18.0 + (14 if i >= 0 else -4)
            if 20 < x < 320:
                lots.append((x, ybase, 18, 60))
    for (x, y, w, h) in lots:
        c.setFillColor(HexColor("#e4e1db")); c.setStrokeColor(white); lw(c, 0.4); c.rect(x, y, w, h, fill=1, stroke=1)
        c.setFillColor(HexColor("#d4cfc6")); c.rect(x + 2, y + 10, w - 4, h - 22, fill=1, stroke=0)
    # parcelle projet
    px, py = 160 + 1 * 18 + 14, 134
    c.setFillColor(SAND); c.setStrokeColor(RED); lw(c, 0.6); c.rect(px, py, 18, 60, fill=1, stroke=1)
    c.setFillColor(BRONZE); c.rect(px + 0.4, py + 10, 14, 40, fill=1, stroke=0)
    text(c, px + 9, py + 62, "PROJET", 2.6, "Inter-Bold", RED, "c")
    text(c, px + 22, py + 30, "Parcelle 270 m²", 2.0, "Inter-Medium", INK)
    # espaces verts
    c.setFillColor(HexColor("#dfe8d4")); c.rect(22, 212, 120, 60, fill=1, stroke=0); c.rect(170, 212, 150, 60, fill=1, stroke=0)
    text(c, 80, 240, "Zone verte / équipements (indicatif)", 2.2, "Inter", GREEN, "c")
    text(c, 240, 202, "VOIE DE DESSERTE (largeur à confirmer)", 2.2, "Inter-Medium", GREY, "c")
    text(c, 240, 126, "VOIE SECONDAIRE", 2.2, "Inter-Medium", GREY, "c")
    text(c, 157, 160, "VOIE", 2.2, "Inter-Medium", GREY, "c", rot=90)
    c.setFillColor(white); c.rect(24, 24, 120, 22, fill=1, stroke=0)
    text(c, 28, 40, "ABIDJAN — CÔTE D'IVOIRE", 3.0, "Inter-Bold", INK)
    text(c, 28, 34, "Commune / quartier : à préciser par le maître d'ouvrage", 2.1, "Inter", GREY)
    text(c, 28, 29, "Latitude ≈ 5,3° N · climat tropical humide (Aw/Am)", 2.1, "Inter", GREY)
    scale_bar(c, 230, 30, 2.0 * 5, 5, "Échelle graphique (1 graduation = 5 m)")
    north_arrow(c, 310, 255, 90)
    # la rue est au nord : la façade de la parcelle donne sur la voie supérieure → note
    text(c, px + 9, py + 64.5 + 3, "▲ accès", 2.0, "Inter-Medium", RED, "c")
    done(c)


def sheet_A02(c):
    setup(c)
    s = M.surfaces()
    sheet_frame(c, "A02", "Plan de masse et implantation", "1/100", north_angle=180,
                legend=[("fill", "Emprise bâtie RDC", HexColor("#4a4a4c")), ("dash", "Projection étage (porte-à-faux) / balcon", GREY),
                        ("dash", "Reculs réglementaires (hypothèses)", RED), ("fill", "Espaces verts / pleine terre", HexColor("#dfe8d4")),
                        ("fill", "Stationnement 2 places (pavés drainants)", HexColor("#ece9e3")), ("sym", "Regard / raccordement réseaux", None, sym_manhole)],
                notes=[f"Surface parcelle : 270,00 m² · emprise au sol : {fmt(s['emprise_sol'])} m² (CES {fmt(s['ces'] * 100, 1)} % ; {fmt(s['ces_avec_porte_a_faux'] * 100, 1)} % avec porte-à-faux).",
                       f"Surface de plancher estimée : {fmt(s['sdp_total'])} m² (COS ≈ {fmt(s['cos'], 2)}). Hypothèses réglementaires à confirmer : CES ≤ 60 %, recul voie ≥ 4,00 m, recul fond ≥ 4,00 m, mitoyenneté côté ouest, recul est ≥ 2,00 m.",
                       "Altitude du RDC fini : +0,30 m / TN (protection contre le ruissellement des fortes pluies). Pente des sols extérieurs ≥ 1 % vers caniveaux.",
                       "Citerne enterrée 10 m³ sous parking (réserve + récupération des eaux pluviales pour arrosage)."])
    v = PlanView(28, 120, 10)
    draw_site(c, v)
    # emprise
    v.fill(c, M.GF["x1"], M.GF["y1"], M.GF["x2"], M.GF["y2"], fill=HexColor("#4a4a4c"))
    v.fill(c, M.PATIO["x1"], M.PATIO["y1"], M.PATIO["x2"], M.PATIO["y2"], fill=HexColor("#dfe8d4"))
    px, py = v.p(1.4, 18.9); text(c, px, py - 0.6, "patio", 1.7, "Inter", GREEN, "c")
    c.setStrokeColor(GREY); dash(c, True, (2, 1)); lw(c, 0.2)
    v.fill(c, M.UP["x1"], M.UP["y1"], M.UP["x2"], M.GF["y1"], stroke=GREY, w=0.2)
    v.fill(c, *[M.BALCONY[k] for k in ("x1", "y1", "x2", "y2")], stroke=GREY, w=0.2)
    # reculs
    c.setStrokeColor(RED); lw(c, 0.25); dash(c, True, (2.5, 1.2))
    v.line(c, 0, M.RULES["front_setback_min"], 9, M.RULES["front_setback_min"])
    v.line(c, 0, 30 - M.RULES["rear_setback_min"], 9, 30 - M.RULES["rear_setback_min"])
    v.line(c, 9 - M.RULES["side_setback_min"], 0, 9 - M.RULES["side_setback_min"], 30)
    dash(c, False)
    px, py = v.p(8.2, 4.0); text(c, px + 1, py + 0.8, "recul voie 4,00", 1.7, "Inter-Medium", RED)
    px, py = v.p(8.2, 26.0); text(c, px + 1, py + 0.8, "recul fond 4,00", 1.7, "Inter-Medium", RED)
    # limite parcelle
    c.setStrokeColor(RED); lw(c, 0.5); dash(c, True, (4, 1, 0.6, 1))
    v.fill(c, 0, 0, 9, 30, stroke=RED, w=0.5); dash(c, False)
    px, py = v.p(3.5, 15.5); text(c, px, py + 2, "VILLA AURA", 3.0, "Inter-Bold", white, "c")
    text(c, px, py - 1.5, "R+1 + toit-terrasse", 1.9, "Inter", HexColor("#dddddd"), "c")
    text(c, px, py - 4.4, "RDC +0,30 · acrotère +8,20 · édicule +9,90", 1.7, "Inter", HexColor("#cccccc"), "c")
    # cotes
    x_top = v.p(9, 0)[1]
    chain_h(c, [0, 4.0, 5.5, 25.5, 27.0, 30.0], v, 9.0, x_top + 8, x_top)
    dim_h(c, v.p(9, 0)[0], v.p(9, 30)[0], x_top + 14, x_top, "30,00")
    yb = v.p(0, 0)[1]
    chain_h(c, [0, 5.5, 25.5, 30], v, 0.0, yb - 8, yb, below=True)
    xl = v.p(0, 0)[0]
    chain_v(c, [0, 7.0, 9.0], v, 0, xl - 8, xl)
    dim_v(c, v.p(0, 0)[1], v.p(9, 0)[1], xl - 14, xl, "9,00")
    xr = v.p(0, 30)[0]
    chain_v(c, [0, 0.2, 6.8, 7.0, 8.8, 9.0], v, 30, xr + 8, xr, left=False)
    # accès
    px, py = v.p(2.8, -0.5); text(c, px, py - 2, "ACCÈS VÉHICULES", 1.8, "Inter-SemiBold", INK, "c", rot=90)
    px, py = v.p(8.15, -0.5); text(c, px, py - 2, "ACCÈS PIÉTON", 1.8, "Inter-SemiBold", INK, "c", rot=90)
    text(c, v.p(4.5, -1.6)[0] - 6, v.p(4.5, -1.6)[1], "VOIE PUBLIQUE (NORD)", 2.2, "Inter-SemiBold", GREY, "c", rot=90)
    # réseaux
    for (x, y, lab) in [(8.75, 0.1, "Compteurs CIE / SODECI"), (7.6, 0.8, "Raccordement EU/EV (réseau ONAS si existant)")]:
        put(c, v, x, y, sym_manhole); tag(c, v, x, y, lab, INK, 1.5, -2, -4.5)
    cs = M.EXTERIOR["cistern"]
    c.setStrokeColor(BLUE); dash(c, True, (1, 0.8)); v.fill(c, *cs, stroke=BLUE, w=0.2); dash(c, False)
    px, py = v.p((cs[0] + cs[2]) / 2, (cs[1] + cs[3]) / 2); text(c, px, py, "Citerne 10 m³", 1.6, "Inter", BLUE, "c")
    sp = M.EXTERIOR["septic"]
    c.setStrokeColor(HexColor("#7a5a2a")); dash(c, True, (1, 0.8)); v.fill(c, *sp, stroke=HexColor("#7a5a2a"), w=0.2); dash(c, False)
    px, py = v.p((sp[0] + sp[2]) / 2, (sp[1] + sp[3]) / 2); text(c, px, py, "Variante : fosse + épandage", 1.4, "Inter", HexColor("#7a5a2a"), "c")
    # altitudes
    for (x, y, t) in [(3.0, 3.0, "TN ±0,00"), (5.0, 15.0, "RDC +0,30"), (4.0, 27.0, "Terrasse +0,28"), (4.0, 29.0, "Jardin +0,05")]:
        px, py = v.p(x, y); level_mark(c, px, py, t)
    scale_bar(c, 30, 30, 10, 5, "Échelle graphique — 1/100 en A3")
    # tableau
    tx, ty = 230, 70
    rows = [("Surface parcelle", "270,00 m²"), ("Emprise au sol (RDC)", f"{fmt(s['emprise_sol'])} m²"), ("CES", f"{fmt(s['ces'] * 100, 1)} %"),
            ("Surface de plancher totale", f"{fmt(s['sdp_total'])} m²"), ("Espaces libres", f"{fmt(s['espaces_libres'])} m²"), ("Toit-terrasse utile", f"{fmt(s['toit_terrasse_utile'])} m²")]
    c.setFillColor(CREAM); c.rect(tx - 3, ty - 3 - len(rows) * 5, 104, len(rows) * 5 + 10, fill=1, stroke=0)
    text(c, tx, ty + 2, "INDICATEURS D'IMPLANTATION", 2.2, "Inter-SemiBold", INK)
    for i, (a, b) in enumerate(rows):
        text(c, tx, ty - 4 - i * 5, a, 2.0, "Inter", INK); text(c, tx + 98, ty - 4 - i * 5, b, 2.0, "Inter-SemiBold", BRONZE, "r")
    done(c)


def _plan_sheet(c, level, num, title, notes, legend=None):
    setup(c)
    sheet_frame(c, num, title, "1/100", north_angle=180, legend=legend or [
        ("fill", "Maçonnerie / béton coupé (ép. 20)", WALL), ("fill", "Cloison (ép. 10)", WALL_INT), ("line", "Vitrage fixe / menuiserie", GLASS, 0.4),
        ("dash", "Éléments en projection / au-dessus", GREY), ("sym", "Repère de niveau fini", None, lambda c, col=None: c.circle(0, 0, 1.2))], notes=notes)
    v = PlanView(28, 112, 10)
    draw_site(c, v, detail=(level == "RDC"))
    if level == "R+1":
        # vide sur parking & jardin en grisé
        pass
    draw_level(c, v, level)
    # ligne de coupe
    section_markers(c, v, level)
    # cotes extérieures
    xt = v.p(9.0, 0)[1]
    xb = v.p(0.0, 0)[1]
    if level == "RDC":
        east = [5.5, 7.0, 9.4, 11.3, 12.1, 14.3, 16.5, 16.9, 17.8, 18.7, 21.0, 21.9, 24.9, 25.5]
        chain_h(c, east, v, 7.0, xt + 6, v.p(7.0, 0)[1])
        chain_h(c, [0, 5.5, 25.5, 30.0], v, 7.0, xt + 12, v.p(7.0, 0)[1])
        inner = [5.5, 5.7, 9.9, 10.0, 12.5, 12.6, 13.8, 17.5, 17.6, 20.2, 20.3, 25.3, 25.5]
        chain_h(c, inner, v, 0.0, xb - 7, xb, below=True)
        north = [0, 0.7, 3.1, 3.9, 5.3, 5.4, 6.6, 7.0]
        chain_v(c, north, v, 5.5, v.p(0, 0)[0] - 7, v.p(0, 5.5)[0])
        chain_v(c, [0, 7.0, 9.0], v, 5.5, v.p(0, 0)[0] - 14, v.p(0, 5.5)[0])
        chain_v(c, [0, 0.2, 2.6, 2.7, 6.8, 7.0], v, 19.0, v.p(0, 30)[0] + 6, v.p(0, 25.5)[0], left=False)
        chain_v(c, [0.2, 3.6, 3.7, 6.8], v, 6.3, v.p(0, 6.3)[0], None)
        marks = [(6.3, 6.3, "+0,30"), (6.2, 24.7, "+0,30"), (1.4, 19.6, "+0,12"), (3.0, 2.5, "±0,00"), (4.0, 26.6, "+0,28")]
    else:
        east = [4.0, 5.6, 7.6, 10.0, 13.0, 15.0, 17.6, 19.0, 21.4, 25.5, 27.0]
        chain_h(c, east, v, 7.0, xt + 6, v.p(7.0, 0)[1])
        chain_h(c, [0, 4.0, 25.5, 27.0, 30.0], v, 7.0, xt + 12, v.p(7.0, 0)[1])
        inner = [4.0, 4.55, 9.0, 9.1, 12.5, 12.6, 13.8, 17.5, 17.6, 20.2, 20.3, 25.3, 25.5, 27.0]
        chain_h(c, inner, v, 0.0, xb - 7, xb, below=True)
        chain_v(c, [0, 0.45, 3.35, 3.95, 6.55, 7.0], v, 4.0, v.p(0, 0)[0] - 7, v.p(0, 4.0)[0])
        chain_v(c, [0, 7.0, 9.0], v, 4.0, v.p(0, 0)[0] - 14, v.p(0, 4.0)[0])
        chain_v(c, [0, 0.2, 2.6, 2.7, 4.5, 4.6, 6.8, 7.0], v, 16.0, v.p(0, 30)[0] + 6, v.p(0, 16.0)[0], left=False)
        chain_v(c, [0.2, 3.6, 3.7, 6.8], v, 5.2, v.p(0, 5.2)[0], None)
        marks = [(6.3, 12.9, "+3,70"), (6.2, 24.7, "+3,70"), (3.5, 26.3, "+3,68")]
    for (x, y, t) in marks:
        px, py = v.p(x, y); level_mark(c, px, py, t)
    scale_bar(c, 30, 28, 10, 5, "Échelle graphique — 1/100 en A3")
    done(c)


def section_markers(c, v, level):
    c.setStrokeColor(RED); lw(c, 0.3); dash(c, True, (5, 1, 1, 1))
    # AA : x = 2.0 (longitudinale), BB : y = 22.6 (transversale)
    v.line(c, 2.0, -0.5, 2.0, 30.5); v.line(c, -0.6, 22.6, 9.6, 22.6)
    dash(c, False)
    for (x, y, lab, dx, dy) in [(2.0, -1.2, "A", 0, 0), (2.0, 31.2, "A", 0, 0), (-1.2, 22.6, "B", 0, 0), (10.2, 22.6, "B", 0, 0)]:
        px, py = v.p(x, y)
        c.setFillColor(RED); c.circle(px, py, 2.0, fill=1, stroke=0)
        text(c, px, py - 0.8, lab, 2.4, "Inter-Bold", white, "c")


def sheet_A03(c):
    s = M.surfaces()
    _plan_sheet(c, "RDC", "A03", "Plan coté du rez-de-chaussée",
                [f"Surface utile RDC : {fmt(s['RDC']['habitable'])} m² (hors patio {fmt(next(r[2] for r in s['RDC']['rooms'] if r[0] == 'R11'))} m²).",
                 "RDC fini +0,30 / TN. Hauteur sous plafond 3,00 m (faux-plafond en lames bois au séjour).",
                 "Cuisine ouverte sur séjour, séparée du foyer par une double porte vitrée pivotante (P09) pour limiter le volume climatisé.",
                 "Patio à ciel ouvert : puits de lumière et tirage thermique ; sol drainant en galets, siphon EP Ø100.",
                 "Local technique sous l'escalier : TGBT, baie de brassage VDI, surpresseur ; porte EI30."])


def sheet_A04(c):
    s = M.surfaces()
    _plan_sheet(c, "R+1", "A04", "Plan coté de l'étage",
                [f"Surface utile étage : {fmt(s['R+1']['habitable'])} m² + balcon {fmt(9.9)} m².",
                 "Étage fini +3,70. Hauteur sous plafond 2,90 m. Porte-à-faux de 1,50 m sur le parking (dalle et poutres à dimensionner par le BET structure).",
                 "Façade nord : mur-rideau en retrait de 0,50 m dans le cadre monumental, ailettes verticales en aluminium anodisé bronze (brise-soleil + intimité).",
                 "Suite parentale de 42 m² avec dressing traversant, salle de bain (douche italienne, double vasque) et balcon sud de 9,9 m².",
                 "Garde-corps vitrés feuilletés 44.2 h = 1,10 m (balcon, trémie d'escalier, patio)."])


def sheet_A05(c):
    setup(c)
    sheet_frame(c, "A05", "Plan de toiture et toit-terrasse", "1/100", north_angle=180,
                legend=[("fill", "Terrasse accessible (lames composite / dalles sur plots)", HexColor("#e9dccb")), ("fill", "Zone technique (gravillons)", HexColor("#e8e6e1")),
                        ("fill", "Champ photovoltaïque", HexColor("#1d2f4f")), ("sym", "Évacuation EP (avaloir + trop-plein)", None, sym_drain),
                        ("line", "Sens de la pente (1,5 à 2 %)", BLUE, 0.3), ("fill", "Jardinières (jardin suspendu)", HexColor("#dfe8d4"))],
                notes=["Toiture-terrasse accessible : forme de pente 1,5–2 %, étanchéité bicouche élastomère SBS sous protection (dalles sur plots / lames composite), isolant PSE ou XPS ≥ 8 cm à valider (calcul thermique).",
                       "Relevés d'étanchéité ≥ 15 cm au-dessus de la protection ; trop-pleins sur chaque zone ; descentes EP Ø100 en façade est.",
                       f"Champ PV : {M.PV_FIELD['panels'][0] * M.PV_FIELD['panels'][1] // 2} modules ≈ {M.PV_FIELD['panels'][0] * M.PV_FIELD['panels'][1] // 2 * M.PV_FIELD['wp'] / 1000:.1f} kWc (extension possible en ombrière sur pergola).",
                       "Pergola bioclimatique à lames orientables motorisées (aluminium thermolaqué), LED intégrées. Charges des équipements (PV, CVC, jardinières, pergola) à intégrer dans la descente de charges."])
    v = PlanView(28, 125, 10)
    c.setStrokeColor(RED); lw(c, 0.4); dash(c, True, (4, 1, 0.6, 1)); v.fill(c, 0, 0, 9, 30, stroke=RED, w=0.4); dash(c, False)
    draw_site(c, v, detail=False)
    v.fill(c, 0, 4.0, 7.0, 25.5, fill=HexColor("#e8e6e1"))
    for r in M.rooms_on("TT"):
        col = {"dalles sur plots": HexColor("#ece7df"), "bois composite": HexColor("#e9dccb"), "gravillons": HexColor("#e8e6e1")}.get(r.floor, white)
        for q in r.rects:
            v.fill(c, *q, fill=col)
    # balcon (sous-jacent) et casquette
    c.setStrokeColor(GREY); lw(c, 0.15); dash(c, True, (2, 1)); v.fill(c, 0, 25.5, 7.0, 27.0, stroke=GREY, w=0.15); dash(c, False)
    pv = M.PV_FIELD; nx, ny = pv["panels"]; pw, pl = pv["panel"]; gx = (pv["x2"] - pv["x1"] - nx * pw) / max(1, nx - 1)
    for i in range(nx):
        for j in range(ny // 2):
            x1 = pv["x1"] + i * (pw + gx); y1 = pv["y1"] + j * 2.15
            v.fill(c, x1, y1, x1 + pw, y1 + 2.0, fill=HexColor("#1d2f4f"), stroke=white, w=0.1)
    # pergola
    pg = M.PERGOLA
    c.setStrokeColor(INK); lw(c, 0.3); v.fill(c, pg["x1"], pg["y1"], pg["x2"], pg["y2"], stroke=INK, w=0.3)
    lw(c, 0.08); c.setStrokeColor(GREY)
    y = pg["y1"] + 0.2
    while y < pg["y2"] - 0.2:
        v.line(c, pg["x1"], y, pg["x2"], y); y += pg["pitch"]
    # mobilier toit
    draw_furniture(c, v, "TT")
    draw_level(c, v, "TT", labels=False)
    # verrière
    sx = M.SKYLIGHT
    c.setStrokeColor(GLASS); lw(c, 0.3); v.fill(c, sx[0], sx[1], sx[2], sx[3], stroke=GLASS, w=0.3)
    v.line(c, sx[0], sx[1], sx[2], sx[3]); v.line(c, sx[0], sx[3], sx[2], sx[1])
    px, py = v.p(1.4, 15.6); text(c, px, py, "Verrière zénithale", 1.6, "Inter-Medium", BLUE, "c"); text(c, px, py - 2.2, "(toiture édicule +9,90, désenfumage)", 1.3, "Inter", BLUE, "c")
    p = M.PATIO; c.setStrokeColor(GREY); lw(c, 0.12); v.line(c, p["x1"], p["y1"], p["x2"], p["y2"]); v.line(c, p["x1"], p["y2"], p["x2"], p["y1"])
    px, py = v.p(1.4, 18.9); text(c, px, py, "VIDE PATIO", 1.6, "Inter-SemiBold", GREY, "c")
    for r in M.rooms_on("TT"):
        if r.code in ("T01",):
            continue
        room_label(c, v, r, compact=r.code in ("T03",))
    # pentes & avaloirs
    for (x, y) in [(6.55, 4.5), (6.55, 12.0), (6.55, 19.5), (6.55, 25.0), (2.75, 9.6)]:
        put(c, v, x, y, sym_drain)
    c.setStrokeColor(BLUE); lw(c, 0.3)
    for (x1, y1, x2, y2) in [(3.5, 6.5, 5.9, 6.5), (4.0, 22.8, 6.0, 22.8), (4.0, 14.0, 6.0, 13.0), (1.0, 10.8, 2.5, 10.2)]:
        v.line(c, x1, y1, x2, y2)
        ax, ay = v.p(x2, y2); bx, by = v.p(x1, y1)
        ang = math.atan2(ay - by, ax - bx)
        p = c.beginPath(); p.moveTo(ax, ay); p.lineTo(ax - 1.4 * math.cos(ang - 0.4), ay - 1.4 * math.sin(ang - 0.4)); p.lineTo(ax - 1.4 * math.cos(ang + 0.4), ay - 1.4 * math.sin(ang + 0.4)); p.close()
        c.setFillColor(BLUE); c.drawPath(p, fill=1, stroke=0)
    for (x, y, t) in [(5.0, 15.0, "+7,10"), (1.4, 11.0, "+7,10"), (4.5, 6.0, "+7,10 (gravillons)"), (1.0, 16.6, "édicule +9,90")]:
        px, py = v.p(x, y); level_mark(c, px, py, t, 1.6)
    xt = v.p(9.0, 0)[1]
    chain_h(c, [4.0, 9.2, 12.4, 16.6, 20.3, 25.5], v, 7.0, xt + 6, v.p(7.0, 0)[1])
    chain_v(c, [0, 2.8, 7.0], v, 13.0, v.p(0, 30)[0] + 6, v.p(0, 25.5)[0], left=False)
    scale_bar(c, 30, 28, 10, 5, "Échelle graphique — 1/100 en A3")
    done(c)


def sheet_A06(c):
    setup(c)
    sheet_frame(c, "A06", "Plan de circulation", "1/125", north_angle=180,
                legend=[("line", "Parcours visiteurs (accueil, réception)", BLUE, 0.8), ("line", "Parcours famille (privé)", BRONZE, 0.8),
                        ("line", "Parcours service / technique", GREEN, 0.8), ("line", "Parcours véhicules", GREY, 0.8)],
                notes=["Séparation nette des flux : réception au RDC (hall → séjour / WC visiteurs), espaces privés à l'étage, service par le jardin latéral (porte de cuisine P02).",
                       "Largeurs de passage : hall 3,10 m ; dégagements ≥ 1,20 m ; portes ≥ 0,80 m (0,70 m WC / local technique).",
                       "Escalier en U : 2 × 10 marches, emmarchement 1,10 m, hauteur 17 cm, giron 28 cm (Blondel 62 cm) ; prolongé jusqu'au toit-terrasse.",
                       "Accessibilité PMR du RDC envisageable : rampe amovible à l'entrée (seuil +0,30) — à étudier."])
    k = 8.0
    v1 = PlanView(40, 160, k); v2 = PlanView(40, 55, k)
    for v, lvl, title in ((v1, "RDC", "REZ-DE-CHAUSSÉE"), (v2, "R+1", "ÉTAGE")):
        if lvl == "RDC":
            draw_site(c, v, detail=False)
        draw_level(c, v, lvl, labels=True, light=True)
        text(c, v.p(9.5, 0)[0], v.p(9.5, 0)[1] + 4, title, 3.0, "Inter-SemiBold", INK)
    def flow(v, pts, col, w=0.8):
        c.setStrokeColor(col); lw(c, w); c.setLineCap(1)
        for a, b in zip(pts, pts[1:]):
            v.line(c, a[0], a[1], b[0], b[1])
        ax, ay = v.p(*pts[-1]); bx, by = v.p(*pts[-2])
        ang = math.atan2(ay - by, ax - bx)
        p = c.beginPath(); p.moveTo(ax, ay); p.lineTo(ax - 2.2 * math.cos(ang - 0.45), ay - 2.2 * math.sin(ang - 0.45)); p.lineTo(ax - 2.2 * math.cos(ang + 0.45), ay - 2.2 * math.sin(ang + 0.45)); p.close()
        c.setFillColor(col); c.drawPath(p, fill=1, stroke=0)
    flow(v1, [(8.15, -0.3), (8.15, 3.6), (6.0, 3.6), (6.0, 7.5), (4.6, 7.5), (4.6, 13.4), (5.5, 13.4), (5.5, 20.0), (4.0, 22.8)], BLUE)
    flow(v1, [(4.6, 10.0), (4.9, 11.55), (5.7, 11.55)], BLUE, 0.5)
    flow(v1, [(4.6, 12.9), (2.0, 13.3), (2.0, 15.9)], BRONZE)
    flow(v1, [(4.4, 9.4), (3.2, 9.4), (2.5, 8.4)], BLUE, 0.5)
    flow(v1, [(7.6, 1.0), (7.55, 16.0), (7.0, 17.35), (6.0, 17.35), (4.6, 16.8)], GREEN)
    flow(v1, [(4.8, 13.2), (3.0, 12.9), (2.9, 12.2)], GREEN, 0.5)
    flow(v1, [(4.0, 15.0), (3.3, 14.8)], GREEN, 0.5)
    flow(v1, [(2.8, -1.0), (2.8, 4.5)], GREY)
    flow(v1, [(4.2, 24.8), (4.2, 26.6)], BRONZE, 0.5)
    flow(v2, [(2.0, 13.3), (4.0, 13.2), (4.0, 10.0), (3.15, 9.5), (2.4, 7.5)], BRONZE)
    flow(v2, [(4.0, 10.0), (4.25, 9.4), (5.0, 7.5)], BRONZE, 0.6)
    flow(v2, [(4.0, 11.0), (3.0, 10.4), (1.5, 10.4)], BRONZE, 0.6)
    flow(v2, [(4.0, 13.2), (3.45, 13.6), (3.45, 17.0), (3.6, 19.0), (4.4, 22.0)], BRONZE)
    flow(v2, [(3.8, 18.0), (5.5, 18.2), (5.6, 17.0)], BRONZE, 0.6)
    scale_bar(c, 40, 28, 8, 5, "Échelle graphique — 1/125 en A3")
    done(c)


# ---------------------------------------------------------------------------- façades & coupes
class ElevView:
    """u horizontal, z vertical. side ∈ N,S,E,W (point de vue de l'observateur)."""
    def __init__(self, side, ox, oy, k=10.0, cut=None):
        self.side, self.ox, self.oy, self.k, self.cut = side, ox, oy, k, cut

    def u_range(self, b):
        if self.side == "N":
            return 9 - b.x2, 9 - b.x1
        if self.side == "S":
            return b.x1, b.x2
        if self.side == "E":
            return 30 - b.y2, 30 - b.y1
        return b.y1, b.y2

    def depth(self, b):     # distance à l'observateur (face avant)
        return {"N": b.y1, "S": -b.y2, "E": -b.x2, "W": b.x1}[self.side]

    def far(self, b):
        return {"N": b.y2, "S": -b.y1, "E": -b.x1, "W": b.x2}[self.side]

    def P(self, u, z):
        return self.ox + u * self.k, self.oy + z * self.k


def draw_projection(c, ev: ElevView, boxes, cut_plane=None, light=False, clip=None):
    """cut_plane : (axis 'x'|'y', value) ; les boîtes devant le plan sont ignorées, celles coupées sont en poché."""
    items = []
    for b in boxes:
        if b.mat in ("terre",) or b.tag.startswith(("street", "sidewalk", "ground_base", "opposite", "behind")):
            continue
        if b.tag.startswith(("floor:", "led", "marking")):
            continue
        if b.tag.startswith(("neighbor",)) and cut_plane is None:
            continue
        cutflag = False
        if cut_plane:
            ax, val = cut_plane
            lo, hi = (b.x1, b.x2) if ax == "x" else (b.y1, b.y2)
            front_is_low = ev.side in ("W", "N")       # l'observateur regarde vers +x (W) ou +y (N)
            if front_is_low:
                if hi <= val:
                    continue
                cutflag = lo < val < hi
            else:
                if lo >= val:
                    continue
                cutflag = lo < val < hi
        if clip:
            u1, u2 = ev.u_range(b)
            if u2 < clip[0] or u1 > clip[1]:
                continue
        items.append((ev.depth(b) if not cutflag else -1e9, cutflag, b))
    items.sort(key=lambda t: -t[0])   # du plus lointain au plus proche (coupés en dernier)
    for d, cutflag, b in items:
        u1, u2 = ev.u_range(b)
        X1, Z1 = ev.P(u1, b.z1); X2, Z2 = ev.P(u2, b.z2)
        if cutflag and b.mat not in ("verre",):
            structural = b.mat in ("beton_blanc", "beton", "enduit_blanc", "enduit_gris", "pierre", "basalte", "beton_brut") and not b.tag.startswith(("tread", "landing_top"))
            c.setFillColor(HexColor("#2e2e30") if structural else HexColor("#8a8a8e")); c.setStrokeColor(INK); lw(c, 0.12)
        else:
            col = HexColor(G.MAT_2D.get(b.mat, "#dddddd"))
            if light:
                col = HexColor("#f2f0ec")
            c.setFillColor(col); c.setStrokeColor(HexColor("#4a4a4c")); lw(c, 0.07)
        c.rect(X1, Z1, X2 - X1, Z2 - Z1, fill=1, stroke=1)
        if b.mat == "pierre" and not cutflag and (X2 - X1) > 3 and (Z2 - Z1) > 3:
            c.setStrokeColor(HexColor("#bfa982")); lw(c, 0.05)
            z = b.z1 + 0.3
            while z < b.z2:
                _, zz = ev.P(0, z); c.line(X1, zz, X2, zz); z += 0.3
        if b.mat == "verre" and not cutflag and (X2 - X1) > 2:
            c.setStrokeColor(white); lw(c, 0.12)
            c.line(X1 + (X2 - X1) * 0.2, Z1 + (Z2 - Z1) * 0.15, X1 + (X2 - X1) * 0.35, Z1 + (Z2 - Z1) * 0.5)


def elevation_annotations(c, ev, u_max, levels=True, side="", left=False):
    x0, _ = ev.P(-0.6, 0); x1, _ = ev.P(u_max + 0.6, 0)
    c.setStrokeColor(INK); lw(c, 0.4); c.line(x0 - 4, ev.oy, x1 + 4, ev.oy)
    if levels:
        for z, t in [(0.0, "TN ±0,00"), (0.30, "RDC +0,30"), (3.70, "Étage +3,70"), (7.10, "Terrasse +7,10"), (8.20, "Acrotère +8,20"), (9.90, "Édicule +9,90")]:
            if left:
                X, Z = ev.P(0, z)
                c.setStrokeColor(GREY); lw(c, 0.1); dash(c, True, (1, 1)); c.line(X - 9, Z, X - 1, Z); dash(c, False)
                p = c.beginPath(); p.moveTo(X - 9, Z); p.lineTo(X - 7.8, Z + 1.2); p.lineTo(X - 10.2, Z + 1.2); p.close(); c.setFillColor(INK); c.drawPath(p, fill=1, stroke=0)
                text(c, X - 11, Z - 0.6, t, 1.6, "Inter-Medium", INK, "r")
                continue
            X, Z = ev.P(u_max, z)
            c.setStrokeColor(GREY); lw(c, 0.1); dash(c, True, (1, 1)); c.line(X + 1, Z, X + 9, Z); dash(c, False)
            p = c.beginPath(); p.moveTo(X + 9, Z); p.lineTo(X + 10.2, Z + 1.2); p.lineTo(X + 7.8, Z + 1.2); p.close(); c.setFillColor(INK); c.drawPath(p, fill=1, stroke=0)
            text(c, X + 11, Z - 0.6, t, 1.7, "Inter-Medium", INK)


def sheet_A07(c):
    setup(c)
    sheet_frame(c, "A07", "Façades nord et sud", "1/100", show_north=False,
                legend=[("fill", "Béton architectural blanc (cadre, dalles)", HexColor("#f4f2ee")), ("fill", "Enduit minéral blanc", HexColor("#efece6")),
                        ("fill", "Pierre naturelle (travertin / granit local)", HexColor("#d9c7a6")), ("fill", "Bois exotique (iroko / teck) traité", HexColor("#9c6b43")),
                        ("fill", "Aluminium anodisé bronze", HexColor("#7b6a55")), ("fill", "Vitrage feuilleté contrôle solaire", HexColor("#9fc3d6")), ("fill", "Basalte / pierre sombre", HexColor("#4a4a4c"))],
                notes=["Façade nord (rue) : cadre monumental en béton blanc de 0,35 m, mur-rideau en retrait de 0,50 m, ailettes verticales en aluminium tous les 0,42 m.",
                       "RDC traité en pierre naturelle, claustra bois devant la chambre d'amis, porte pivotante 1,20 × 3,00 m en bois massif.",
                       "Façade sud (jardin) : baies coulissantes à galandage, balcon en porte-à-faux, volets coulissants à lames bois, casquette de 0,60 m (protection solaire et pluie).",
                       "Éclairage architectural : bandeaux LED 3000 K en sous-face du porte-à-faux et de la casquette, projecteurs encastrés au sol (rasants) sur la pierre."])
    boxes = G.build(include_context=False, include_site=True)
    evN = ElevView("N", 35, 150, 10)
    draw_projection(c, evN, [b for b in boxes if not b.tag.startswith("gate") or True])
    elevation_annotations(c, evN, 9.0)
    text(c, evN.P(0, 0)[0], evN.oy + 112, "FAÇADE NORD — SUR RUE", 3.0, "Inter-SemiBold", INK)
    text(c, evN.P(0, 0)[0], evN.oy + 107.5, "Vue depuis la voie publique (portail fermé)", 1.9, "Inter", GREY)
    evS = ElevView("S", 190, 150, 10)
    draw_projection(c, evS, boxes)
    elevation_annotations(c, evS, 9.0)
    text(c, evS.P(0, 0)[0], evS.oy + 112, "FAÇADE SUD — SUR JARDIN", 3.0, "Inter-SemiBold", INK)
    text(c, evS.P(0, 0)[0], evS.oy + 107.5, "Clôture de fond de parcelle non représentée", 1.9, "Inter", GREY)
    # vue sud sans clôture arrière : retirer la clôture du fond pour lisibilité
    # (redessin de la façade par-dessus)
    evS2 = ElevView("S", 190, 150, 10)
    draw_projection(c, evS2, [b for b in boxes if b.tag not in ("fence:s",) and not b.tag.startswith("water")], cut_plane=("y", 29.75))
    elevation_annotations(c, evS2, 9.0)
    for ev in (evN, evS):
        dim_v(c, ev.P(0, 0)[1], ev.P(0, 9.9)[1], ev.P(-1.2, 0)[0], None, "9,90")
        dim_h(c, ev.P(0, 0)[0], ev.P(9.0, 0)[0], ev.oy - 7, None, "9,00 (parcelle)")
        dim_h(c, ev.P(2.0 if ev.side == "N" else 0, 0)[0], ev.P(9.0 if ev.side == "N" else 7.0, 0)[0], ev.oy - 13, None, "7,00 (bâti)")
    # matériaux : étiquettes
    def callout(ev, u, z, txt, dx=0, dy=10):
        X, Z = ev.P(u, z)
        c.setStrokeColor(BRONZE); lw(c, 0.15); c.line(X, Z, X + dx, Z + dy)
        c.setFillColor(BRONZE); c.circle(X, Z, 0.5, fill=1, stroke=0)
        text(c, X + dx, Z + dy + 0.8, txt, 1.7, "Inter-Medium", BRONZE, "c")
    callout(evN, 8.8, 7.8, "Cadre béton blanc", -2, 14)
    callout(evN, 4.5, 5.5, "Ailettes alu bronze", 0, 30)
    callout(evN, 7.0, 1.6, "Pierre naturelle", -14, 6)
    callout(evN, 3.0, 2.2, "Porte pivotante bois", 6, 16)
    callout(evN, 1.0, 1.1, "Portail télescopique", 0, -12)
    callout(evS, 3.5, 9.6, "Pergola bioclimatique", 0, 6)
    callout(evS, 1.0, 5.0, "Volets coulissants bois", -4, 26)
    callout(evS, 5.5, 4.3, "Garde-corps verre 1,10 m", 8, 22)
    callout(evS, 3.5, 1.5, "Baie coulissante 6,00 × 2,90", 4, -14)
    scale_bar(c, 35, 28, 10, 5, "Échelle graphique — 1/100 en A3")
    done(c)


def sheet_A08(c):
    setup(c)
    sheet_frame(c, "A08", "Façades est et ouest", "1/100", show_north=False,
                legend=[("fill", "Béton architectural blanc", HexColor("#f4f2ee")), ("fill", "Enduit minéral blanc", HexColor("#efece6")), ("fill", "Bardage / lames bois", HexColor("#9c6b43")),
                        ("fill", "Casquettes aluminium bronze", HexColor("#7b6a55")), ("fill", "Vitrage", HexColor("#9fc3d6")), ("fill", "Clôture enduite", HexColor("#c9c6bf"))],
                notes=["Façade est (jardin latéral) : toutes les baies sont protégées par des casquettes horizontales de 0,75 m (soleil du matin) ; lames verticales bois devant la baie de la suite.",
                       "Façade ouest : mur mitoyen aveugle en limite séparative (pas de vue sur le voisin) ; traitement en enduit ; joint de dilatation avec la construction voisine si accolée.",
                       "Clôture est représentée en traits interrompus pour lisibilité (hauteur 2,50 m)."])
    boxes = G.build(include_context=False, include_site=True)
    evE = ElevView("E", 34, 172, 10)
    draw_projection(c, evE, boxes, cut_plane=("x", 8.75))
    elevation_annotations(c, evE, 30.0, left=True)
    text(c, evE.P(0, 0)[0], evE.oy + 106, "FAÇADE EST — SUR JARDIN LATÉRAL (clôture est retirée)", 3.0, "Inter-SemiBold", INK)
    text(c, evE.P(0, 0)[0] + 2, evE.oy - 6, "JARDIN / SUD", 1.8, "Inter-Medium", GREY)
    text(c, evE.P(30, 0)[0] - 2, evE.oy - 6, "RUE / NORD", 1.8, "Inter-Medium", GREY, "r")
    evW = ElevView("W", 34, 46, 10)
    draw_projection(c, evW, boxes, cut_plane=("x", 0.0 - 1e-6))
    elevation_annotations(c, evW, 30.0, left=True)
    text(c, evW.P(0, 0)[0], evW.oy + 106, "FAÇADE OUEST — MUR MITOYEN (limite séparative)", 3.0, "Inter-SemiBold", INK)
    text(c, evW.P(0, 0)[0] + 2, evW.oy - 6, "RUE / NORD", 1.8, "Inter-Medium", GREY)
    text(c, evW.P(30, 0)[0] - 2, evW.oy - 6, "JARDIN / SUD", 1.8, "Inter-Medium", GREY, "r")
    chain_e = [0, 4.0, 5.5, 25.5, 27.0, 30.0]
    for ev, rev in ((evE, True), (evW, False)):
        us = [(30 - y) if rev else y for y in chain_e]
        pts = sorted(us)
        for a, b in zip(pts, pts[1:]):
            dim_h(c, ev.P(a, 0)[0], ev.P(b, 0)[0], ev.oy - 11, None, fmt(b - a))
    scale_bar(c, 250, 24, 10, 5, "Échelle graphique — 1/100")
    done(c)


def sheet_A09(c):
    setup(c)
    sheet_frame(c, "A09", "Coupes longitudinale AA et transversale BB", "1/100", show_north=False,
                legend=[("fill", "Éléments porteurs coupés (béton armé / maçonnerie)", HexColor("#2e2e30")), ("fill", "Éléments coupés non porteurs (menuiserie, escalier)", HexColor("#8a8a8e")),
                        ("fill", "Vues au-delà (élévation)", HexColor("#efece6"))],
                notes=["Hauteurs : RDC fini +0,30 ; étage +3,70 (hauteur d'étage 3,40) ; toit-terrasse +7,10 ; acrotère +8,20 ; édicule +9,90.",
                       "Épaisseurs de dalles (0,30 m y compris complexe de sol) et retombées de poutres données à titre indicatif : dimensionnement par le bureau d'études structure.",
                       "Patio : tirage thermique (effet cheminée) entre les baies basses du séjour et la verrière motorisée de l'escalier.",
                       "Dallage RDC sur hérisson et film polyane, isolé des remontées capillaires ; fondations selon rapport géotechnique G2."])
    boxes = G.build(include_context=True, include_site=True)
    evA = ElevView("W", 34, 165, 10)   # observateur à l'ouest du plan de coupe x = 2.0, regarde vers l'est
    draw_projection(c, evA, [b for b in boxes if not b.tag.startswith("neighbor_e")], cut_plane=("x", 2.0))
    elevation_annotations(c, evA, 30.0, left=True)
    text(c, evA.P(0, 0)[0], evA.oy + 108, "COUPE AA — LONGITUDINALE (x = 2,00 m, vue vers l'est)", 3.0, "Inter-SemiBold", INK)
    for (u, z, t) in [(7.7, 1.2, "Chambre d'amis"), (11.3, 1.2, "SdB"), (15.0, 0.9, "Escalier"), (18.9, 1.0, "Patio"), (23.0, 1.2, "Salon"),
                      (6.8, 5.0, "Chambre 2"), (10.8, 5.0, "SdB"), (15.0, 5.3, "Escalier"), (23.0, 5.0, "Suite"), (11.0, 8.2, "Local tech."), (14.5, 8.0, "Édicule")]:
        X, Z = evA.P(u, z); text(c, X, Z, t, 1.6, "Inter-Medium", BRONZE, "c")
    evB = ElevView("S", 25, 48, 10)   # coupe transversale y = 22.6, observateur au sud, vue vers le nord
    draw_projection(c, evB, [b for b in boxes if not b.tag.startswith(("opposite", "behind", "neighbor"))], cut_plane=("y", 22.6), clip=(-12, 22))
    elevation_annotations(c, evB, 9.0)
    text(c, evB.P(0, 0)[0], evB.oy + 104, "COUPE BB — TRANSVERSALE (y = 22,60 m, vue vers la rue)", 3.0, "Inter-SemiBold", INK)
    for (u, z, t) in [(5.0, 1.2, "Salon"), (5.0, 4.6, "Suite parentale"), (5.0, 7.6, "Lounge / pergola"), (1.0, 0.6, "Jardin")]:
        X, Z = evB.P(u, z); text(c, X, Z, t, 1.6, "Inter-Medium", BRONZE, "c")
    for ev, umax in ((evB, 9),):
        X, _ = ev.P(-1.5, 0)
        for (z1, z2) in [(0.0, 0.30), (0.30, 3.70), (3.70, 7.10), (7.10, 8.20), (8.20, 9.90)]:
            dim_v(c, ev.P(0, z1)[1], ev.P(0, z2)[1], X, None, fmt(z2 - z1))
    # schéma de ventilation naturelle dans la coupe AA
    c.setStrokeColor(CYAN); lw(c, 0.5); dash(c, True, (1.5, 1))
    pts = [evA.P(26.0, 1.0), evA.P(21.0, 1.6), evA.P(18.9, 3.0), evA.P(18.9, 6.5), evA.P(16.0, 8.5), evA.P(15.5, 10.6)]
    for a, b in zip(pts, pts[1:]):
        c.line(*a, *b)
    dash(c, False)
    X, Z = pts[-1]
    text(c, X + 2, Z, "Tirage thermique", 1.6, "Inter-SemiBold", CYAN)
    scale_bar(c, 200, 28, 10, 5, "Échelle graphique — 1/100 en A3")
    done(c)


def sheet_A10(c):
    setup(c)
    sheet_frame(c, "A10", "Plan et tableau des menuiseries", "1/150", north_angle=180,
                legend=[("sym", "Menuiserie extérieure (F.. / P01-P02)", None, lambda c, col=None: (c.setFillColor(BRONZE), c.circle(0, 0, 1.3, fill=1, stroke=0))),
                        ("sym", "Porte intérieure", None, lambda c, col=None: (c.setFillColor(GREY), c.circle(0, 0, 1.3, fill=1, stroke=0)))],
                notes=["Menuiseries extérieures : aluminium à rupture de pont thermique, anodisé bronze, double vitrage feuilleté à contrôle solaire (g ≤ 0,35, Ug ≈ 1,1).",
                       "Portes intérieures : bloc-portes bois plaqué chêne, hauteur 2,40 m, huisseries invisibles affleurantes.",
                       "Dimensions (largeur × hauteur tableau, allège depuis le sol fini) à confirmer par relevé avant fabrication.",
                       "Vitrages toute hauteur : verre feuilleté de sécurité 44.2 minimum."])
    k = 6.667
    v1 = PlanView(-6, 205, k); v2 = PlanView(-6, 115, k)
    for v, lvl, title in ((v1, "RDC", "REZ-DE-CHAUSSÉE"), (v2, "R+1", "ÉTAGE")):
        draw_level(c, v, lvl, labels=False, light=True)
        text(c, 16, v.p(9.0, 0)[1] + 7, title, 2.6, "Inter-SemiBold", INK)
        for o in M.openings_on(lvl):
            x, y = (o.x1 + o.x2) / 2, (o.y1 + o.y2) / 2
            px, py = v.p(x, y)
            if o.axis == "x":
                py += 2.6 if x > 6.5 else (-2.6 if x < 0.5 else 0)
                px += 2.6 if o.y1 > 25 else (-2.6 if o.y2 < 6 else 0)
            else:
                py += 2.6 if o.x1 > 6.5 else 0
            c.setFillColor(BRONZE if o.code.startswith("F") or o.code in ("P01", "P02") else GREY)
            c.circle(px, py, 1.6, fill=1, stroke=0)
            text(c, px, py - 0.5, o.code, 1.2, "Inter-Bold", white, "c")
    # tableau
    xs = [196, 206, 219, 228, 244, 254]
    y = 279
    c.setFillColor(DARK); c.rect(194, y - 1.3, 140, 4.2, fill=1, stroke=0)
    for h, x in zip(["Repère", "Type", "Niveau", "L × H (m)", "Allège", "Désignation"], xs):
        text(c, x, y, h, 1.7, "Inter-SemiBold", white)
    from reportlab.pdfbase.pdfmetrics import stringWidth
    for i, o in enumerate(M.OPENINGS):
        yy = y - 4.4 - i * 3.3
        if i % 2 == 0:
            c.setFillColor(CREAM); c.rect(194, yy - 1.0, 140, 3.3, fill=1, stroke=0)
        typ = {"window": "Fenêtre", "glazed": "Châssis fixe", "slider": "Coulissant", "door": "Porte", "pivot": "Pivotante", "opening": "Baie libre"}[o.kind]
        lab = o.label
        while stringWidth(lab, "Inter", 1.45) > 79:
            lab = lab[:-2]
        if lab != o.label:
            lab = lab.rstrip() + "…"
        for val, x, f in zip([o.code, typ, o.level, f"{fmt(o.width)} × {fmt(o.height)}", fmt(o.sill), lab], xs, ["Inter-SemiBold", "Inter", "Inter", "Inter", "Inter", "Inter"]):
            text(c, x, yy, val, 1.5 if x < 254 else 1.45, f, INK)
    nwin = sum(1 for o in M.OPENINGS if o.code.startswith("F"))
    nd = sum(1 for o in M.OPENINGS if o.code.startswith("P"))
    glass = sum(o.width * o.height for o in M.OPENINGS if o.kind in ("window", "glazed", "slider"))
    text(c, 196, y - 4.4 - len(M.OPENINGS) * 3.3 - 3, f"Total : {nwin} menuiseries extérieures vitrées (≈ {fmt(glass, 1)} m² de vitrage), {nd} portes.", 1.8, "Inter-SemiBold", BRONZE)
    scale_bar(c, 20, 22, k, 5, "Échelle graphique — 1/150 en A3")
    done(c)


def sheet_A11(c):
    setup(c)
    s = M.surfaces()
    sheet_frame(c, "A11", "Tableau des surfaces", "—", show_north=False,
                notes=["Surfaces intérieures nettes mesurées entre parements finis (hors plinthes), arrondies au cm².",
                       "La surface de plancher (SDP) est calculée au nu intérieur des façades, déduction faite des vides (trémie d'escalier comptée, patio déduit).",
                       "Les surfaces extérieures (patio, balcon, terrasses) ne sont pas comptées en surface habitable.",
                       f"Contrôles automatiques : {sum(1 for _, ok in M.checks() if ok)}/{len(M.checks())} vérifications de cohérence conformes (voir dossier)."])
    x0, y0 = 22, 262
    colx = [x0, x0 + 16, x0 + 82, x0 + 112]
    for li, (lvl, title) in enumerate((("RDC", "REZ-DE-CHAUSSÉE (+0,30)"), ("R+1", "ÉTAGE (+3,70)"), ("TT", "TOIT-TERRASSE (+7,10)"))):
        bx = x0 + li * 104
        y = y0
        c.setFillColor(DARK); c.rect(bx - 2, y - 2, 100, 7, fill=1, stroke=0)
        text(c, bx, y, title, 2.4, "Inter-SemiBold", white)
        y -= 7
        text(c, bx, y, "Code", 1.8, "Inter-SemiBold", GREY); text(c, bx + 12, y, "Désignation", 1.8, "Inter-SemiBold", GREY)
        text(c, bx + 72, y, "Sol", 1.8, "Inter-SemiBold", GREY); text(c, bx + 96, y, "m²", 1.8, "Inter-SemiBold", GREY, "r")
        y -= 2; c.setStrokeColor(LIGHT); lw(c, 0.2); c.line(bx - 2, y, bx + 98, y); y -= 4
        for r in M.rooms_on(lvl):
            text(c, bx, y, r.code, 2.0, "Inter-Medium", BRONZE); text(c, bx + 12, y, r.name, 2.0, "Inter", INK)
            text(c, bx + 72, y, r.floor[:14], 1.7, "Inter", GREY); text(c, bx + 96, y, fmt(r.area), 2.0, "Inter-Medium", INK, "r")
            if r.category == "exterieur":
                text(c, bx + 60, y, "ext.", 1.5, "Inter", GREEN)
            y -= 4.6
        y -= 1
        c.setStrokeColor(INK); lw(c, 0.3); c.line(bx - 2, y + 3, bx + 98, y + 3)
        text(c, bx, y - 1, "Surface utile (intérieure)", 2.1, "Inter-SemiBold", INK); text(c, bx + 96, y - 1, fmt(s[lvl]["habitable"]), 2.1, "Inter-SemiBold", INK, "r")
        text(c, bx, y - 5.6, "Surfaces extérieures", 2.0, "Inter", GREY); text(c, bx + 96, y - 5.6, fmt(s[lvl]["exterieur"]), 2.0, "Inter", GREY, "r")
    # synthèse
    y = 92
    c.setFillColor(CREAM); c.rect(x0 - 2, 22, 312, 76, fill=1, stroke=0)
    text(c, x0, y, "SYNTHÈSE", 2.8, "Inter-SemiBold", INK)
    rows = [("Surface de la parcelle", "270,00 m²"), ("Emprise au sol du bâti (RDC, patio déduit)", f"{fmt(s['emprise_sol'])} m²"),
            ("Coefficient d'emprise au sol (CES)", f"{fmt(s['ces'] * 100, 1)} %"), ("CES y compris porte-à-faux et balcon", f"{fmt(s['ces_avec_porte_a_faux'] * 100, 1)} %"),
            ("Surface de plancher RDC", f"{fmt(s['sdp_rdc'])} m²"), ("Surface de plancher étage", f"{fmt(s['sdp_r1'])} m²"), ("Surface de plancher toit-terrasse (édicule + local)", f"{fmt(s['sdp_tt'])} m²"),
            ("Surface de plancher totale", f"{fmt(s['sdp_total'])} m²"), ("Coefficient d'occupation du sol (COS)", fmt(s['cos'], 2)),
            ("Surface utile intérieure totale", f"{fmt(s['RDC']['habitable'] + s['R+1']['habitable'] + s['TT']['habitable'])} m²"),
            ("Toit-terrasse aménagé (lounge, barbecue, détente, technique)", f"{fmt(s['toit_terrasse_utile'])} m²"),
            ("Espaces libres de la parcelle", f"{fmt(s['espaces_libres'])} m²"), ("Stationnement couvert / découvert", f"2 places — {fmt(s['parking'])} m²")]
    for i, (a, b) in enumerate(rows):
        col = i // 7; row = i % 7
        xx = x0 + col * 156; yy = y - 8 - row * 8
        text(c, xx, yy, a, 2.2, "Inter", INK); text(c, xx + 148, yy, b, 2.4, "Inter-SemiBold", BRONZE, "r")
        c.setStrokeColor(LIGHT); lw(c, 0.15); c.line(xx, yy - 2.5, xx + 148, yy - 2.5)
    done(c)


def _double_plan(c, num, title, legend, notes, overlay, scale_lbl="1/100", furniture=False, room_fill=False):
    setup(c)
    sheet_frame(c, num, title, scale_lbl, north_angle=180, legend=legend, notes=notes)
    k = 10.0
    v1 = PlanView(-14, 168, k); v2 = PlanView(-14, 52, k)
    for v, lvl, t in ((v1, "RDC", "REZ-DE-CHAUSSÉE"), (v2, "R+1", "ÉTAGE")):
        c.saveState()
        p = c.beginPath(); p.rect(14, v.oy - 16, 318, 130); c.clipPath(p, stroke=0, fill=0)
        draw_level(c, v, lvl, furniture=furniture, labels=True, light=not furniture and not room_fill, room_fill=room_fill)
        overlay(c, v, lvl)
        c.restoreState()
        text(c, 16, v.p(9.0, 0)[1] + 8, t, 3.0, "Inter-SemiBold", INK)
    scale_bar(c, 270, 22, k, 5, "Échelle graphique — " + scale_lbl + " en A3")
    done(c)


def _rooms(level, cats=("habitable", "circulation", "service")):
    return [r for r in M.rooms_on(level) if r.category in cats and r.code not in ("R10", "E09", "R07")]


def overlay_lighting(c, v, lvl):
    for r in _rooms(lvl):
        for (x1, y1, x2, y2) in r.rects:
            w, d = x2 - x1, y2 - y1
            if w * d < 1.2:
                put(c, v, (x1 + x2) / 2, (y1 + y2) / 2, sym_downlight); continue
            nx, ny = max(1, round(w / 1.5)), max(1, round(d / 1.5))
            for i in range(nx):
                for j in range(ny):
                    put(c, v, x1 + w * (i + 0.5) / nx, y1 + d * (j + 0.5) / ny, sym_downlight)
    fur = [f for f in M.FURNITURE if f[2] == lvl]
    for f in fur:
        if f[0] == "island":
            for k in range(3):
                put(c, v, (f[3] + f[5]) / 2 + 0.25, f[4] + 0.3 + k * 0.8, sym_pendant, BRONZE)
        if f[0] == "nightstand":
            put(c, v, f[3] + 0.05, (f[4] + f[6]) / 2, sym_wall, ORANGE)
    if lvl == "RDC":
        for x in (4.4, 5.5):
            put(c, v, x, 19.85, sym_pendant, BRONZE)
        for (x1, y1, x2, y2) in [(0.25, 21.45, 0.3, 25.25), (6.7, 18.45, 6.75, 25.25)]:
            c.setStrokeColor(ORANGE); lw(c, 0.6); v.line(c, (x1 + x2) / 2, y1, (x1 + x2) / 2, y2)
        for (x, y) in [(0.6, 5.2), (3.4, 5.2), (6.4, 5.2), (7.2, 6.0), (7.2, 10.0), (7.2, 14.0), (7.2, 18.0), (7.2, 22.0)] + [(t[0] + 0.4, t[1]) for t in M.EXTERIOR["trees"]]:
            put(c, v, x, y, sym_uplight, GREEN)
        c.setStrokeColor(ORANGE); lw(c, 0.6); v.line(c, 0.4, 4.08, 6.6, 4.08); v.line(c, 2.55, 13.8, 2.55, 16.3)
        for x in (1.2, 3.0, 4.8):
            put(c, v, x, 29.4, sym_uplight, BLUE)
        put(c, v, 6.5, 0.4, sym_wall, ORANGE)
    else:
        c.setStrokeColor(ORANGE); lw(c, 0.6); v.line(c, 0.2, 26.05, 6.8, 26.05)
        for (x, y) in [(0.9, 25.4), (6.1, 25.4)]:
            put(c, v, x, y, sym_wall, ORANGE)
    # interrupteurs / claviers KNX près des portes
    for o in M.openings_on(lvl):
        if o.kind in ("door", "pivot") and o.code not in ("P01",):
            x, y = (o.x1 + o.x2) / 2, (o.y1 + o.y2) / 2
            if o.axis == "x":
                put(c, v, o.x2 + 0.2, y + 0.25 * o.swing, sym_switch)
            else:
                put(c, v, x + 0.25 * o.swing, o.y2 + 0.2, sym_switch)
    if lvl == "RDC":
        put(c, v, 6.6, 6.0, sym_switch); tag(c, v, 6.6, 6.0, "Clavier scènes KNX", INK, 1.4, 1.5, -3)


def overlay_electric(c, v, lvl):
    for r in _rooms(lvl):
        big = max(r.rects, key=lambda q: (q[2] - q[0]) * (q[3] - q[1]))
        x1, y1, x2, y2 = big
        pts = [(x1 + 0.15, y1 + 0.5), (x2 - 0.15, y2 - 0.5), (x1 + 0.15, y2 - 0.5), (x2 - 0.15, y1 + 0.5)]
        n = 2 if (x2 - x1) * (y2 - y1) < 6 else 4
        for (x, y) in pts[:n]:
            put(c, v, x, y, sym_socket)
        if r.category == "habitable":
            put(c, v, x1 + 0.15, (y1 + y2) / 2, sym_rj45)
            put(c, v, (x1 + x2) / 2, (y1 + y2) / 2 + 0.6, sym_smoke) if r.code not in ("R09",) else None
        if r.code in ("R04", "R06", "E04", "E05"):
            put(c, v, (x1 + x2) / 2 + 0.6, (y1 + y2) / 2, sym_smoke)
            put(c, v, x2 - 0.3, y1 + 0.3, sym_alarm)
    # circuits spécialisés
    spec = {"RDC": [(6.5, 14.9, "Induction 32 A"), (3.0, 16.6, "Four / MO 20 A"), (3.0, 17.8, "Réfrigérateur 16 A"), (6.5, 16.3, "Lave-vaisselle 20 A"),
                    (2.6, 10.3, "Lave-linge 20 A"), (3.3, 10.3, "Sèche-linge 20 A"), (2.5, 4.8, "Borne VE 7 kW (32 A)"), (0.4, 22.2, "TV / média"), (7.6, 1.0, "Portail motorisé 16 A")],
            "R+1": [(6.6, 16.0, "Sèche-serviettes 16 A"), (0.4, 10.0, "Sèche-serviettes 16 A"), (6.5, 20.4, "TV"), (6.6, 9.4, "TV")]}
    for (x, y, lab) in spec[lvl]:
        put(c, v, x, y, sym_power); tag(c, v, x, y, lab, RED, 1.3, 1.4, -0.5)
    if lvl == "RDC":
        put(c, v, 0.75, 14.5, sym_board); tag(c, v, 0.75, 14.5, "TGBT + baie VDI", RED, 1.6, 2, 1.6)
        for (x, y) in [(6.7, 5.0), (0.3, 4.7), (8.6, 0.6), (8.7, 25.6), (0.3, 27.5)]:
            put(c, v, x, y, sym_cam)
        tag(c, v, 8.6, 0.6, "Caméras IP PoE", VIOLET, 1.4, 1.5, -3)
        put(c, v, 8.7, 0.1, sym_rj45); tag(c, v, 8.7, 0.1, "Visiophone + contrôle d'accès", BLUE, 1.4, -24, -4)
        put(c, v, 4.6, 6.0, sym_alarm); tag(c, v, 4.6, 6.0, "Centrale alarme", VIOLET, 1.4, 1.6, -0.5)
        put(c, v, 2.0, 15.0, sym_power); tag(c, v, 2.0, 15.0, "Liaison onduleur PV / batteries (toiture)", RED, 1.3, -10, 2)
    else:
        put(c, v, 3.3, 12.2, sym_board); tag(c, v, 3.3, 12.2, "Tableau divisionnaire étage", RED, 1.5, 2, -1)
        put(c, v, 3.5, 11.5, sym_rj45); tag(c, v, 3.5, 11.5, "Point d'accès Wi-Fi 6 (PoE)", BLUE, 1.3, 1.6, -2.6)
    if lvl == "RDC":
        put(c, v, 4.8, 9.0, sym_rj45); tag(c, v, 4.8, 9.0, "Point d'accès Wi-Fi 6 (PoE)", BLUE, 1.3, 1.6, -2.6)
        put(c, v, 3.5, 23.0, sym_rj45)


FIXTURES = {"wc", "vanity", "vanity2", "shower", "tub", "sink", "washer", "dryer", "counter", "bbq"}


def overlay_plumbing(c, v, lvl):
    stacks = [(0.45, 12.25, "GT1 — chutes EU/EV Ø100"), (6.55, 14.15, "GT2 — chutes EU/EV Ø100")]
    brown = HexColor("#7a5a2a")
    pts = []
    for f in M.FURNITURE:
        if f[2] != lvl or f[0] not in FIXTURES:
            continue
        code, _, _, x1, y1, x2, y2 = f[:7]
        x, y = (x1 + x2) / 2, (y1 + y2) / 2
        if code == "counter":
            x, y = 6.45, 16.25
        if code == "dryer":
            continue
        pts.append((x, y, code))
    for (x, y, code) in pts:
        sx, sy, _ = min(stacks, key=lambda s: abs(s[0] - x) + abs(s[1] - y))
        # évacuation (marron) en L
        c.setStrokeColor(brown); lw(c, 0.45); v.line(c, x, y, x, sy); v.line(c, x, sy, sx, sy)
        # alimentation EF (bleu) / ECS (rouge) décalées
        c.setStrokeColor(BLUE); lw(c, 0.25); v.line(c, x + 0.08, y, x + 0.08, sy + 0.08); v.line(c, x + 0.08, sy + 0.08, sx, sy + 0.08)
        if code not in ("wc", "washer"):
            c.setStrokeColor(RED); lw(c, 0.25); v.line(c, x + 0.16, y, x + 0.16, sy + 0.16); v.line(c, x + 0.16, sy + 0.16, sx, sy + 0.16)
        put(c, v, x, y, sym_fixture, BLUE)
    for (x, y, lab) in stacks:
        put(c, v, x, y, sym_stack); tag(c, v, x, y, lab, brown, 1.5, 1.8, 1.0)
    if lvl == "RDC":
        # collecteurs enterrés vers regards et réseau
        c.setStrokeColor(brown); lw(c, 0.6); dash(c, True, (2, 0.8))
        v.line(c, 0.45, 12.25, 7.6, 12.25); v.line(c, 6.55, 14.15, 7.6, 14.15)
        v.line(c, 7.6, 25.0, 7.6, 0.8)
        dash(c, False)
        for (x, y) in [(7.6, 12.25), (7.6, 14.15), (7.6, 25.0), (7.6, 0.8), (1.4, 18.9)]:
            put(c, v, x, y, sym_manhole)
        tag(c, v, 7.6, 0.8, "Branchement réseau public (ou fosse + épandage, cf. A02)", brown, 1.4, 2, -4)
        tag(c, v, 1.4, 18.9, "Siphon de sol patio → EP", BLUE, 1.3, 2, -3)
        # EP
        c.setStrokeColor(CYAN); lw(c, 0.45); dash(c, True, (1.2, 0.8))
        for y in (4.5, 12.0, 19.5, 25.0):
            v.line(c, 7.05, y, 7.45, y)
        v.line(c, 7.45, 25.0, 7.45, 4.5); v.line(c, 7.45, 4.5, 4.8, 3.0)
        dash(c, False)
        tag(c, v, 7.05, 19.5, "Descentes EP Ø100 (façade est)", CYAN, 1.3, 1.6, 2.0)
        tag(c, v, 4.8, 3.0, "→ citerne 10 m³ (arrosage) + trop-plein caniveau", CYAN, 1.3, 1.6, -3)
        # arrivée eau
        c.setStrokeColor(BLUE); lw(c, 0.4); v.line(c, 8.75, 0.15, 8.75, 0.6); v.line(c, 8.75, 0.6, 4.8, 0.6); v.line(c, 4.8, 0.6, 4.8, 1.0)
        dash(c, True, (1.5, 0.8)); v.line(c, 0.8, 3.5, 0.5, 3.5); v.line(c, 0.5, 3.5, 0.5, 13.95); v.line(c, 0.5, 13.95, 0.75, 13.95); dash(c, False)
        tag(c, v, 0.75, 13.0, "Surpresseur + filtration (local technique)", BLUE, 1.3, 1.6, -0.5)
        put(c, v, 0.75, 15.2, sym_fixture, RED); tag(c, v, 0.75, 15.2, "Production ECS : PAC 270 L en toiture (cf. A05) — boucle ECS", RED, 1.3, 1.5, -3.0)
    else:
        tag(c, v, 6.55, 14.15, "Gaine palière refoulements CVC", CYAN, 1.3, 1.8, -2.4)


def overlay_hvac(c, v, lvl):
    rooms = {"RDC": [("R01", 2.0, 9.75), ("R13", 3.5, 25.15), ("R12", 4.6, 21.15), ("R09", 6.65, 17.8)],
             "R+1": [("E01", 1.8, 8.85), ("E02", 5.2, 8.85), ("E04", 4.6, 13.65), ("E08", 3.6, 25.15)]}
    for code, x, y in rooms[lvl]:
        put(c, v, x, y, sym_split)
    for r in M.rooms_on(lvl):
        if r.code in ("R02", "R03", "R05", "E03", "E07", "R07"):
            big = r.rects[0]
            put(c, v, (big[0] + big[2]) / 2, (big[1] + big[3]) / 2, sym_vmc)
    for code in (("E01", 1.8, 6.8), ("E02", 5.2, 6.8), ("E08", 4.6, 22.5), ("E04", 4.6, 11.0), ("R13", 3.0, 23.4), ("R01", 2.0, 7.8)):
        if (code[0].startswith("E") and lvl == "R+1") or (code[0].startswith("R") and lvl == "RDC"):
            put(c, v, code[1], code[2], sym_fan)
    # liaisons frigorifiques vers gaine GT2 puis toiture
    c.setStrokeColor(CYAN); lw(c, 0.3); dash(c, True, (1.5, 0.6))
    for code, x, y in rooms[lvl]:
        v.line(c, x, y, x, 14.15 if abs(y - 14.15) < 12 else y); v.line(c, x, 14.15, 6.55, 14.15)
    dash(c, False)
    put(c, v, 6.55, 14.15, sym_stack, CYAN); tag(c, v, 6.55, 14.15, "Gaine CVC → UE toiture", CYAN, 1.4, 1.6, 1.0)
    # ventilation naturelle traversante
    c.setStrokeColor(HexColor("#2a9d8f")); lw(c, 0.6)
    arrows = [(8.5, 19.8, 4.2, 19.8), (8.5, 23.4, 4.6, 23.4), (8.5, 15.4, 5.6, 15.4), (2.4, 19.0, 1.6, 19.0)] if lvl == "RDC" else [(8.5, 11.5, 5.2, 11.5), (8.5, 20.2, 4.8, 20.2), (3.0, 19.0, 2.2, 19.0)]
    for (x1, y1, x2, y2) in arrows:
        v.line(c, x1, y1, x2, y2)
        ax, ay = v.p(x2, y2); bx, by = v.p(x1, y1); ang = math.atan2(ay - by, ax - bx)
        p = c.beginPath(); p.moveTo(ax, ay); p.lineTo(ax - 2 * math.cos(ang - 0.4), ay - 2 * math.sin(ang - 0.4)); p.lineTo(ax - 2 * math.cos(ang + 0.4), ay - 2 * math.sin(ang + 0.4)); p.close()
        c.setFillColor(HexColor("#2a9d8f")); c.drawPath(p, fill=1, stroke=0)
    put(c, v, 1.4, 18.9, sym_fan, HexColor("#2a9d8f")) if False else None
    tag(c, v, 1.0, 18.0, "Patio : air chaud évacué par effet cheminée ↑", HexColor("#2a9d8f"), 1.4, -2, -4)


def sheet_A12(c):
    _double_plan(c, "A12", "Plan d'aménagement intérieur",
                 [("fill", "Parquet chêne / bois", HexColor("#ead9c2")), ("fill", "Grès cérame grand format 120 × 120", HexColor("#f1ede6")), ("fill", "Marbre / pierre claire (hall, SdB)", HexColor("#e5ded2")),
                  ("fill", "Extérieur : bois composite / galets", HexColor("#e9dccb")), ("fill", "Mobilier (implantation indicative)", HexColor("#f7f6f3"))],
                 ["Mobilier et équipements dessinés à titre indicatif ; implantation coordonnée avec les plans électriques et de plomberie.",
                  "Cuisine : linéaire 4,30 m sous fenêtre (évier, induction, hotte), colonnes four/réfrigérateur 2,40 m, îlot 2,40 × 0,90 avec 2 tabourets.",
                  "Séjour : canapé d'angle face au mur média en pierre noire, table 8 personnes, enfilade le long du patio.",
                  "Chambres : lits 160 (180 pour la suite), placards intégrés toute hauteur, bureau."], lambda c, v, l: None, furniture=True, room_fill=True)


def sheet_A13(c):
    _double_plan(c, "A13", "Plan d'éclairage",
                 [("sym", "Spot LED encastré orientable 3000 K, IRC ≥ 90", None, sym_downlight), ("sym", "Suspension décorative", BRONZE, sym_pendant),
                  ("line", "Ruban LED (gorges, marches, sous-faces)", ORANGE, 0.6), ("sym", "Applique / liseuse", ORANGE, sym_wall), ("sym", "Projecteur encastré sol extérieur IP67", GREEN, sym_uplight),
                  ("sym", "Interrupteur / clavier KNX", None, sym_switch)],
                 ["Éclairage connecté KNX (ou DALI-2) : scènes « Accueil », « Soirée », « Nuit », « Absence » ; variation sur toutes les zones de vie.",
                  "Puissance indicative : 6 à 8 W/m² en LED ; températures 2700–3000 K à l'intérieur, 3000 K en façade.",
                  "Éclairage architectural extérieur : sous-faces LED du porte-à-faux, de la casquette sud et de la pergola, rasants sur la pierre et les arbres, mise en valeur de la lame d'eau.",
                  "Implantation définitive selon le plan de faux-plafond et l'étude d'éclairagisme."], overlay_lighting)


def sheet_A14(c):
    _double_plan(c, "A14", "Plan électrique prévisionnel",
                 [("sym", "Prise 2P+T 16 A", None, sym_socket), ("sym", "Circuit spécialisé / prise forte puissance", RED, sym_power), ("sym", "Prise RJ45 Cat. 6A", BLUE, sym_rj45),
                  ("sym", "Détecteur de fumée (DAAF)", RED, sym_smoke), ("sym", "Détecteur d'intrusion", VIOLET, sym_alarm), ("sym", "Caméra IP", VIOLET, sym_cam), ("sym", "Tableau électrique", RED, sym_board)],
                 ["Installation conforme NF C 15-100 / normes CIE ; abonnement triphasé recommandé (≈ 15 kVA à confirmer par bilan de puissance).",
                  "Production PV ≈ 4,5 kWc + onduleur hybride 8 kW, batteries lithium (option 10–15 kWh), délestage intelligent des charges (CVC, ECS, borne VE).",
                  "Courants faibles : baie VDI au local technique, câblage Cat. 6A en étoile, 2 points d'accès Wi-Fi 6 PoE + 1 en toiture, fibre opérateur.",
                  "Sécurité : alarme NF&A2P, détecteurs volumétriques, contacts d'ouverture, 5 caméras IP PoE, visiophone, contrôle d'accès (badge + application)."], overlay_electric)


def sheet_A15(c):
    _double_plan(c, "A15", "Plan de plomberie et évacuations",
                 [("line", "Eau froide (PER / multicouche)", BLUE, 0.3), ("line", "Eau chaude sanitaire", RED, 0.3), ("line", "Évacuations EU/EV (PVC)", HexColor("#7a5a2a"), 0.5),
                  ("dash", "Eaux pluviales (EP)", CYAN, 0.45), ("sym", "Gaine technique / chute", HexColor("#7a5a2a"), sym_stack), ("sym", "Regard de visite", HexColor("#7a5a2a"), sym_manhole)],
                 ["Pièces d'eau superposées (SdB amis / SdB commune ; cuisine / SdB parentale) : 2 gaines techniques GT1 et GT2 pour limiter les longueurs de réseau.",
                  "Alimentation : compteur SODECI en limite → citerne enterrée 10 m³ → surpresseur → nourrice ; robinets d'arrêt par pièce d'eau.",
                  "ECS : chauffe-eau thermodynamique 270 L en toiture avec appoint PV ; bouclage vers la SdB parentale.",
                  "Assainissement : raccordement au réseau public si disponible ; à défaut fosse toutes eaux + épandage (dimensionnement selon étude de sol).",
                  "Pentes : EU/EV 1 à 3 %, EP 1 % minimum ; ventilation primaire des chutes en toiture."], overlay_plumbing)


def sheet_A16(c):
    _double_plan(c, "A16", "Plan de ventilation et climatisation",
                 [("sym", "Unité intérieure murale (multi-split / VRV inverter)", CYAN, sym_split), ("sym", "Brasseur d'air plafonnier", CYAN, sym_fan),
                  ("sym", "Bouche d'extraction VMC hygro", GREEN, sym_vmc), ("dash", "Liaisons frigorifiques", CYAN, 0.3), ("line", "Ventilation naturelle traversante", HexColor("#2a9d8f"), 0.6)],
                 ["Climatisation inverter à fluide R32 : 8 unités intérieures (≈ 23 kW frigorifiques au total, à confirmer par bilan thermique), unités extérieures en toiture.",
                  "Ventilation naturelle : baies est + patio central + verrière motorisée = effet cheminée ; brasseurs d'air dans chambres et séjours (confort à 28 °C sans climatisation).",
                  "VMC simple flux hygroréglable dans les pièces humides et la buanderie ; extraction du local technique.",
                  "Protections solaires : façade ouest aveugle, ailettes nord, casquettes est, volets bois sud, vitrages à contrôle solaire, isolation de la toiture."], overlay_hvac)


ALL_SHEETS = [sheet_A01, sheet_A02, sheet_A03, sheet_A04, sheet_A05, sheet_A06, sheet_A07, sheet_A08, sheet_A09, sheet_A10, sheet_A11, sheet_A12, sheet_A13, sheet_A14, sheet_A15, sheet_A16]


def export_all():
    out_dir = os.path.join(ROOT, "plans_2D")
    os.makedirs(out_dir, exist_ok=True)
    full = rl_canvas.Canvas(os.path.join(out_dir, "VILLA_AURA_plans_2D_complet.pdf"), pagesize=A3L)
    full.setTitle("VILLA AURA — Plans 2D (APS)"); full.setAuthor("Équipe de conception VILLA AURA")
    for fn, (num, title, sc) in zip(ALL_SHEETS, SHEETS):
        fn(full)
        safe = title.lower().replace(" ", "_").replace("'", "").replace("é", "e").replace("è", "e").replace("ç", "c").replace("à", "a").replace("ô", "o")
        one = rl_canvas.Canvas(os.path.join(out_dir, f"{num}_{safe}.pdf"), pagesize=A3L)
        one.setTitle(f"VILLA AURA — {num} {title}")
        fn(one); one.save()
    full.save()
    print("plans exported")


if __name__ == "__main__":
    export_all()
