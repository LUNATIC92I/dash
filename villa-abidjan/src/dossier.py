"""
Assemblage du dossier de présentation architecturale VILLA AURA (PDF, A3 paysage + A4 portrait).
Usage : python dossier.py  -> pdf_final/VILLA_AURA_Dossier_Architectural_APS.pdf
"""
from __future__ import annotations
import os, math, datetime
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.lib.utils import ImageReader
from reportlab.platypus import Paragraph, Table, TableStyle
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.colors import HexColor, white, Color
from reportlab.lib.enums import TA_JUSTIFY, TA_LEFT, TA_CENTER

import model as M
import plans as PL
import budget as BU
from style import *

register_fonts()
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
EXT = os.path.join(ROOT, "rendus_exterieurs")
INT = os.path.join(ROOT, "rendus_interieurs")
OUT = os.path.join(ROOT, "pdf_final", "VILLA_AURA_Dossier_Architectural_APS.pdf")

ST = {
    "body": ParagraphStyle("body", fontName="Inter", fontSize=8.6, leading=12.6, textColor=INK, alignment=TA_JUSTIFY, spaceAfter=5),
    "bodyL": ParagraphStyle("bodyL", fontName="Inter", fontSize=8.6, leading=12.6, textColor=INK, alignment=TA_LEFT, spaceAfter=4),
    "small": ParagraphStyle("small", fontName="Inter", fontSize=7.2, leading=10, textColor=GREY),
    "cell": ParagraphStyle("cell", fontName="Inter", fontSize=7.0, leading=9.0, textColor=INK),
    "cellb": ParagraphStyle("cellb", fontName="Inter-SemiBold", fontSize=7.0, leading=9.0, textColor=INK),
    "cellw": ParagraphStyle("cellw", fontName="Inter-SemiBold", fontSize=7.0, leading=9.0, textColor=white),
    "h2": ParagraphStyle("h2", fontName="Inter-SemiBold", fontSize=11.5, leading=15, textColor=INK, spaceBefore=6, spaceAfter=4),
    "h3": ParagraphStyle("h3", fontName="Inter-SemiBold", fontSize=9.2, leading=12.5, textColor=BRONZE, spaceBefore=5, spaceAfter=2),
    "lead": ParagraphStyle("lead", fontName="Display-Light", fontSize=13.5, leading=19, textColor=INK, spaceAfter=8),
    "quote": ParagraphStyle("quote", fontName="Display-Light", fontSize=17, leading=23, textColor=INK),
}

# ============================================================================ moteur de pages
PAGES = []          # (fonction, format, section, titre pour sommaire ou None)


def page(fmt, section, toc=None):
    def deco(fn):
        PAGES.append((fn, fmt, section, toc))
        return fn
    return deco


class Doc:
    def __init__(self, path):
        self.c = rl_canvas.Canvas(path, pagesize=A3L)
        self.c.setTitle("VILLA AURA — Dossier de présentation architecturale (APS)")
        self.c.setAuthor("Équipe de conception VILLA AURA")
        self.c.setSubject("Villa contemporaine R+1 avec toit-terrasse — Abidjan — parcelle 9 × 30 m")
        self.c.setKeywords("architecture, villa, Abidjan, APS, plans, rendus 3D, budget, planning")
        self.n = 0
        self.toc = []


def P_(c, txt, style, x, y_top, w):
    """dessine un paragraphe, renvoie la position y du bas (en points)."""
    p = Paragraph(txt, ST[style] if isinstance(style, str) else style)
    _, h = p.wrap(w, 10000)
    p.drawOn(c, x, y_top - h)
    return y_top - h


def T_(c, data, colw, x, y_top, header=True, zebra=True, font=7.0, style_extra=None, head_bg=DARK):
    rows = []
    for i, r in enumerate(data):
        rows.append([Paragraph(str(v), ST["cellw"] if (header and i == 0) else ST["cell"]) if not isinstance(v, Paragraph) else v for v in r])
    t = Table(rows, colWidths=colw)
    ts = [("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 2.6), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.6),
          ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4), ("LINEBELOW", (0, 0), (-1, -1), 0.25, LIGHT)]
    if header:
        ts += [("BACKGROUND", (0, 0), (-1, 0), head_bg)]
    if zebra:
        for i in range(1 if header else 0, len(rows)):
            if i % 2 == 0:
                ts.append(("BACKGROUND", (0, i), (-1, i), CREAM))
    if style_extra:
        ts += style_extra
    t.setStyle(TableStyle(ts))
    _, h = t.wrap(sum(colw), 10000)
    t.drawOn(c, x, y_top - h)
    return y_top - h


def frame_a4(d: Doc, section, title, num=None):
    c = d.c
    W, H = A4P
    c.setFillColor(white); c.rect(0, 0, W, H, fill=1, stroke=0)
    c.setFillColor(DARK); c.rect(0, H - 14 * MM, W, 14 * MM, fill=1, stroke=0)
    c.setFont("Display", 9); c.setFillColor(white); c.drawString(15 * MM, H - 9 * MM, "VILLA AURA")
    c.setFont("Inter-Light", 7.5); c.setFillColor(SAND); c.drawRightString(W - 15 * MM, H - 9 * MM, section.upper())
    c.setFillColor(BRONZE); c.rect(15 * MM, H - 27 * MM, 12 * MM, 0.8, fill=1, stroke=0)
    c.setFont("Display", 19); c.setFillColor(INK); c.drawString(15 * MM, H - 36 * MM, title)
    footer(d, W)
    return H - 44 * MM


def frame_a3(d: Doc, section, title=None, dark=False):
    c = d.c
    W, H = A3L
    c.setFillColor(DARK if dark else white); c.rect(0, 0, W, H, fill=1, stroke=0)
    if title:
        c.setFont("Inter-Light", 8); c.setFillColor(SAND if dark else GREY); c.drawString(16 * MM, H - 12 * MM, "VILLA AURA  ·  " + section.upper())
        c.setFont("Display", 20); c.setFillColor(white if dark else INK); c.drawString(16 * MM, H - 23 * MM, title)
    footer(d, W, dark)


def footer(d: Doc, W, dark=False):
    c = d.c
    c.setFont("Inter", 7); c.setFillColor(SAND if dark else GREY)
    c.drawString(15 * MM, 8 * MM, "VILLA AURA · Dossier de conception APS · Indice A — 27/11/2026 · Document non contractuel, non valable pour exécution")
    c.setFont("Inter-SemiBold", 8); c.setFillColor(BRONZE)
    c.drawRightString(W - 15 * MM, 8 * MM, f"{d.n}")


def img(c, path, x, y, w, h, crop=True):
    """image ajustée (cover) dans le cadre."""
    if not os.path.exists(path):
        c.setFillColor(LIGHT); c.rect(x, y, w, h, fill=1, stroke=0)
        c.setFont("Inter", 9); c.setFillColor(GREY); c.drawCentredString(x + w / 2, y + h / 2, "rendu en cours : " + os.path.basename(path))
        return
    ir = ImageReader(path)
    iw, ih = ir.getSize()
    if crop:
        s = max(w / iw, h / ih)
        dw, dh = iw * s, ih * s
        c.saveState()
        p = c.beginPath(); p.rect(x, y, w, h); c.clipPath(p, stroke=0, fill=0)
        c.drawImage(ir, x + (w - dw) / 2, y + (h - dh) / 2, dw, dh)
        c.restoreState()
    else:
        s = min(w / iw, h / ih)
        c.drawImage(ir, x + (w - iw * s) / 2, y + (h - ih * s) / 2, iw * s, ih * s)


def fmtM(v):
    return f"{v / 1e6:,.1f}".replace(",", " ").replace(".", ",") + " M"


def fmtF(v):
    return f"{v:,.0f}".replace(",", " ") + " F"


S = M.surfaces()
B = BU.compute()
Q = B["q"]
CHECKS = M.checks()

# ============================================================================ pages
@page(A3L, "Couverture")
def p_cover(d):
    c = d.c; W, H = A3L
    img(c, os.path.join(EXT, "ext_06_nocturne.jpg"), 0, 0, W, H)
    c.setFillColor(Color(0.05, 0.05, 0.06, alpha=0.78)); c.rect(0, 0, 150 * MM, H, fill=1, stroke=0)
    c.setFillColor(BRONZE); c.rect(20 * MM, H - 60 * MM, 18 * MM, 1.2, fill=1, stroke=0)
    c.setFont("Inter-Medium", 9); c.setFillColor(SAND); c.drawString(20 * MM, H - 52 * MM, "DOSSIER DE PRÉSENTATION ARCHITECTURALE")
    c.setFont("Display", 54); c.setFillColor(white); c.drawString(19 * MM, H - 88 * MM, "VILLA")
    c.drawString(19 * MM, H - 108 * MM, "AURA")
    y = P_(c, "Villa contemporaine de très haut standing<br/>R+1 avec toit-terrasse aménagé", ParagraphStyle("cv", fontName="Display-Light", fontSize=15, leading=20, textColor=white), 20 * MM, H - 120 * MM, 120 * MM)
    rows = [("Lieu", "Abidjan — Côte d'Ivoire"), ("Parcelle", "9,00 × 30,00 m — 270 m²"), ("Surface de plancher", f"{S['sdp_total']:.0f} m²".replace(".", ",")),
            ("Programme", "4 chambres · 4 salles d'eau · patio · rooftop"), ("Phase", "Avant-projet sommaire (APS) — indice A"), ("Date", "27 novembre 2026")]
    y -= 14 * MM
    for k, v in rows:
        c.setFont("Inter-Medium", 7.5); c.setFillColor(SAND); c.drawString(20 * MM, y, k.upper())
        c.setFont("Inter", 10); c.setFillColor(white); c.drawString(62 * MM, y, v)
        y -= 8 * MM
    c.setFont("Inter-Light", 7.5); c.setFillColor(HexColor("#bdbab3"))
    c.drawString(20 * MM, 16 * MM, "Équipe de conception : architecture · architecture intérieure · structure · fluides · modélisation 3D · économie de la construction")
    c.drawString(20 * MM, 11 * MM, "Rendu nocturne — éclairage architectural (modélisation Blender / Cycles)")


@page(A4P, "Sommaire")
def p_toc(d):
    c = d.c
    y0 = frame_a4(d, "Sommaire", "Sommaire")
    W, H = A4P
    colw = (W - 36 * MM) / 2
    xs = [15 * MM, 15 * MM + colw + 6 * MM]
    col, y = 0, y0
    sec_last = None
    bottom = 18 * MM
    for (num, section, title) in d.toc_entries:
        need = (11 * MM if section != sec_last else 0) + 4.4 * MM
        if y - need < bottom:
            col += 1; y = y0
        x = xs[min(col, 1)]
        if section != sec_last:
            y -= 3 * MM
            c.setFont("Inter-SemiBold", 8.6); c.setFillColor(BRONZE); c.drawString(x, y, section.upper())
            y -= 5 * MM
            sec_last = section
        t = title if len(title) < 52 else title[:50] + "…"
        c.setFont("Inter", 7.6); c.setFillColor(INK); c.drawString(x + 3 * MM, y, t)
        c.setStrokeColor(LIGHT); c.setDash([0.6, 1.6]); c.setLineWidth(0.5)
        c.line(x + 4 * MM + c.stringWidth(t, "Inter", 7.6), y + 1, x + colw - 7 * MM, y + 1); c.setDash()
        c.setFont("Inter-SemiBold", 7.6); c.drawRightString(x + colw, y, str(num))
        y -= 4.4 * MM


@page(A4P, "01 · Présentation", "Le projet en bref")
def p_brief(d):
    c = d.c; W, H = A4P
    y = frame_a4(d, "01 · Présentation", "Le projet en bref")
    y = P_(c, "VILLA AURA est une maison urbaine de très haut standing conçue pour une parcelle étroite et profonde d'Abidjan (9 × 30 m). "
              "Le projet transforme cette contrainte en atout : un volume linéaire tendu entre rue et jardin, un cadre monumental en béton blanc, "
              "un patio tropical au cœur de la maison et un toit-terrasse habité.", "lead", 15 * MM, y, W - 30 * MM)
    y -= 4 * MM
    figs = [(f"{S['sdp_total']:.0f}".replace(".", ","), "m² de surface de plancher"), (f"{S['ces'] * 100:.0f} %", "d'emprise au sol (CES)"),
            ("4", "chambres dont une suite de 42 m²"), (f"{S['toit_terrasse_utile']:.0f}", "m² de toit-terrasse"), ("2", "places de stationnement"),
            (f"{Q['pv_kwc']:.1f}".replace(".", ","), "kWc photovoltaïques")]
    bw = (W - 30 * MM) / 3
    for i, (v, lab) in enumerate(figs):
        x = 15 * MM + (i % 3) * bw; yy = y - (i // 3) * 26 * MM
        c.setFillColor(CREAM); c.rect(x, yy - 22 * MM, bw - 3 * MM, 22 * MM, fill=1, stroke=0)
        c.setFont("Display", 22); c.setFillColor(BRONZE); c.drawString(x + 4 * MM, yy - 11 * MM, v)
        c.setFont("Inter", 7.8); c.setFillColor(INK); c.drawString(x + 4 * MM, yy - 17 * MM, lab)
    y -= 56 * MM
    img(c, os.path.join(EXT, "ext_02_aerienne_45.jpg"), 15 * MM, y - 70 * MM, W - 30 * MM, 70 * MM)
    y -= 75 * MM
    col = (W - 36 * MM) / 2
    y1 = P_(c, "<b>Une maison tournée vers l'intérieur.</b> Côté rue, la villa se présente par un cadre de béton blanc qui suspend l'étage au-dessus du parking. "
               "Derrière cette façade sobre et protectrice s'enchaînent un hall en longueur, la cuisine à îlot, la salle à manger ouverte sur le patio végétal et le salon "
               "largement vitré sur la terrasse et le jardin.", "body", 15 * MM, y, col)
    y2 = P_(c, "<b>Une maison bioclimatique.</b> Le mur mitoyen aveugle à l'ouest, les ailettes au nord, les casquettes à l'est et les volets bois au sud protègent du soleil. "
               "Le patio et la verrière d'escalier créent un tirage naturel qui ventile la maison. La toiture isolée porte les panneaux solaires, la pergola et un jardin suspendu.",
            "body", 15 * MM + col + 6 * MM, y, col)


@page(A3L, "01 · Présentation", "Concept architectural")
def p_concept(d):
    c = d.c; W, H = A3L
    frame_a3(d, "01 · Concept architectural", "Un cadre, un patio, un toit habité")
    img(c, os.path.join(EXT, "ext_01_facade_principale.jpg"), 16 * MM, 22 * MM, 236 * MM, 236 * MM * 1125 / 1800)
    x = 262 * MM; w = W - x - 16 * MM
    y = H - 34 * MM
    ideas = [
        ("Le cadre monumental", "Un portique de béton architectural blanc de 0,35 m encadre l'étage et le suspend 1,50 m au-dessus du parking. Il donne à une façade de 7 m l'échelle d'un édifice et abrite l'entrée."),
        ("La peau filtrante", "Le mur-rideau, en retrait de 0,50 m, est rythmé par des ailettes verticales en aluminium bronze : intimité, protection solaire, ombres mouvantes."),
        ("L'axe de perspective", "De la porte pivotante au jardin, une perspective de 20 m traverse hall, cuisine, salle à manger et salon : la parcelle étroite devient une galerie."),
        ("Le patio tropical", "Un vide de 2,40 × 2,60 m, ouvert sur le ciel et planté d'un frangipanier et d'un mur végétal, éclaire le cœur de la maison et crée l'effet cheminée."),
        ("Le toit habité", "La cinquième façade accueille un lounge sous pergola bioclimatique, une cuisine d'été, un coin détente, des jardinières et l'énergie solaire."),
        ("Matières", "Béton blanc, pierre naturelle, bois exotique, aluminium bronze et verre : une palette sobre, durable sous climat tropical humide."),
    ]
    for t, txt in ideas:
        c.setFillColor(BRONZE); c.rect(x, y + 1, 6 * MM, 0.8, fill=1, stroke=0)
        y = P_(c, f"<font name='Inter-SemiBold' size='10.5'>{t}</font>", "bodyL", x, y - 2 * MM, w)
        y = P_(c, txt, "body", x, y, w) - 4 * MM


@page(A4P, "01 · Présentation", "Adaptation au climat d'Abidjan")
def p_climate(d):
    c = d.c; W, H = A4P
    y = frame_a4(d, "01 · Présentation", "Adaptation au climat d'Abidjan")
    y = P_(c, "Abidjan (≈ 5° N) connaît un climat tropical humide : températures de 24 à 32 °C toute l'année, humidité relative de 70 à 90 %, "
              "≈ 1 800 mm de pluie par an concentrés d'avril à juillet et d'octobre à novembre, soleil proche du zénith. Les principaux leviers de confort sont la protection solaire, "
              "la ventilation, la gestion de l'eau et l'inertie protégée.", "body", 15 * MM, y, W - 30 * MM)
    # schéma de coupe bioclimatique
    x0, y0, k = 22 * MM, y - 92 * MM, 5.6 * MM
    c.setStrokeColor(INK); c.setLineWidth(0.8)
    def Q_(u, z):
        return x0 + u * k, y0 + z * k
    c.setFillColor(HexColor("#efece6"))
    for (u1, z1, u2, z2) in [(5.5, 0.0, 25.5, 0.30), (4.0, 3.40, 25.5, 3.70), (4.0, 6.80, 25.5, 7.10), (0.0, 0.0, 0.0, 0.0)]:
        c.rect(*Q_(u1, z1), (u2 - u1) * k, (z2 - z1) * k, fill=1, stroke=1)
    for (u1, z1, u2, z2) in [(5.5, 0.3, 5.7, 3.4), (25.3, 0.3, 25.5, 3.4), (25.3, 3.7, 25.5, 6.8), (12.0, 7.1, 17.7, 9.9)]:
        c.rect(*Q_(u1, z1), (u2 - u1) * k, (z2 - z1) * k, fill=1, stroke=1)
    c.setFillColor(HexColor("#dfe8d4")); c.rect(*Q_(17.6, 0.3), 2.6 * k, 9.4 * k, fill=1, stroke=0)
    c.setFillColor(GREEN); c.setFont("Inter-SemiBold", 7); c.drawCentredString(*Q_(18.9, 1.2), "PATIO")
    c.setStrokeColor(GREY); c.setLineWidth(0.5); c.line(*Q_(-1, 0), *Q_(31, 0))
    c.setFillColor(HexColor("#d8a84a")); c.circle(*Q_(16, 14.8), 3.2 * MM, fill=1, stroke=0)
    c.setStrokeColor(HexColor("#d8a84a")); c.setLineWidth(1.2)
    for u in (8, 13, 21, 26):
        c.line(*Q_(16 + (u - 16) * 0.25, 14), *Q_(u, 8.4))
    c.setFont("Inter-SemiBold", 7); c.setFillColor(HexColor("#a87b1e")); c.drawString(*Q_(17.5, 14.6), "Soleil zénithal : la toiture isolée et la pergola protègent")
    def arrow(pts, col, lab=None, lp=None):
        c.setStrokeColor(col); c.setFillColor(col); c.setLineWidth(1.4)
        for a, b in zip(pts, pts[1:]):
            c.line(*Q_(*a), *Q_(*b))
        ax, ay = Q_(*pts[-1]); bx, by = Q_(*pts[-2]); ang = math.atan2(ay - by, ax - bx)
        p = c.beginPath(); p.moveTo(ax, ay); p.lineTo(ax - 7 * math.cos(ang - 0.4), ay - 7 * math.sin(ang - 0.4)); p.lineTo(ax - 7 * math.cos(ang + 0.4), ay - 7 * math.sin(ang + 0.4)); p.close(); c.drawPath(p, fill=1, stroke=0)
        if lab:
            c.setFont("Inter-SemiBold", 6.8); c.drawString(*Q_(*lp), lab)
    arrow([(30, 1.4), (24, 1.6), (19.5, 2.2), (18.9, 5.0), (17.0, 8.6), (15.5, 10.8)], CYAN, "Air frais du jardin → patio → verrière (effet cheminée)", (20.2, 10.6))
    arrow([(1.5, 4.5), (3.8, 4.5)], HexColor("#2a9d8f"), "Brise de mer (SW)", (0.0, 5.2))
    arrow([(10, 7.6), (10, 11.2)], HexColor("#2a9d8f"))
    arrow([(8, 7.2), (6.8, 7.2), (6.8, 1.2), (6.0, 0.2)], BLUE, "Pluie : toiture → descentes EP → citerne", (-0.5, 9.2))
    c.setFont("Inter", 6.5); c.setFillColor(GREY); c.drawString(x0, y0 - 12, "Schéma de principe — coupe longitudinale (rue à gauche, jardin à droite)")
    y = y0 - 22
    data = [["Enjeu climatique", "Réponse architecturale", "Effet attendu"],
            ["Rayonnement solaire intense", "Façade ouest aveugle (mitoyenneté), ailettes nord, casquettes est 0,75 m, volets bois et balcon sud, vitrages g ≤ 0,35, toiture isolée + pergola", "Réduction des apports solaires et des besoins de climatisation"],
            ["Chaleur et humidité", "Patio central + verrière motorisée (tirage thermique), ventilation traversante est → patio, brasseurs d'air", "Confort sans climatisation une grande partie de l'année"],
            ["Pluies tropicales intenses", "RDC à +0,30, débords et casquettes, étanchéité multicouche, descentes Ø100 dimensionnées, sols drainants, citerne de récupération", "Protection contre infiltrations et ruissellement, réutilisation de l'eau"],
            ["Corrosion saline / humidité", "Aluminium anodisé, inox 316, bois exotiques durables (iroko, teck), enduits minéraux, peinture siloxane", "Durabilité et entretien réduit"],
            ["Coupures réseau", "Photovoltaïque + onduleur hybride, batteries en option, citerne 10 m³ + surpresseur", "Résilience énergétique et hydraulique"]]
    T_(c, data, [42 * MM, 88 * MM, 50 * MM], 15 * MM, y)


@page(A4P, "02 · Terrain", "Caractéristiques du terrain et hypothèses d'implantation")
def p_site(d):
    c = d.c; W, H = A4P
    y = frame_a4(d, "02 · Terrain et implantation", "Terrain et hypothèses d'implantation")
    y = P_(c, "Le terrain mesure 9,00 m de façade sur 30,00 m de profondeur (270 m²). Faute de certificat d'urbanisme à ce stade, l'implantation repose sur des "
              "<b>hypothèses réglementaires prudentes</b>, courantes pour les lotissements résidentiels d'Abidjan, qui devront être <b>vérifiées avant de figer le projet</b> "
              "(cahier des charges du lotissement, règlement communal, MCLU).", "body", 15 * MM, y, W - 30 * MM)
    data = [["Paramètre", "Hypothèse retenue", "Projet", "Statut"],
            ["Recul sur voie", "≥ 4,00 m", "Étage à 4,00 m · RDC à 5,50 m", "À vérifier"],
            ["Recul de fond de parcelle", "≥ 4,00 m", "RDC à 4,50 m · balcon à 3,00 m", "À vérifier"],
            ["Limite séparative ouest", "Mitoyenneté autorisée (mur aveugle)", "Bâti en limite, aucune vue", "À vérifier"],
            ["Limite séparative est", "Recul ≥ 2,00 m (vues droites ≥ 1,90 m)", "Recul 2,00 m, jardin latéral", "À vérifier"],
            ["Coefficient d'emprise au sol", "≤ 60 %", f"{S['ces'] * 100:.1f} % ({S['ces_avec_porte_a_faux'] * 100:.1f} % avec porte-à-faux)".replace(".", ","), "Conforme à l'hypothèse"],
            ["Hauteur maximale", "≤ 11,00 m (R+1 + édicules)", "9,90 m (édicule)", "Conforme à l'hypothèse"],
            ["Stationnement", "2 places sur la parcelle", "2 places 2,50 × 4,80 m", "Conforme à l'hypothèse"],
            ["Altitude du RDC", "Au-dessus des eaux de ruissellement", "+0,30 m / TN", "À caler sur le levé topo"]]
    y = T_(c, data, [42 * MM, 52 * MM, 52 * MM, 34 * MM], 15 * MM, y - 3 * MM) - 6 * MM
    # petit plan de masse vectoriel
    c.saveState(); c.scale(MM, MM)
    v = PL.PlanView(22, (y / MM) - 52, 5.0)
    PL.draw_site(c, v, detail=False)
    v.fill(c, M.GF["x1"], M.GF["y1"], M.GF["x2"], M.GF["y2"], fill=HexColor("#4a4a4c"))
    v.fill(c, M.PATIO["x1"], M.PATIO["y1"], M.PATIO["x2"], M.PATIO["y2"], fill=HexColor("#dfe8d4"))
    c.setStrokeColor(RED); c.setLineWidth(0.3); c.setDash([2, 1]); v.fill(c, 0, 0, 9, 30, stroke=RED, w=0.3)
    v.line(c, 0, 4.0, 9, 4.0); v.line(c, 0, 26.0, 9, 26.0); v.line(c, 7.0, 0, 7.0, 30); c.setDash()
    PL.text(c, v.p(4.5, -1.0)[0] - 3, v.p(4.5, -1.0)[1], "RUE (N)", 2.2, "Inter-SemiBold", GREY, "c", rot=90)
    PL.text(c, v.p(3.5, 15.5)[0], v.p(3.5, 15.5)[1] - 0.8, "VILLA AURA", 2.4, "Inter-Bold", white, "c")
    PL.north_arrow(c, 182, (y / MM) - 30, 180)
    c.restoreState()
    y -= 60 * MM
    y = P_(c, "<b>Études préalables indispensables</b> : levé topographique et bornage contradictoire ; étude géotechnique G2 AVP (nature du sol, portance, nappe "
              "phréatique, risque de tassement — fréquents sur les sols sableux et argileux d'Abidjan) ; vérification de l'existence des réseaux (CIE, SODECI, assainissement ONAS) "
              "et de leur capacité ; titre foncier / ACD et servitudes éventuelles.", "body", 15 * MM, y, W - 30 * MM)


@page(A4P, "03 · Programme", "Programme architectural et surfaces")
def p_prog(d):
    c = d.c; W, H = A4P
    y = frame_a4(d, "03 · Programme", "Programme et répartition des surfaces")
    rows = [["Niveau", "Code", "Espace", "Surface", "Programme demandé"]]
    req = {"R01": "Chambre d'amis + SdB privative", "R02": "SdB privative", "R03": "Buanderie", "R04": "Hall d'entrée prestigieux", "R05": "WC visiteurs",
           "R07": "Espace technique", "R08": "Cellier / rangement", "R09": "Cuisine américaine avec îlot", "R10": "Escalier architectural", "R11": "(proposition) patio",
           "R12": "Salle à manger ouverte", "R13": "Grand salon contemporain", "E01": "Chambre supplémentaire", "E02": "Chambre supplémentaire", "E03": "Salle de bain commune",
           "E04": "Espace familial / salon privé", "E06": "Dressing spacieux", "E07": "SdB parentale (douche italienne, double vasque)", "E08": "Suite parentale de luxe", "E10": "Balcon moderne",
           "T01": "Accès toit", "T02": "Espace technique", "T03": "Espace barbecue", "T04": "Coin détente", "T05": "Lounge + pergola", "T06": "Équipements (PV, CVC)"}
    for r in M.ROOMS:
        if r.code in ("R06", "E05", "E09"):
            continue
        rows.append([M.LEVELS[r.level]["code"], r.code, r.name, f"{r.area:.2f} m²".replace(".", ","), req.get(r.code, "")])
    y = T_(c, rows, [14 * MM, 13 * MM, 48 * MM, 20 * MM, 85 * MM], 15 * MM, y)
    y -= 5 * MM
    y = P_(c, "Le programme demandé est intégralement réalisé. Les espaces extérieurs du RDC complètent le programme : portail motorisé, 2 places de stationnement, "
              f"terrasse de {Q['deck_rdc']:.0f} m², jardin paysager avec lame d'eau et jardin latéral. Le local technique est logé sous l'escalier, le second en toiture. "
              "Les rangements sont intégrés dans les chambres, le dressing, le cellier et le salon familial.".replace(".0f", ""), "body", 15 * MM, y, W - 30 * MM)


@page(A4P, "03 · Programme", "Variantes et compromis")
def p_variants(d):
    c = d.c; W, H = A4P
    y = frame_a4(d, "03 · Programme", "Variantes d'implantation et compromis")
    y = P_(c, "Avec 9 m de façade, l'implantation dépend directement des règles de prospect. Trois scénarios ont été étudiés ; le scénario A est développé dans ce dossier.", "body", 15 * MM, y, W - 30 * MM)
    vs = [("A — RETENUE : mitoyenneté ouest + recul est 2 m + patio",
           "Largeur bâtie 7,00 m. Toutes les pièces de vie sont éclairées par la façade est, le patio ou les façades nord et sud. Programme complet, CES 49 %.",
           "Exige l'accord du règlement (ou du voisin) pour bâtir en limite ouest ; mur mitoyen coupe-feu, sans ouverture."),
          ("B — Double mitoyenneté (9,00 m) + 2 patios",
           "Gain d'environ 40 m² de plancher : chambre d'amis plus grande, bureau au RDC, buanderie séparée. Deux patios (2,4 × 3 m) apportent lumière et ventilation.",
           "Rarement autorisé en lotissement de villas ; pièces dépendantes des patios ; renforcement acoustique et coupe-feu sur deux murs mitoyens."),
          ("C — Recul de 3 m imposé sur les deux côtés (largeur bâtie 3,00 m)",
           "Inconstructible pour ce programme : 3 m intérieurs ne permettent pas de chambres conformes.",
           "Nécessiterait une dérogation ou un R+2 très étroit. À exclure, ou programme réduit à 2 chambres avec ascenseur.")]
    for t, a, b in vs:
        c.setFillColor(CREAM); c.rect(15 * MM, y - 30 * MM, W - 30 * MM, 28 * MM, fill=1, stroke=0)
        yy = P_(c, f"<font name='Inter-SemiBold' color='#8a6a45'>{t}</font>", "bodyL", 19 * MM, y - 3 * MM, W - 38 * MM)
        yy = P_(c, "<b>Atouts :</b> " + a, "bodyL", 19 * MM, yy, W - 38 * MM)
        P_(c, "<b>Limites :</b> " + b, "bodyL", 19 * MM, yy, W - 38 * MM)
        y -= 33 * MM
    y = P_(c, "Compromis assumés dans la variante A", "h2", 15 * MM, y, W - 30 * MM)
    items = ["<b>Buanderie compacte (3,25 m²)</b> en colonne lave-linge / sèche-linge avec bac ; le séchage se fait sur le jardin latéral ou en toiture.",
             "<b>Local technique RDC sous l'escalier (2,2 m²)</b>, complété par un local de 7,2 m² en toiture (onduleurs, batteries, ballon).",
             "<b>Pas de piscine</b> : l'emprise libre ne la permet pas. Une variante en toit-terrasse (bassin de nage de 2 × 4 m) est possible, avec structure renforcée et surcoût d'environ 25 à 40 M FCFA.",
             "<b>Chambre 3 de 13,8 m²</b>, légèrement plus petite que la chambre 2, pour libérer un dégagement confortable.",
             "<b>Balcon sur jardin</b> plutôt que sur rue : intimité et orientation favorable, le cadre de façade jouant le rôle de loggia côté rue.",
             "<b>Stationnement découvert</b> pour la 2e voiture, partiellement abrité par le porte-à-faux de 1,50 m."]
    for it in items:
        y = P_(c, "•  " + it, "bodyL", 17 * MM, y, W - 34 * MM)


def plan_page(fn, title):
    @page(A3L, "04 · Plans 2D", title)
    def _p(d, fn=fn):
        d.c.saveState(); d.c.scale(MM, MM)
        fn_inner(d.c, fn)
        d.c.restoreState()
        # numéro de page dossier (en bas à gauche, hors cartouche)
        d.c.setFont("Inter-SemiBold", 8); d.c.setFillColor(BRONZE); d.c.drawString(10 * MM, 3.5 * MM, f"page {d.n}")
    return _p


def fn_inner(c, fn):
    # les fonctions de planche appellent setup()/done() : on les neutralise pour les intégrer au dossier
    orig_setup, orig_done = PL.setup, PL.done
    PL.setup = lambda c_, size=A3L: (c_.setPageSize(size), c_.saveState())
    PL.done = lambda c_: c_.restoreState()
    try:
        fn(c)
    finally:
        PL.setup, PL.done = orig_setup, orig_done


for _fn, (_num, _title, _sc) in zip(PL.ALL_SHEETS, PL.SHEETS):
    plan_page(_fn, f"{_num} — {_title}")


EXT_VIEWS = [
    ("ext_01_facade_principale", "Vue frontale de la façade principale", "Le cadre monumental en béton blanc suspend l'étage au-dessus du parking. Mur-rideau en retrait, ailettes en aluminium bronze, RDC en pierre naturelle et porte pivotante en bois. Portail ouvert."),
    ("ext_02_aerienne_45", "Vue aérienne à 45°", "La villa dans sa parcelle : jardin latéral, patio central, toit-terrasse avec pergola, champ photovoltaïque et unités techniques regroupées derrière un écran de lames."),
    ("ext_03_laterale_gauche", "Vue latérale gauche (nord-ouest)", "Le volume en porte-à-faux, l'accès véhicules et la limite mitoyenne ouest (mur aveugle). Volumes voisins figurés de manière schématique."),
    ("ext_04_laterale_droite", "Vue latérale droite (façade est)", "Façade est sur le jardin latéral : casquettes en aluminium au-dessus de chaque baie, bardage et lames bois devant la suite, pergola en couronnement. Volume voisin est masqué pour la lisibilité."),
    ("ext_05_arriere", "Vue arrière (façade sud sur jardin)", "Baies coulissantes à galandage du salon, balcon de la suite en porte-à-faux, volets coulissants en lames bois, terrasse et jardin."),
    ("ext_06_nocturne", "Vue nocturne — éclairage architectural", "Bandeaux LED 3000 K en sous-face du porte-à-faux, rasants sur la pierre, intérieurs révélés derrière les ailettes ; éclairage du portail et des arbres."),
    ("ext_07_portail_parking", "Vue du portail et du stationnement", "Portail coulissant télescopique en lames d'aluminium noir, portillon avec visiophone, mur de clôture en pierre avec numéro rétroéclairé."),
    ("ext_08_terrasse_jardin", "Vue de la terrasse et du jardin", "Terrasse bois abritée par le balcon, salle à manger d'extérieur, salon ouvert, patio végétal visible en profondeur."),
    ("ext_09_toiture_terrasse", "Vue de la toiture-terrasse", "Lounge sous pergola bioclimatique, coin détente, cuisine d'été, jardinières et zone technique (PV, unités extérieures)."),
]
for _f, _t, _cap in EXT_VIEWS:
    def _mk(f=_f, t=_t, cap=_cap):
        @page(A3L, "05 · Rendus extérieurs", t)
        def _p(d):
            c = d.c; W, H = A3L
            frame_a3(d, "05 · Rendus extérieurs", None, dark=True)
            ih = W * 1125 / 1800
            img(c, os.path.join(EXT, f + ".jpg"), 0, H - min(ih, H - 34 * MM), W, min(ih, H - 34 * MM))
            c.setFillColor(DARK); c.rect(0, 0, W, 34 * MM, fill=1, stroke=0)
            c.setFont("Display", 16); c.setFillColor(white); c.drawString(16 * MM, 22 * MM, t)
            P_(c, cap, ParagraphStyle("cap", fontName="Inter-Light", fontSize=9, leading=12.5, textColor=SAND), 140 * MM, 27 * MM, 260 * MM)
            c.setFont("Inter-Light", 7); c.setFillColor(GREY); c.drawString(16 * MM, 15 * MM, "Visualisation 3D générée depuis le modèle paramétrique (Blender / Cycles) — ambiance indicative.")
    _mk()

INTERIORS = [
    ("int_01_salon", "Salon contemporain", "R13",
     {"Dimensions": "≈ 6,60 × 3,90 m + alcôve sur patio — 28,4 m² — HSP 3,00 m",
      "Couleurs": [("#efece6", "Blanc chaud"), ("#9c7a58", "Chêne fumé"), ("#2b2b2d", "Marbre noir"), ("#b47a52", "Terracotta"), ("#c9b99f", "Lin sable")],
      "Matériaux": "Plafond en lames de chêne sur fond noir, mur média en marbre noir veiné, menuiseries aluminium bronze",
      "Sol": "Grès cérame rectifié 120 × 120 effet pierre, joints 2 mm",
      "Éclairage": "Gorges LED périmétriques 2700 K, spots orientables encastrés dans les lames, lampadaire de lecture, scène « soirée » KNX",
      "Mobilier": "Canapé d'angle en lin sable, fauteuils terracotta, table basse en marbre, tapis en laine tissée",
      "Décoration": "Plantes d'intérieur (ficus, strelitzia), céramiques artisanales ivoiriennes, rideaux en lin occultants",
      "Équipements": "Écran 75\" intégré, enceintes encastrées, climatisation murale inverter, brasseur d'air, prise RJ45"}),
    ("int_02_salle_a_manger", "Salle à manger", "R12",
     {"Dimensions": "≈ 4,10 × 2,90 m — 11,9 m² ouverts sur salon et cuisine",
      "Couleurs": [("#efece6", "Blanc chaud"), ("#9c7a58", "Chêne"), ("#c9b99f", "Lin"), ("#2c2c2e", "Noir mat"), ("#5a7a4a", "Vert patio")],
      "Matériaux": "Table en chêne massif 220 × 100 sur pieds acier noir, enfilade en chêne le long du patio",
      "Sol": "Grès cérame 120 × 120, continuité avec la cuisine",
      "Éclairage": "Deux suspensions en papier washi au-dessus de la table, spots encastrés, lumière naturelle du patio",
      "Mobilier": "8 chaises tapissées lin, enfilade basse",
      "Décoration": "Vue sur le mur végétal du patio, vaisselle en céramique, bouquet tropical",
      "Équipements": "Baie coulissante 2,30 m sur jardin latéral, climatisation commune avec le séjour"}),
    ("int_03_cuisine", "Cuisine avec îlot central", "R09",
     {"Dimensions": "≈ 4,10 × 4,40 m — 15,6 m² + cellier 2,2 m²",
      "Couleurs": [("#2c4239", "Vert sapin laqué"), ("#f0ede8", "Quartz blanc"), ("#2e3032", "Anthracite"), ("#c8a26a", "Laiton"), ("#9c7a58", "Chêne")],
      "Matériaux": "Façades laquées vert sapin et anthracite, plan de travail et crédence en quartz blanc veiné, robinetterie laiton brossé",
      "Sol": "Grès cérame 120 × 120 antidérapant R10",
      "Éclairage": "3 suspensions en laiton au-dessus de l'îlot, LED sous meubles hauts, spots",
      "Mobilier": "Îlot 2,40 × 0,90 avec 2 tabourets, colonnes four / réfrigérateur intégrés 2,40 m",
      "Décoration": "Plantes aromatiques en pot, planches en bois d'iroko",
      "Équipements": "Plaque à induction, hotte inox 90 cm, four + micro-ondes, réfrigérateur américain intégré, lave-vaisselle, évier inox sous fenêtre, porte de service vers le jardin"}),
    ("int_04_suite_parentale", "Suite parentale", "E08",
     {"Dimensions": "≈ 42 m² (chambre + coin salon) — HSP 2,90 m — balcon sud 9,9 m²",
      "Couleurs": [("#efece6", "Blanc chaud"), ("#9c7a58", "Chêne"), ("#3b5268", "Bleu nuit"), ("#ddd5c6", "Lin crème"), ("#5a7a4a", "Vert patio")],
      "Matériaux": "Plafond en lames de chêne, tête de lit capitonnée en lin, menuiseries bronze",
      "Sol": "Parquet contrecollé chêne huilé, pose à l'anglaise",
      "Éclairage": "Liseuses orientables, gorge LED, lampes de chevet en céramique, scène « nuit » avec veilleuses LED au sol",
      "Mobilier": "Lit king size 180 × 200, coin salon (2 fauteuils, guéridon), meuble TV bas, coiffeuse",
      "Décoration": "Vue sur le mur végétal du patio, tapis laine, rideaux en lin et voilage",
      "Équipements": "Climatisation silencieuse, brasseur d'air, volets bois coulissants motorisés, TV, RJ45, prises USB-C"}),
    ("int_05_dressing", "Dressing", "E06",
     {"Dimensions": "≈ 1,80 × 3,50 m — 6,3 m² — traversant entre l'entrée de la suite et la chambre",
      "Couleurs": [("#9c7a58", "Chêne"), ("#2e3032", "Anthracite"), ("#c8a26a", "Laiton"), ("#efece6", "Blanc")],
      "Matériaux": "Placards toute hauteur en chêne, penderies et tiroirs à fermeture amortie, îlot à bijoux vitré",
      "Sol": "Parquet chêne",
      "Éclairage": "Profilés LED dans les penderies, détection de présence, spot central",
      "Mobilier": "Penderies doubles, tiroirs, étagères à chaussures, îlot central 1,00 × 0,40",
      "Décoration": "Miroir toute hauteur",
      "Équipements": "Déshumidification assurée par la ventilation (climat humide)"}),
    ("int_06_sdb_parentale", "Salle de bain principale", "E07",
     {"Dimensions": "≈ 2,20 × 4,50 m — 9,9 m²",
      "Couleurs": [("#f0ede8", "Marbre blanc"), ("#9c7a58", "Chêne"), ("#b8b8b8", "Inox brossé"), ("#e8e3da", "Pierre claire")],
      "Matériaux": "Murs en pierre claire grand format, meuble double vasque en chêne, plan en marbre",
      "Sol": "Pierre naturelle adoucie antidérapante, douche de plain-pied avec caniveau inox",
      "Éclairage": "Miroirs rétroéclairés, spots IP65, bandeau dépoli en partie haute (lumière naturelle et intimité)",
      "Mobilier": "Double vasque 1,80 m, niche de douche, rangements",
      "Décoration": "Plantes tropicales, linge en coton égyptien",
      "Équipements": "Douche italienne 2,10 × 1,20 avec pluie au plafond, WC suspendu, sèche-serviettes, VMC hygroréglable"}),
    ("int_07_chambre_2", "Chambre secondaire (chambre 2)", "E01",
     {"Dimensions": "≈ 3,40 × 4,45 m — 15,1 m² (chambre 3 : 13,8 m²)",
      "Couleurs": [("#efece6", "Blanc"), ("#9c7a58", "Chêne"), ("#7d9a7a", "Vert sauge"), ("#ddd5c6", "Lin")],
      "Matériaux": "Placard intégré toute hauteur en chêne, mur-rideau sur rue derrière les ailettes",
      "Sol": "Parquet contrecollé chêne",
      "Éclairage": "Spots encastrés, lampes de chevet, éclairage du bureau",
      "Mobilier": "Lit 160 × 200, 2 chevets, bureau 1,40 m, placard 2,85 ml",
      "Décoration": "Linge vert sauge, cadres, plantes",
      "Équipements": "Climatisation murale, brasseur d'air, RJ45, rideaux occultants"}),
    ("int_08_escalier", "Escalier architectural", "R10",
     {"Dimensions": "Escalier en U de 2 × 10 marches — emmarchement 1,10 m — 17 cm de hauteur × 28 cm de giron",
      "Couleurs": [("#9c7a58", "Chêne"), ("#a8a59f", "Béton brut"), ("#9fc3d6", "Verre"), ("#5a7a4a", "Végétal")],
      "Matériaux": "Marches en chêne massif sur crémaillère béton, mur noyau en béton brut, garde-corps en verre feuilleté",
      "Sol": "Paliers en chêne",
      "Éclairage": "LED intégrées sous le nez de marche, verrière zénithale",
      "Mobilier": "—",
      "Décoration": "Vue sur le patio végétal depuis le palier intermédiaire",
      "Équipements": "Verrière motorisée (ventilation naturelle + désenfumage)"}),
    ("int_09_hall", "Hall d'entrée", "R04",
     {"Dimensions": "≈ 3,10 × 5,00 m + galerie — 18,6 m² — HSP 3,00 m",
      "Couleurs": [("#f0ede8", "Marbre clair"), ("#d9c7a6", "Pierre"), ("#2b2b2d", "Noir"), ("#b47a52", "Terracotta")],
      "Matériaux": "Mur de façade en pierre naturelle continu de l'extérieur vers l'intérieur, porte pivotante en bois 1,20 × 3,00 m",
      "Sol": "Marbre clair grand format",
      "Éclairage": "Spots orientés sur les œuvres, applique au-dessus de la console, éclairage d'accueil automatique",
      "Mobilier": "Console en marbre noir, banquette, vestiaire intégré",
      "Décoration": "Œuvre d'art contemporaine, sculpture, grande plante",
      "Équipements": "Clavier domotique, écran de visiophone, centrale d'alarme, accès au WC visiteurs"}),
    ("int_10_salon_familial", "Salon familial de l'étage", "E04",
     {"Dimensions": "≈ 4,10 × 4,70 m — 19,3 m²",
      "Couleurs": [("#efece6", "Blanc"), ("#9c7a58", "Chêne"), ("#ddd5c6", "Lin"), ("#3b5268", "Bleu nuit")],
      "Matériaux": "Bibliothèque et meuble TV intégrés en chêne",
      "Sol": "Parquet contrecollé chêne",
      "Éclairage": "Spots, lampadaire, LED de bibliothèque",
      "Mobilier": "Canapé 3 places, fauteuil, table basse, bureau familial",
      "Décoration": "Livres, jeux, plantes",
      "Équipements": "TV, borne Wi-Fi 6, climatisation, brasseur d'air"}),
    ("int_11_terrasse", "Terrasse extérieure", "R13",
     {"Dimensions": f"≈ 8,60 × 2,30 m — {Q['deck_rdc']:.0f} m², abritée par le balcon (1,50 m)",
      "Couleurs": [("#8e6a4a", "Bois teck"), ("#ddd5c6", "Toile écrue"), ("#4a4a4c", "Basalte"), ("#5a7a4a", "Végétal")],
      "Matériaux": "Lames en bois exotique (ipé / teck) ou composite, bassin et mur d'eau en basalte",
      "Sol": "Lames 145 mm sur lambourdes et plots",
      "Éclairage": "Bandeau LED en sous-face du balcon, projecteurs de jardin encastrés",
      "Mobilier": "Salon de jardin, table 6 personnes, bains de soleil",
      "Décoration": "Flamboyant, palmier, bananier, massifs tropicaux",
      "Équipements": "Prise extérieure IP55, arrosage automatique, éclairage de la lame d'eau"}),
    ("int_12_rooftop", "Toit-terrasse (rooftop)", "T05",
     {"Dimensions": f"≈ {S['toit_terrasse_utile']:.0f} m² aménagés : lounge 32 m², barbecue 16 m², détente 14 m²",
      "Couleurs": [("#2c2c2e", "Aluminium noir"), ("#8e6a4a", "Composite bois"), ("#ddd5c6", "Toile"), ("#f4f2ee", "Béton blanc")],
      "Matériaux": "Pergola bioclimatique à lames orientables, jardinières en béton blanc, garde-corps en verre",
      "Sol": "Lames composites et dalles sur plots",
      "Éclairage": "LED intégrées à la pergola, appliques basses, guirlandes",
      "Mobilier": "Canapés et méridienne d'extérieur, table 6 personnes, bains de soleil",
      "Décoration": "Jardin suspendu (graminées, lauriers, plantes aromatiques)",
      "Équipements": "Cuisine d'été avec barbecue et évier, prise extérieure, enceintes, point d'eau d'arrosage"}),
]
for _f, _t, _code, _spec in INTERIORS:
    def _mk(f=_f, t=_t, code=_code, spec=_spec):
        @page(A3L, "06 · Rendus intérieurs", t)
        def _p(d):
            c = d.c; W, H = A3L
            frame_a3(d, "06 · Rendus intérieurs", None)
            folder = EXT if f in ("int_11_terrasse", "int_12_rooftop") and not os.path.exists(os.path.join(INT, f + ".jpg")) else INT
            iw = 292 * MM; ih = iw * 1125 / 1800
            img(c, os.path.join(folder, f + ".jpg"), 0, H - ih, iw, ih)
            room = next((r for r in M.ROOMS if r.code == code), None)
            # plan-repère du niveau avec la pièce en surbrillance
            if room:
                lvl = room.level
                c.saveState(); c.scale(MM, MM)
                v = PL.PlanView(-12, 22, 9.0)
                p = c.beginPath(); p.rect(14, 12, 278, 78); c.clipPath(p, stroke=0, fill=0)
                for q in room.rects:
                    v.fill(c, *q, fill=HexColor("#ead7b8"))
                PL.draw_level(c, v, lvl, labels=False, light=True)
                for q in room.rects:
                    v.fill(c, *q, stroke=BRONZE, w=0.5)
                bx = max(room.rects, key=lambda q: (q[2] - q[0]) * (q[3] - q[1]))
                px, py = v.p((bx[0] + bx[2]) / 2, (bx[1] + bx[3]) / 2)
                PL.text(c, px, py - 0.8, room.name, 2.4, "Inter-SemiBold", BRONZE, "c")
                c.restoreState()
                c.setFont("Inter-Medium", 7); c.setFillColor(GREY)
                c.drawString(16 * MM, 96 * MM, f"PLAN-REPÈRE · {M.LEVELS[lvl]['label'].upper()} (rue à gauche, jardin à droite)")
            x = iw + 10 * MM; w = W - x - 12 * MM
            c.setFont("Inter-Light", 7.5); c.setFillColor(GREY); c.drawString(x, H - 16 * MM, "VILLA AURA · ARCHITECTURE INTÉRIEURE")
            y = P_(c, t, ParagraphStyle("t", fontName="Display", fontSize=17, leading=21, textColor=INK), x, H - 20 * MM, w) - 3 * MM
            if room:
                c.setFont("Inter-Medium", 8); c.setFillColor(BRONZE); c.drawString(x, y, f"{M.LEVELS[room.level]['label']} · {room.code} · {room.area:.1f} m²".replace(".", ",")); y -= 6 * MM
            for k, v in spec.items():
                y -= 1.6 * MM
                c.setFillColor(BRONZE); c.rect(x, y + 1.5, 4 * MM, 0.6, fill=1, stroke=0)
                c.setFont("Inter-SemiBold", 7.2); c.setFillColor(INK); c.drawString(x + 6 * MM, y, k.upper())
                y -= 4.2 * MM
                if k == "Couleurs":
                    sw = min(16 * MM, w / len(v) - 2 * MM)
                    for i, (hx, nm) in enumerate(v):
                        c.setFillColor(HexColor(hx)); c.setStrokeColor(LIGHT); c.rect(x + i * (sw + 2 * MM), y - 9 * MM, sw, 10 * MM, fill=1, stroke=1)
                        c.setFont("Inter", 5.6); c.setFillColor(GREY); c.drawString(x + i * (sw + 2 * MM), y - 12 * MM, nm[:14])
                    y -= 16 * MM
                else:
                    y = P_(c, v, ParagraphStyle("sp", fontName="Inter", fontSize=7.8, leading=10.6, textColor=INK), x, y + 2.5, w) - 3.2 * MM
        _p.__name__ = f
    _mk()


@page(A3L, "07 · Matériaux", "Palette des matériaux et finitions")
def p_materials(d):
    c = d.c; W, H = A3L
    frame_a3(d, "07 · Matériaux et finitions", "Palette des matériaux")
    mats = [("#f4f2ee", "Béton architectural blanc", "Cadre de façade, dalles apparentes, jardinières", "Béton autoplaçant teinté, coffrage bois raboté, hydrofuge"),
            ("#d9c7a6", "Pierre naturelle", "Façade RDC nord, mur du hall, mur de clôture", "Travertin ou granit local, finition adoucie, fixation agrafée inox"),
            ("#9c6b43", "Bois exotique", "Claustra, lames de façade, porte d'entrée, volets", "Iroko / teck certifié, saturateur incolore anti-UV, entretien annuel"),
            ("#7b6a55", "Aluminium anodisé bronze", "Menuiseries, ailettes, casquettes", "Anodisation classe 20 µm (milieu marin), rupture de pont thermique"),
            ("#2c2c2e", "Aluminium thermolaqué noir", "Portail, pergola, cadres de verrières", "Laquage qualité marine (Qualimarine)"),
            ("#9fc3d6", "Vitrage à contrôle solaire", "Baies, mur-rideau, garde-corps", "Feuilleté 44.2, faible émissivité, g ≤ 0,35, Ug ≈ 1,1"),
            ("#efece6", "Enduit minéral blanc", "Façades est et sud, mur mitoyen", "Enduit hydraulique + peinture siloxane respirante"),
            ("#4a4a4c", "Basalte / pierre sombre", "Emmarchements, socles, bassin", "Finition flammée antidérapante"),
            ("#b48c63", "Parquet chêne", "Chambres, suite, salon familial, escalier", "Contrecollé huilé, pose collée sur chape, résistant à l'humidité"),
            ("#e8e3da", "Grès cérame grand format", "Séjour, cuisine, salle à manger", "120 × 120 rectifié, effet pierre, R10 en cuisine"),
            ("#f0ede8", "Marbre / pierre claire", "Hall, salles de bain", "Marbre adouci ou pierre calcaire, traitement oléofuge"),
            ("#8e6a4a", "Bois composite", "Terrasses, toit-terrasse, balcon", "Lames sur plots, classe 4, anti-UV")]
    cols, rows = 4, 3
    bw, bh = (W - 32 * MM) / cols, (H - 50 * MM) / rows
    for i, (hx, name, use, spec) in enumerate(mats):
        x = 16 * MM + (i % cols) * bw; y = H - 32 * MM - (i // cols + 1) * bh
        c.setFillColor(HexColor(hx)); c.rect(x, y + bh * 0.42, bw - 5 * MM, bh * 0.55, fill=1, stroke=0)
        c.setStrokeColor(Color(0, 0, 0, alpha=0.06)); c.setLineWidth(0.4)
        for k in range(14):
            c.line(x, y + bh * 0.42 + k * bh * 0.04, x + bw - 5 * MM, y + bh * 0.42 + k * bh * 0.04 + (2 if "Bois" in name or "bois" in name or "Parquet" in name else 0))
        yy = P_(c, f"<font name='Inter-SemiBold' size='9'>{name}</font>", "bodyL", x, y + bh * 0.38, bw - 7 * MM)
        yy = P_(c, use, ParagraphStyle("u", fontName="Inter-Medium", fontSize=7.4, leading=9.6, textColor=BRONZE), x, yy, bw - 7 * MM)
        P_(c, spec, ParagraphStyle("s", fontName="Inter", fontSize=7.2, leading=9.6, textColor=GREY), x, yy - 1, bw - 7 * MM)


@page(A4P, "08 · Structure", "Structure et génie civil")
def p_struct(d):
    c = d.c; W, H = A4P
    y = frame_a4(d, "08 · Structure et génie civil", "Structure et génie civil (principes)")
    c.setFillColor(HexColor("#fbeeee")); c.rect(15 * MM, y - 17 * MM, W - 30 * MM, 16 * MM, fill=1, stroke=0)
    P_(c, "<b>Avertissement :</b> les principes ci-dessous sont prévisionnels. Aucune dimension structurelle n'est définitive. Le dimensionnement (sections, ferraillages, fondations) "
          "sera établi par un ingénieur structure qualifié sur la base de l'étude géotechnique, puis visé par un contrôleur technique.", "bodyL", 18 * MM, y - 3 * MM, W - 36 * MM)
    y -= 21 * MM
    blocks = [
        ("Étude géotechnique", "Mission G2 AVP puis G2 PRO (norme NF P 94-500 ou équivalent) : 2 à 3 sondages pressiométriques à au moins 10 m de profondeur, essais d'identification, "
         "relevé de la nappe. Le rapport détermine la contrainte admissible, le type de fondations et les précautions (sols sableux lâches, argiles gonflantes, remblais)."),
        ("Fondations", "À déterminer selon le sol. Hypothèse de base pour un sol de portance correcte : semelles isolées sous poteaux et filantes sous murs porteurs, reliées par des longrines. "
         "Alternatives possibles : radier général (sol médiocre ou nappe haute) ou pieux / micropieux (sol compressible). Le mur mitoyen exige un relevé de l'existant voisin et, si besoin, des semelles excentrées."),
        ("Structure porteuse", "Ossature en béton armé (poteaux, poutres, chaînages) avec remplissage en blocs de béton de 20 cm (façades) et 10 cm (cloisons). "
         "Le porte-à-faux de 1,50 m de l'étage et du balcon est repris par des poutres en console encastrées dans la trame, ou par une dalle épaissie avec retombées noyées : solution à arrêter par le BET."),
        ("Poteaux et poutres", "La trame transversale de 6,60 m intérieurs autorise des poutres sans appui intermédiaire. Retombées à intégrer dans les faux plafonds (HSP 3,00 m au RDC). "
         "Les sections indicatives (poteaux de 20 × 30 à 25 × 40, poutres de 20 × 45 à 25 × 55) sont à confirmer par le calcul."),
        ("Dalles", "Dalles pleines en béton armé (ou dalles à corps creux selon le BET) pour l'étage, la toiture accessible (charges : jardinières, pergola, PV, CVC, public) et le balcon. "
         "Trémies : escalier (2,40 × 3,70 m) et patio (2,40 × 2,60 m) bordées de poutres. Dallage du RDC en béton armé sur hérisson et film polyane."),
        ("Escaliers", "Escalier en U en béton armé coulé en place, appuyé sur le mur noyau central, marches habillées de chêne ; 20 marches de 17 cm et giron de 28 cm par niveau."),
        ("Étanchéité", "Toiture-terrasse accessible : pare-vapeur, isolant, étanchéité bicouche SBS, protection par plots et dalles ou lames ; relevés de 15 cm minimum. "
         "Balcon et terrasses : étanchéité sous carrelage ou platelage. Pièces humides : système d'étanchéité liquide (SPEC) sous carrelage. Soubassement : coupure de capillarité."),
        ("Isolation thermique", "Isolant en toiture (PSE / XPS, 8 cm minimum à valider), vitrages à contrôle solaire, protections solaires extérieures. "
         "En option : doublage isolant des façades est et sud et rupteurs de ponts thermiques au droit des porte-à-faux."),
        ("Eaux pluviales", "Pentes de 1,5 à 2 % vers 5 avaloirs avec trop-pleins ; descentes Ø100 en façade est ; patio équipé d'un siphon de sol ; "
         "récupération vers la citerne de 10 m³ (arrosage) et surverse vers le caniveau. Sur la parcelle : pavés drainants et noue plantée."),
    ]
    for t, txt in blocks:
        y = P_(c, t, "h3", 15 * MM, y, W - 30 * MM)
        y = P_(c, txt, "body", 15 * MM, y, W - 30 * MM)


@page(A4P, "09 · Installations techniques", "Installations techniques et domotique")
def p_tech(d):
    c = d.c; W, H = A4P
    y = frame_a4(d, "09 · Installations techniques", "Villa intelligente et installations techniques")
    prod = Q["pv_kwc"] * 1300
    data = [["Système", "Solution proposée", "Remarques"],
            ["Éclairage connecté", "Bus KNX (ou DALI-2) : variation, scènes, détection de présence dans les circulations, pilotage par application", "Compatible avec les assistants vocaux"],
            ["Climatisation intelligente", "8 unités intérieures inverter R32 (multi-split ou VRV), thermostats connectés, coupure si fenêtre ouverte", "Bilan thermique à réaliser (≈ 23 kW froid estimés)"],
            ["Vidéosurveillance", "5 caméras IP PoE 4 MP avec vision nocturne, enregistreur NVR et accès distant chiffré", "Masquage des vues sur les voisins"],
            ["Alarme anti-intrusion", "Centrale certifiée, détecteurs volumétriques et d'ouverture, sirène, transmission GSM/IP", "Liée à la domotique (scène « Absence »)"],
            ["Contrôle d'accès", "Visiophone IP au portillon, gâche électrique, badge / smartphone, ouverture du portail à distance", ""],
            ["Portail motorisé", "Portail télescopique 3 vantaux 5,00 m, moteur 24 V avec batterie de secours, cellules de sécurité", "Feu clignotant, ouverture par télécommande ou application"],
            ["Détecteurs de fumée", "DAAF interconnectés dans les circulations, chambres et local technique ; détecteur de chaleur en cuisine", ""],
            ["Réseau Ethernet", "Baie VDI au local technique, câblage Cat. 6A en étoile (≈ 20 prises), switch PoE, fibre opérateur", ""],
            ["Wi-Fi", "3 points d'accès Wi-Fi 6 maillés (RDC, étage, toiture)", "Couverture complète, réseau invités séparé"],
            ["Photovoltaïque", f"{Q['pv_kwc']:.1f} kWc (10 modules de 450 Wc) ; production estimée ≈ {prod:,.0f} kWh/an".replace(",", " "), "Ensoleillement d'Abidjan ≈ 1 300 kWh/kWc/an (à confirmer par simulation)"],
            ["Onduleur et batteries", "Onduleur hybride 8 kW ; batteries lithium-fer-phosphate en option (5 à 15 kWh)", "Secours des circuits prioritaires en cas de délestage"],
            ["Gestion de l'énergie", "Compteurs divisionnaires, délestage intelligent (CVC, eau chaude, borne VE), priorité à l'autoconsommation solaire", "Tableau de bord sur application"],
            ["Eau", "Citerne de 10 m³, surpresseur, filtration, chauffe-eau thermodynamique 270 L", "Autonomie de 3 à 5 jours"]]
    y = T_(c, data, [34 * MM, 92 * MM, 54 * MM], 15 * MM, y)
    y -= 6 * MM
    y = P_(c, "Bilan de puissance prévisionnel", "h3", 15 * MM, y, W - 30 * MM)
    bil = [["Poste", "Puissance installée", "Foisonnement", "Appelée"],
           ["Climatisation (8 unités)", "≈ 9,0 kW élec.", "0,7", "6,3 kW"], ["Cuisine (induction, four, lave-vaisselle)", "≈ 11,0 kW", "0,5", "5,5 kW"],
           ["Eau chaude thermodynamique", "≈ 1,0 kW", "1,0", "1,0 kW"], ["Éclairage LED", "≈ 2,0 kW", "0,7", "1,4 kW"], ["Prises, lave-linge, sèche-linge", "≈ 6,0 kW", "0,4", "2,4 kW"],
           ["Borne de recharge VE", "7,4 kW", "0,5 (délestée)", "3,7 kW"], ["Divers (portail, surpresseur, VDI)", "≈ 2,0 kW", "0,5", "1,0 kW"],
           ["<b>Total</b>", "", "", "<b>≈ 21 kW → abonnement triphasé ≈ 15 kVA avec délestage</b>"]]
    T_(c, bil, [64 * MM, 36 * MM, 30 * MM, 50 * MM], 15 * MM, y)


@page(A4P, "10 · Phases de construction", "Phases de construction (1 à 6)")
def p_phases1(d):
    _phases(d, 0, 6, "Phases de construction — 1/3")


@page(A4P, "10 · Phases de construction", "Phases de construction (7 à 12)")
def p_phases2(d):
    _phases(d, 6, 12, "Phases de construction — 2/3")


@page(A4P, "10 · Phases de construction", "Phases de construction (13 à 18)")
def p_phases3(d):
    _phases(d, 12, 18, "Phases de construction — 3/3")


def _phases(d, a, b, title):
    c = d.c; W, H = A4P
    y = frame_a4(d, "10 · Phases de construction", title)
    st, en = BU.schedule()
    for (n, t, dur, preds, trav, mat, inter, ctrl) in BU.PHASES[a:b]:
        c.setFillColor(BRONZE); c.circle(19 * MM, y - 3 * MM, 4 * MM, fill=1, stroke=0)
        c.setFont("Inter-Bold", 10); c.setFillColor(white); c.drawCentredString(19 * MM, y - 4.6 * MM, str(n))
        c.setFont("Inter-SemiBold", 10); c.setFillColor(INK); c.drawString(26 * MM, y - 4.5 * MM, f"PHASE {n} — {t}")
        dep = ", ".join(f"phase {p}" for p, _ in preds) or "aucune (démarrage)"
        c.setFont("Inter", 7.4); c.setFillColor(GREY); c.drawString(26 * MM, y - 9 * MM, f"Durée : {dur} semaines · semaines {st[n] + 1} à {en[n]} · dépend de : {dep}")
        data = [["Travaux", "Matériaux", "Intervenants", "Contrôles qualité"], [trav, mat, inter, ctrl]]
        y = T_(c, data, [62 * MM, 38 * MM, 36 * MM, 44 * MM], 15 * MM, y - 12 * MM, zebra=False, head_bg=HexColor("#3a3a3c")) - 7 * MM


@page(A3L, "11 · Calendrier", "Calendrier des travaux (diagramme de Gantt)")
def p_gantt(d):
    c = d.c; W, H = A3L
    frame_a3(d, "11 · Calendrier", "Calendrier prévisionnel des travaux")
    st, en = BU.schedule()
    total = max(en.values())
    x0, x1 = 118 * MM, W - 16 * MM
    top = H - 40 * MM
    rowh = 11.2 * MM
    wk = (x1 - x0) / total
    c.setFont("Inter", 6.5)
    start_date = datetime.date(2027, 1, 4)
    for w_ in range(0, total + 1, 4):
        xx = x0 + w_ * wk
        c.setStrokeColor(LIGHT); c.setLineWidth(0.3); c.line(xx, top + 4 * MM, xx, top - len(BU.PHASES) * rowh)
        c.setFillColor(GREY); c.drawCentredString(xx, top + 6 * MM, f"S{w_}")
        dte = start_date + datetime.timedelta(weeks=w_)
        c.drawCentredString(xx, top + 1.5 * MM, dte.strftime("%m/%y"))
    cols = {"Études": BRONZE, "Gros œuvre": BLUE, "Second œuvre": GREEN, "Réception": RED}
    for i, (n, t, dur, preds, *_rest) in enumerate(BU.PHASES):
        y = top - (i + 1) * rowh
        if i % 2 == 0:
            c.setFillColor(CREAM); c.rect(16 * MM, y, x1 - 16 * MM, rowh, fill=1, stroke=0)
        c.setFont("Inter-SemiBold", 8); c.setFillColor(INK); c.drawString(18 * MM, y + rowh / 2 - 1, f"{n:>2}. {t}"[:62])
        col = BRONZE if n <= 5 else BLUE if n <= 10 else GREEN if n <= 17 else RED
        c.setFillColor(col); c.roundRect(x0 + st[n] * wk, y + 2.2 * MM, dur * wk, rowh - 4.4 * MM, 1.5 * MM, fill=1, stroke=0)
        c.setFont("Inter-Medium", 6.5); c.setFillColor(white)
        if dur * wk > 14 * MM:
            c.drawString(x0 + st[n] * wk + 2 * MM, y + rowh / 2 - 1.2, f"{dur} sem.")
        # liens de dépendance
        for p, lag in preds:
            px = x0 + en[p] * wk; py = top - (p) * rowh + rowh / 2 - rowh
            c.setStrokeColor(MID); c.setLineWidth(0.4)
            c.line(px, py, px + 1.5 * MM, py); c.line(px + 1.5 * MM, py, px + 1.5 * MM, y + rowh / 2)
    yb = top - len(BU.PHASES) * rowh - 9 * MM
    for i, (lab, col) in enumerate(cols.items()):
        c.setFillColor(col); c.rect(18 * MM + i * 45 * MM, yb, 6 * MM, 3 * MM, fill=1, stroke=0)
        c.setFont("Inter", 8); c.setFillColor(INK); c.drawString(26 * MM + i * 45 * MM, yb + 0.5 * MM, lab)
    c.setFont("Inter-SemiBold", 9); c.setFillColor(BRONZE)
    c.drawString(200 * MM, yb + 0.5 * MM, f"Durée totale : {total} semaines ≈ {total / 4.345:.0f} mois (études et permis compris) · travaux ≈ {(total - st[6]) / 4.345:.0f} mois")
    c.setFont("Inter", 7); c.setFillColor(GREY)
    c.drawString(18 * MM, yb - 6 * MM, "Hypothèse de démarrage : janvier 2027. Les délais administratifs (permis) et d'approvisionnement (menuiseries aluminium, équipements importés) sont les principaux risques ; la saison des pluies (mai–juillet) peut ralentir le gros œuvre.")


@page(A4P, "12 · Budget", "Budget prévisionnel — synthèse des trois scénarios")
def p_budget1(d):
    c = d.c; W, H = A4P
    y = frame_a4(d, "12 · Budget prévisionnel", "Budget prévisionnel — synthèse")
    y = P_(c, f"Estimation d'ordre de grandeur pour une surface de plancher de <b>{Q['sdp']:.1f} m²</b>, marché d'Abidjan 2025-2026, montants hors taxes en francs CFA (FCFA), "
              "fourniture et pose. Les quantités proviennent du modèle paramétrique ; les prix unitaires sont des estimations à confirmer par consultation d'entreprises "
              "(appel d'offres sur dossier de consultation).".replace(".", ",", 1), "body", 15 * MM, y, W - 30 * MM)
    order = ["Terrassement", "Fondations", "Gros œuvre", "Élévation", "Toiture et étanchéité", "Électricité", "Plomberie", "Menuiseries", "Revêtements", "Peinture",
             "Cuisine", "Sanitaires", "Climatisation", "Domotique et énergie", "Aménagement extérieur"]
    data = [["Poste"] + BU.SCEN]
    for lot in order:
        data.append([lot] + [fmtM(v) for v in B["lots"][lot]])
    data.append(["<b>Sous-total travaux</b>"] + [f"<b>{fmtM(v)}</b>" for v in B["travaux"]])
    data.append(["Études et honoraires"] + [fmtM(v) for v in B["etudes"]])
    data.append(["Mobilier et décoration"] + [fmtM(v) for v in B["mobilier"]])
    data.append(["Imprévus (10 % / 10 % / 8 %)"] + [fmtM(v) for v in B["imprevus"]])
    data.append(["<b>TOTAL HT</b>"] + [f"<b>{fmtM(v)}</b>" for v in B["total_ht"]])
    data.append(["Total TTC (TVA 18 %)"] + [fmtM(v) for v in B["total_ttc"]])
    data.append(["Travaux / m² de plancher (HT)"] + [fmtF(v) for v in B["ratio_travaux_m2"]])
    n = len(data)
    extra = [("BACKGROUND", (0, n - 8), (-1, n - 8), SAND), ("BACKGROUND", (0, n - 3), (-1, n - 3), HexColor("#e9dcc6")), ("ALIGN", (1, 0), (-1, -1), "RIGHT")]
    y = T_(c, data, [62 * MM, 39 * MM, 39 * MM, 40 * MM], 15 * MM, y - 2 * MM, style_extra=extra) - 7 * MM
    # graphique barres
    mx = max(B["total_ht"])
    bw = 30 * MM; gx = 30 * MM
    base = y - 62 * MM
    c.setFont("Inter-SemiBold", 8.5); c.setFillColor(INK); c.drawString(15 * MM, y, "Composition du coût total HT (M FCFA)")
    parts = [("Travaux", B["travaux"], BLUE), ("Études", B["etudes"], BRONZE), ("Mobilier", B["mobilier"], GREEN), ("Imprévus", B["imprevus"], MID)]
    for i in range(3):
        x = 30 * MM + i * (bw + gx); yy = base
        for lab, vals, col in parts:
            h = vals[i] / mx * 52 * MM
            c.setFillColor(col); c.rect(x, yy, bw, h, fill=1, stroke=0); yy += h
        c.setFont("Inter-SemiBold", 8); c.setFillColor(INK); c.drawCentredString(x + bw / 2, yy + 2 * MM, fmtM(B["total_ht"][i]))
        c.setFont("Inter", 7.5); c.drawCentredString(x + bw / 2, base - 4.5 * MM, BU.SCEN[i])
    for j, (lab, _, col) in enumerate(parts):
        c.setFillColor(col); c.rect(15 * MM + j * 40 * MM, base - 12 * MM, 4 * MM, 3 * MM, fill=1, stroke=0)
        c.setFont("Inter", 7.5); c.setFillColor(INK); c.drawString(21 * MM + j * 40 * MM, base - 11.5 * MM, lab)


@page(A4P, "12 · Budget", "Budget — hypothèses, surfaces et prix unitaires")
def p_budget2(d):
    c = d.c; W, H = A4P
    y = frame_a4(d, "12 · Budget prévisionnel", "Hypothèses, quantités et prix unitaires")
    y = P_(c, "Principaux prix unitaires retenus (FCFA HT, fourniture et pose). Le bordereau complet de 66 lignes, avec formules modifiables, figure dans le classeur Excel joint.", "body", 15 * MM, y, W - 30 * MM)
    keys = ["Béton armé fondations", "Béton armé poteaux", "Dalles pleines", "Murs extérieurs", "Forme de pente", "Installation courants", "Menuiseries extérieures", "Sols en grès",
            "Parquet", "Marbre", "Peinture intérieure", "Climatisation inverter", "Pergola", "Portail coulissant", "Photovoltaïque"]
    data = [["Ouvrage", "Unité", "Quantité", "Standing", "Haut standing", "Luxe"]]
    for ln in B["lines"]:
        if any(ln["des"].startswith(k) for k in keys):
            data.append([ln["des"][:70], ln["unit"], f"{ln['qty']:,.1f}".replace(",", " ").replace(".", ","), *[f"{p:,.0f}".replace(",", " ") for p in ln["pu"]]])
    y = T_(c, data, [74 * MM, 13 * MM, 18 * MM, 25 * MM, 25 * MM, 25 * MM], 15 * MM, y, style_extra=[("ALIGN", (2, 0), (-1, -1), "RIGHT")]) - 6 * MM
    y = P_(c, "Surfaces retenues", "h3", 15 * MM, y, W - 30 * MM)
    y = P_(c, f"Surface de plancher {Q['sdp']:.1f} m² · dalles en béton armé {Q['dalles']:.0f} m² · murs extérieurs, mitoyen et acrotères {Q['murs_ext']:.0f} m² · cloisons {Q['cloisons']:.0f} m² · "
              f"vitrages {Q['vitrage']:.0f} m² · étanchéité {Q['etancheite']:.0f} m² · faïence {Q['faience']:.0f} m² · peinture intérieure {Q['peinture_int']:.0f} m² · "
              f"clôtures {Q['clotures_ml']:.0f} ml · pavés {Q['paves']:.0f} m².", "body", 15 * MM, y, W - 30 * MM)
    y = P_(c, "Honoraires et frais", "h3", 15 * MM, y, W - 30 * MM)
    y = P_(c, "Architecte (mission complète) : 6 / 7 / 8 % des travaux · bureaux d'études structure et fluides : 2,5 / 3 / 3,5 % · contrôle technique : 0,8 / 1 / 1 % · "
              "assurances (TRC / dommages-ouvrage) : 0,8 / 1 / 1,2 % · forfaits : étude géotechnique 1,5 M, topographie 0,4 M, permis et taxes 1,8 M. Imprévus : 10 / 10 / 8 %.", "body", 15 * MM, y, W - 30 * MM)
    y = P_(c, "Éléments non inclus", "h3", 15 * MM, y, W - 30 * MM)
    for e in ["Acquisition du terrain, frais de notaire, ACD / titre foncier", "Extension des réseaux publics hors parcelle", "Fondations spéciales (pieux, radier) si l'étude de sol l'impose",
              "Piscine (variante possible en toiture)", "Révision des prix au-delà de 12 mois, frais financiers", "Électroménager hors cuisine, équipements multimédia, œuvres d'art", "Gardiennage et exploitation"]:
        y = P_(c, "•  " + e, "bodyL", 17 * MM, y, W - 34 * MM)
    y -= 2 * MM
    P_(c, "<b>Lecture des scénarios.</b> <i>Standing moderne</i> : finitions de qualité courante, menuiseries aluminium standard, pergola fixe. "
          "<i>Haut standing</i> : solution de référence de ce dossier (rupture de pont thermique, grès 120 × 120, parquet contrecollé, domotique KNX, pergola bioclimatique). "
          "<i>Luxe premium</i> : menuiseries haut de gamme, pierres et marbres massifs, cuisine et sanitaires de designers, batteries 15 kWh, mobilier de créateurs.", "body", 15 * MM, y, W - 30 * MM)


@page(A4P, "13 · Recommandations", "Recommandations techniques")
def p_reco(d):
    c = d.c; W, H = A4P
    y = frame_a4(d, "13 · Recommandations", "Recommandations techniques")
    recos = [
        ("Avant tout engagement", "Obtenir le certificat d'urbanisme et le cahier des charges du lotissement ; faire réaliser le levé topographique et l'étude géotechnique G2 ; confirmer la mitoyenneté ouest (accord écrit, état du bâti voisin)."),
        ("Structure", "Confier au BET structure le dimensionnement du porte-à-faux (contre-flèche, vibrations), des trémies et de la toiture accessible ; prévoir un contrôle technique (solidité, sécurité)."),
        ("Matériaux en climat marin", "Exiger l'aluminium anodisé 20 µm ou un laquage de qualité marine, l'inox 316 pour les fixations extérieures, un enrobage des aciers d'au moins 3 cm en façade et des bétons à faible rapport eau/ciment."),
        ("Étanchéité", "Réaliser un essai de mise en eau de 48 h sur la toiture et le balcon avant les finitions ; recourir à une entreprise assurée en décennale ; prévoir l'entretien annuel des avaloirs (saison des pluies)."),
        ("Confort d'été", "Valider par simulation thermique dynamique les protections solaires et la taille de la verrière ; privilégier la ventilation naturelle et les brasseurs d'air avant la climatisation."),
        ("Énergie", "Dimensionner le photovoltaïque à partir des factures réelles ; prévoir dès le gros œuvre les fourreaux (PV, borne VE, batteries) et un local technique ventilé."),
        ("Eau", "Installer un clapet anti-retour et un by-pass sur la citerne, et désinfecter périodiquement la réserve ; séparer les eaux pluviales des eaux usées."),
        ("Chantier", "Sécuriser la mitoyenneté (étaiement, constat d'huissier avant travaux), planifier le gros œuvre hors des pics de la saison des pluies et commander tôt les menuiseries (8 à 12 semaines)."),
        ("Exploitation", "Remettre un DOE complet (plans conformes, notices, garanties) et un carnet d'entretien : bois extérieurs, joints de vitrage, filtres de climatisation, batteries, toiture."),
    ]
    for t, txt in recos:
        y = P_(c, t, "h3", 15 * MM, y, W - 30 * MM)
        y = P_(c, txt, "body", 15 * MM, y, W - 30 * MM)


@page(A4P, "14 · Contrôle qualité", "Contrôle qualité du dossier")
def p_qc(d):
    c = d.c; W, H = A4P
    y = frame_a4(d, "14 · Contrôle qualité", "Contrôle qualité et cohérence")
    y = P_(c, "Toutes les pièces du dossier (plans, façades, coupes, maquette Blender, IFC, DXF, métrés, budget) sont générées à partir d'un <b>modèle paramétrique unique</b>. "
              "Une cote modifiée se répercute donc partout. Les vérifications suivantes ont été exécutées automatiquement lors de la génération du dossier :", "body", 15 * MM, y, W - 30 * MM)
    data = [["Vérification", "Résultat"]]
    for name, ok in CHECKS:
        data.append([name, "<font color='#4f7a3a'><b>CONFORME</b></font>" if ok else "<font color='#b3342d'><b>À REVOIR</b></font>"])
    budget_ok = all(abs(B["total_ht"][i] - (B["travaux"][i] + B["etudes"][i] + B["imprevus"][i] + B["mobilier"][i])) < 1 for i in range(3))
    extra = [("Somme des lots = sous-total travaux ; total = travaux + études + mobilier + imprévus", budget_ok),
             ("18 phases de construction présentes, avec dépendances", len(BU.PHASES) == 18),
             (f"{len(PL.ALL_SHEETS)} planches 2D (situation, masse, RDC, étage, toiture, circulations, façades, coupes, menuiseries, surfaces, aménagement, éclairage, électricité, plomberie, CVC)", len(PL.ALL_SHEETS) == 16),
             (f"{len(EXT_VIEWS)} rendus extérieurs et {len(INTERIORS)} rendus intérieurs issus de la même maquette", len(EXT_VIEWS) == 9 and len(INTERIORS) == 12),
             ("Rendus présents sur disque", all(os.path.exists(os.path.join(EXT, f + '.jpg')) for f, *_ in EXT_VIEWS) and all(os.path.exists(os.path.join(INT, f + '.jpg')) for f, *_ in INTERIORS))]
    for name, ok in extra:
        data.append([name, "<font color='#4f7a3a'><b>CONFORME</b></font>" if ok else "<font color='#b3342d'><b>À REVOIR</b></font>"])
    y = T_(c, data, [150 * MM, 30 * MM], 15 * MM, y - 2 * MM) - 6 * MM
    y = P_(c, "Limites assumées", "h3", 15 * MM, y, W - 30 * MM)
    for t in ["Les plans sont des plans de conception (APS), et non des plans d'exécution certifiés : structure, réseaux et altimétrie restent à valider par les bureaux d'études.",
              "Les règles d'urbanisme sont des hypothèses à confirmer ; un écart (recul latéral, mitoyenneté) peut modifier l'implantation (voir les variantes).",
              "Les rendus sont des visualisations procédurales produites avec Blender / Cycles à partir du modèle exact du bâtiment ; matériaux, végétation et mobilier sont indicatifs.",
              "Les prix sont des ordres de grandeur ; seuls des devis d'entreprises sur dossier de consultation engagent un coût."]:
        y = P_(c, "•  " + t, "bodyL", 17 * MM, y, W - 34 * MM)


@page(A4P, "15 · Conclusion", "Conclusion architecturale")
def p_conclusion(d):
    c = d.c; W, H = A4P
    y = frame_a4(d, "15 · Conclusion", "Conclusion architecturale")
    y = P_(c, "« Faire d'une parcelle de neuf mètres une demeure d'exception. »", "quote", 15 * MM, y - 4 * MM, W - 30 * MM) - 6 * MM
    for txt in [
        "VILLA AURA répond à une contrainte forte, une parcelle de 9 × 30 m en milieu urbain dense et tropical, par une architecture claire : un cadre qui protège et signe la maison sur la rue, "
        "un patio qui l'éclaire et la ventile en son cœur, un toit qui devient un jardin habité.",
        f"Sur 270 m² de terrain, le projet offre {S['sdp_total']:.0f} m² de plancher, quatre chambres dont une suite de 42 m², des espaces de réception en enfilade sur 20 m, une terrasse sur jardin "
        f"et {S['toit_terrasse_utile']:.0f} m² de toit-terrasse, tout en préservant près de la moitié de la parcelle en espaces libres et plantés.",
        "Les choix constructifs (béton armé, matériaux durables en climat marin, protections solaires passives, énergie solaire, récupération des eaux) en font une maison sobre à l'usage, "
        "résiliente face aux coupures et agréable à vivre sans recours systématique à la climatisation.",
        "Prochaines étapes : validation de l'APS par le maître d'ouvrage, études topographique et géotechnique, avant-projet définitif et dossier de permis de construire, puis études d'exécution "
        "et consultation des entreprises sur la base du scénario budgétaire retenu.".replace("..", ".")]:
        y = P_(c, txt.replace(".0f", ""), "body", 15 * MM, y, W - 30 * MM) - 2 * MM
    img(c, os.path.join(EXT, "ext_05_arriere.jpg"), 15 * MM, 18 * MM, W - 30 * MM, y - 24 * MM)


@page(A3L, "Livrables", "Liste des livrables et fichiers sources")
def p_deliverables(d):
    c = d.c; W, H = A3L
    frame_a3(d, "Livrables", "Livrables et fichiers sources")
    rows = [["Dossier", "Contenu", "Format"],
            ["pdf_final/", "Ce dossier de présentation architecturale (A3 + A4)", "PDF"],
            ["plans_2D/", "16 planches A3 vectorielles + recueil complet ; DXF par niveau (calques normalisés)", "PDF, DXF"],
            ["modeles_3D/", "Maquette Blender texturée et éclairée (caméras des 21 vues), export glTF, maquette BIM IFC4 (murs, dalles, menuiseries, espaces)", ".blend, .glb, .ifc"],
            ["rendus_exterieurs/", "9 vues extérieures (frontale, aérienne, latérales, arrière, nocturne, portail, terrasse, toiture)", "JPEG 1800 × 1125"],
            ["rendus_interieurs/", "12 vues intérieures (salon, salle à manger, cuisine, suite, dressing, SdB, chambre, escalier, hall, salon familial, terrasse, rooftop)", "JPEG 1800 × 1125"],
            ["budget/", "Budget prévisionnel 3 scénarios avec formules + calendrier de Gantt", "XLSX"],
            ["documents_techniques/", "Notice technique, calendrier détaillé, contrôle qualité", "PDF / Markdown / CSV"],
            ["src/", "Sources Python : modèle paramétrique (model.py), géométrie, plans, Blender, budget, export IFC/DXF, assemblage du dossier", "Python 3"]]
    y = T_(c, rows, [55 * MM, 250 * MM, 50 * MM], 16 * MM, H - 34 * MM) - 10 * MM
    P_(c, "<b>Régénérer le projet :</b> modifier <i>src/model.py</i> (dimensions, pièces, ouvertures, mobilier), puis exécuter "
          "<i>python src/blender_build.py build</i>, <i>render all</i>, <i>python src/plans.py</i>, <i>python src/budget.py</i>, <i>python src/cad_bim_export.py</i> et <i>python src/dossier.py</i>. "
          "Voir README.md.", "body", 16 * MM, y, 300 * MM)


# ============================================================================ assemblage
def build(path=OUT):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    # 1re passe : numérotation
    toc = []
    for i, (fn, fmt, section, title) in enumerate(PAGES):
        if title and section not in ("Couverture", "Sommaire"):
            if not toc or toc[-1][2] != title:
                toc.append((i + 1, section, title))
    # regrouper les rendus et planches dans le sommaire par section (1 entrée par page conservée)
    d = Doc(path)
    d.toc_entries = toc
    for i, (fn, fmt, section, title) in enumerate(PAGES):
        d.n = i + 1
        d.c.setPageSize(fmt)
        fn(d)
        if title:
            d.c.bookmarkPage(f"p{i + 1}")
            d.c.addOutlineEntry(f"{title}", f"p{i + 1}", level=0)
        d.c.showPage()
    d.c.save()
    return path, len(PAGES)


def build_subset(path, sections, title):
    """Document technique séparé (ex. notice technique) à partir d'une sélection de sections."""
    sel = [pg for pg in PAGES if any(pg[2].startswith(s) for s in sections)]
    d = Doc(path)
    d.c.setTitle(title)
    for i, (fn, fmt, section, t) in enumerate(sel):
        d.n = i + 1
        d.c.setPageSize(fmt)
        fn(d)
        d.c.showPage()
    d.c.save()
    return path, len(sel)


def export_tech_docs():
    import csv
    out = os.path.join(ROOT, "documents_techniques")
    os.makedirs(out, exist_ok=True)
    r = []
    r.append(build_subset(os.path.join(out, "VILLA_AURA_Notice_technique.pdf"),
                          ["02", "08", "09", "13", "14"], "VILLA AURA — Notice technique (APS)"))
    r.append(build_subset(os.path.join(out, "VILLA_AURA_Phases_et_calendrier.pdf"), ["10", "11"], "VILLA AURA — Phases et calendrier"))
    r.append(build_subset(os.path.join(out, "VILLA_AURA_Budget.pdf"), ["12"], "VILLA AURA — Budget prévisionnel"))
    st, en = BU.schedule()
    start = datetime.date(2027, 1, 4)
    with open(os.path.join(out, "VILLA_AURA_calendrier.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["N°", "Phase", "Semaine début", "Durée (sem.)", "Semaine fin", "Date début (hyp.)", "Date fin (hyp.)", "Prédécesseurs", "Travaux", "Matériaux", "Intervenants", "Contrôles qualité"])
        for (n, t, dur, preds, trav, mat, inter, ctrl) in BU.PHASES:
            w.writerow([n, t, st[n] + 1, dur, en[n], (start + datetime.timedelta(weeks=st[n])).isoformat(), (start + datetime.timedelta(weeks=en[n]) - datetime.timedelta(days=3)).isoformat(),
                        ",".join(str(p) for p, _ in preds), trav, mat, inter, ctrl])
    with open(os.path.join(out, "VILLA_AURA_controle_qualite.md"), "w", encoding="utf-8") as fh:
        fh.write("# VILLA AURA — Rapport de contrôle qualité (généré automatiquement)\n\n")
        for name, ok in CHECKS:
            fh.write(f"- [{'x' if ok else ' '}] {name}\n")
        fh.write(f"\n## Surfaces\n\n- Surface de plancher totale : {S['sdp_total']:.2f} m²\n- Emprise au sol : {S['emprise_sol']:.2f} m² (CES {S['ces'] * 100:.1f} %)\n")
        fh.write(f"- Toit-terrasse utile : {S['toit_terrasse_utile']:.2f} m²\n\n## Budget (HT)\n\n")
        for i, sc in enumerate(BU.SCEN):
            fh.write(f"- {sc} : {B['total_ht'][i] / 1e6:.1f} M FCFA HT ({B['total_ttc'][i] / 1e6:.1f} M TTC) — travaux {B['ratio_travaux_m2'][i]:,.0f} FCFA/m²\n")
        fh.write(f"\n## Calendrier\n\n- {len(BU.PHASES)} phases, durée totale {max(en.values())} semaines\n")
    return r


if __name__ == "__main__":
    p, n = build()
    print(p, n, "pages")
    print(export_tech_docs())
