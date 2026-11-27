"""
Génération de la géométrie 3D (boîtes matériaux) à partir de model.py.
La même liste de boîtes sert :
  - à la maquette Blender (blender_build.py),
  - aux façades et coupes 2D (plans.py, projection + algorithme du peintre),
  - aux métrés du budget (budget.py),
  - à l'export IFC (bim_export.py).
"""
from __future__ import annotations
from dataclasses import dataclass
import math
import model as M


@dataclass
class Box:
    x1: float
    y1: float
    z1: float
    x2: float
    y2: float
    z2: float
    mat: str
    tag: str = ""

    def norm(self):
        x1, x2 = sorted((self.x1, self.x2)); y1, y2 = sorted((self.y1, self.y2)); z1, z2 = sorted((self.z1, self.z2))
        return Box(x1, y1, z1, x2, y2, z2, self.mat, self.tag)

    @property
    def volume(self):
        return (self.x2 - self.x1) * (self.y2 - self.y1) * (self.z2 - self.z1)


def B(x1, y1, z1, x2, y2, z2, mat, tag=""):
    return Box(x1, y1, z1, x2, y2, z2, mat, tag).norm()


WALL_MAT = {"enduit_blanc": "enduit_blanc", "pierre": "pierre", "beton_brut": "beton_brut", "bois": "bois", "verre": "verre"}
FLOOR_MAT = {"porcelaine": "sol_porcelaine", "parquet": "parquet", "marbre": "sol_marbre", "pierre": "sol_pierre", "béton": "beton_brut",
             "bois": "parquet", "galets": "galets", "bois composite": "deck", "dalles sur plots": "dalles", "gravillons": "gravier"}


def build(include_context=True, include_site=True):
    bx: list[Box] = []
    add = bx.append

    # ------------------------------------------------------------------ dalles
    for name, rects, z1, z2, mat in M.SLABS:
        for (x1, y1, x2, y2) in rects:
            add(B(x1, y1, z1, x2, y2, z2, "beton_blanc" if name != "Dallage RDC" else "beton", "slab:" + name))
    sx = M.SKYLIGHT
    add(B(sx[0], sx[1], sx[4] + 0.10, sx[2], sx[3], sx[4] + 0.14, "verre", "skylight"))
    for (x1, y1, x2, y2) in [(0.0, 13.9, 0.2, 17.4), (2.6, 13.9, 2.8, 17.4)]:
        add(B(x1, y1, 9.65, x2, y2, 9.90, "beton_blanc", "skylight_curb"))

    # ------------------------------------------------------------------ revêtements de sol par pièce
    for r in M.ROOMS:
        ffl = M.LEVELS[r.level]["ffl"]
        mat = FLOOR_MAT.get(r.floor, "sol_porcelaine")
        if r.code in ("R10", "E09", "T01"):
            continue
        for (x1, y1, x2, y2) in r.rects:
            z = ffl if r.code != "R11" else 0.12
            if r.code == "E10":
                z = 3.70
            add(B(x1 - 0.05, y1 - 0.05, z, x2 + 0.05, y2 + 0.05, z + 0.012, mat, f"floor:{r.code}"))
    # cuvette du patio (sol drainant 18 cm sous le FFL)
    p = M.PATIO
    add(B(p["x1"], p["y1"], 0.0, p["x2"], p["y2"], 0.12, "beton", "patio_pit"))

    # ------------------------------------------------------------------ murs
    for w in M.WALLS:
        if w.kind == "glass":
            add(B(w.x1 + (0.03 if w.axis == "y" else 0), w.y1 + (0.03 if w.axis == "x" else 0), w.z1 + 0.30 if w.level == "RDC" else w.z1,
                  w.x2 - (0.03 if w.axis == "y" else 0), w.y2 - (0.03 if w.axis == "x" else 0), w.z2 - 0.05, "verre", "glasswall"))
            # profils alu périmétriques
            _frame_around(add, w.x1, w.y1, w.x2, w.y2, (w.z1 + 0.30) if w.level == "RDC" else w.z1, w.z2, w.axis)
            continue
        mat = "enduit_blanc" if w.kind in ("ext", "party", "parapet", "int") and w.finish == "enduit_blanc" else WALL_MAT.get(w.finish, "enduit_blanc")
        if w.kind == "party":
            mat = "enduit_blanc"
        for b in M.split_wall(w):
            add(B(*b[:2], b[4], *b[2:4], b[5], mat, f"wall:{w.kind}:{w.level}"))

    # ------------------------------------------------------------------ ouvertures : vitrages, portes, menuiseries
    for o in M.OPENINGS:
        zs, zh = M.opening_abs(o)
        ax = o.axis
        mid = ((o.y1 + o.y2) / 2) if ax == "x" else ((o.x1 + o.x2) / 2)
        a1, a2 = (o.x1, o.x2) if ax == "x" else (o.y1, o.y2)

        def plane(b1, b2, z1, z2, t, mat, tag, off=0.0):
            if ax == "x":
                return B(b1, mid - t / 2 + off, z1, b2, mid + t / 2 + off, z2, mat, tag)
            return B(mid - t / 2 + off, b1, z1, mid + t / 2 + off, b2, z2, mat, tag)

        fr = 0.05
        if o.kind in ("window", "glazed", "slider"):
            add(plane(a1 + fr, a2 - fr, zs + fr, zh - fr, 0.02, "verre_depoli" if "dépoli" in o.label or o.code in ("F04",) else "verre", f"glass:{o.code}"))
            # cadre
            add(plane(a1, a1 + fr, zs, zh, 0.07, "alu", f"frame:{o.code}"))
            add(plane(a2 - fr, a2, zs, zh, 0.07, "alu", f"frame:{o.code}"))
            add(plane(a1, a2, zs, zs + fr, 0.07, "alu", f"frame:{o.code}"))
            add(plane(a1, a2, zh - fr, zh, 0.07, "alu", f"frame:{o.code}"))
            # meneaux
            n = max(1, round((a2 - a1) / (2.0 if o.kind == "slider" else 1.2)))
            for i in range(1, n):
                m = a1 + (a2 - a1) * i / n
                add(plane(m - 0.025, m + 0.025, zs, zh, 0.07, "alu", f"frame:{o.code}"))
        elif o.kind in ("door",):
            add(plane(a1 + 0.04, a2 - 0.04, zs, zh - 0.02, 0.045, "bois_porte" if o.level != "TT" else "alu", f"door:{o.code}"))
            add(plane(a1, a1 + 0.04, zs, zh, 0.10, "alu_noir", f"frame:{o.code}"))
            add(plane(a2 - 0.04, a2, zs, zh, 0.10, "alu_noir", f"frame:{o.code}"))
        elif o.kind == "pivot":
            if o.code == "P01":
                add(plane(a1 + 0.02, a2 - 0.02, zs, zh - 0.02, 0.08, "bois", "door:P01"))
                add(plane(a1 + 0.25, a1 + 0.30, zs + 0.9, zs + 2.1, 0.20, "inox", "handle:P01"))
            else:
                add(plane(a1 + 0.02, a2 - 0.02, zs, zh - 0.02, 0.02, "verre", f"glass:{o.code}"))
                add(plane(a1, a2, zh - 0.06, zh, 0.06, "alu_noir", f"frame:{o.code}"))
                add(plane((a1 + a2) / 2 - 0.02, (a1 + a2) / 2 + 0.02, zs, zh, 0.06, "alu_noir", f"frame:{o.code}"))

    # ------------------------------------------------------------------ cadre monumental nord + ailettes
    y0, yc = M.UP["y1"] - 0.02, M.CURTAIN_Y
    add(B(0.0, y0, 3.10, 7.0, yc, 3.70, "beton_blanc", "frame:north_bottom"))
    add(B(0.0, y0, 6.80, 7.0, yc, M.FRAME_TOP, "beton_blanc", "frame:north_top"))
    add(B(0.0, y0 + 0.005, 3.70, 0.35, yc, 6.80, "beton_blanc", "frame:north_left"))
    add(B(6.65, y0 + 0.005, 3.70, 7.0, yc, 6.80, "beton_blanc", "frame:north_right"))
    # retour du cadre au-dessus de la toiture (acrotère haute nord)
    add(B(0.0, yc, 7.10, 7.0, yc + 0.2, M.FRAME_TOP, "beton_blanc", "frame:north_parapet"))
    x = 0.55
    while x < 6.5:
        add(B(x, y0 + 0.05, 3.70, x + 0.06, yc - 0.05, 6.80, "alu", "fin"))
        x += 0.42
    # sous-face LED du porte-à-faux
    add(B(0.4, 4.05, 3.08, 6.6, 4.12, 3.10, "led", "led:soffit_front"))
    add(B(0.4, 4.1, 3.08, 0.45, 5.45, 3.10, "led", "led:soffit_side"))
    # retour latéral du cadre sur l'étage (est) — joue de 0,35
    # claustra bois devant la chambre d'amis
    x = 0.75
    while x < 3.1:
        add(B(x, 5.30, 0.35, x + 0.05, 5.42, 2.95, "bois", "slat:F01"))
        x += 0.12
    add(B(0.65, 5.30, 2.95, 3.15, 5.45, 3.02, "alu", "slat_rail"))
    # emmarchement d'entrée (pierre) + soubassement basalte
    add(B(3.8, 4.4, 0.0, 6.8, 5.5, 0.15, "basalte", "step"))
    add(B(3.8, 4.95, 0.15, 6.8, 5.5, 0.30, "basalte", "step"))
    add(B(0.0, 5.45, 0.0, 3.7, 5.52, 0.30, "basalte", "plinth"))

    # ------------------------------------------------------------------ façade est : casquettes + bardage + brise-soleil
    for code in ("F05", "F06", "F07", "F12", "F14"):
        o = next(q for q in M.OPENINGS if q.code == code)
        zs, zh = M.opening_abs(o)
        add(B(7.0, o.y1 - 0.3, zh + 0.05, 7.75, o.y2 + 0.3, zh + 0.17, "alu", f"canopy:{code}"))
    # bardage bois sur le volume de la suite (étage)
    add(B(7.0, 18.5, 3.70, 7.04, 18.98, 6.80, "bois", "cladding"))
    add(B(7.0, 21.42, 3.70, 7.04, 25.5, 6.80, "bois", "cladding"))
    # lames verticales devant la baie de la suite
    y = 19.05
    while y < 21.35:
        add(B(7.08, y, 3.75, 7.16, y + 0.05, 6.70, "bois", "slat:F14"))
        y += 0.14
    # bandeau d'acrotère est + casquette nord-est
    add(B(7.0, 4.0, 6.80, 7.06, 25.5, 7.10, "beton_blanc", "band"))

    # ------------------------------------------------------------------ sud : balcon + garde-corps + volets coulissants bois
    add(B(0.2, 26.95, 3.70, 6.8, 27.0, 4.80, "verre", "railing:balcony"))
    add(B(0.0, 25.5, 3.70, 0.2, 27.0, 4.80, "verre", "railing:balcony"))
    add(B(6.8, 25.5, 3.70, 7.0, 27.0, 4.80, "verre", "railing:balcony"))
    for i, xx in enumerate((0.55, 1.45)):   # volets bois partiellement fermés à l'étage
        x = xx
        panel_end = xx + 0.9
        while x < panel_end:
            add(B(x, 25.56, 3.72, x + 0.06, 25.62, 6.75, "bois", "shutter"))
            x += 0.09
    add(B(0.3, 25.55, 6.72, 6.7, 25.65, 6.78, "alu", "shutter_rail"))
    add(B(0.2, 25.5, 6.85, 6.8, 26.1, 6.87, "led", "led:soffit_south"))

    # ------------------------------------------------------------------ toit-terrasse
    # garde-corps verre sur acrotères basses (est, sud)
    add(B(6.85, 4.2, 7.65, 6.95, 25.3, 8.20, "verre", "railing:roof_e"))
    add(B(0.2, 25.35, 7.65, 6.8, 25.45, 8.20, "verre", "railing:roof_s"))
    # garde-corps autour du patio (vide)
    add(B(2.6, 17.7, 7.10, 2.65, 20.3, 8.20, "verre", "railing:patio"))
    add(B(0.2, 20.25, 7.10, 2.6, 20.3, 8.20, "verre", "railing:patio"))
    # pergola bioclimatique
    pg = M.PERGOLA
    for (px, py) in [(pg["x1"], pg["y1"]), (pg["x2"] - 0.15, pg["y1"]), (pg["x1"], pg["y2"] - 0.15), (pg["x2"] - 0.15, pg["y2"] - 0.15)]:
        add(B(px, py, 7.10, px + 0.15, py + 0.15, pg["z"], "alu_noir", "pergola:post"))
    add(B(pg["x1"], pg["y1"], pg["z"] - 0.22, pg["x2"], pg["y1"] + 0.15, pg["z"], "alu_noir", "pergola:beam"))
    add(B(pg["x1"], pg["y2"] - 0.15, pg["z"] - 0.22, pg["x2"], pg["y2"], pg["z"], "alu_noir", "pergola:beam"))
    add(B(pg["x1"], pg["y1"], pg["z"] - 0.22, pg["x1"] + 0.15, pg["y2"], pg["z"], "alu_noir", "pergola:beam"))
    add(B(pg["x2"] - 0.15, pg["y1"], pg["z"] - 0.22, pg["x2"], pg["y2"], pg["z"], "alu_noir", "pergola:beam"))
    y = pg["y1"] + 0.2
    while y < pg["y2"] - 0.2:
        add(B(pg["x1"] + 0.15, y, pg["z"] - 0.16, pg["x2"] - 0.15, y + pg["blade"] * 0.6, pg["z"] - 0.12, "alu", "pergola:blade"))
        y += pg["pitch"]
    add(B(pg["x1"] + 0.15, pg["y1"] + 0.15, pg["z"] - 0.24, pg["x2"] - 0.15, pg["y1"] + 0.19, pg["z"] - 0.22, "led", "led:pergola"))
    # champ photovoltaïque (supports + panneaux inclinés ~10°)
    pv = M.PV_FIELD
    nx, ny = pv["panels"]
    pw, pl = pv["panel"]
    gx = (pv["x2"] - pv["x1"] - nx * pw) / max(1, nx - 1)
    for i in range(nx):
        for j in range(ny // 2):
            x1 = pv["x1"] + i * (pw + gx)
            y1 = pv["y1"] + j * 2.15
            add(B(x1, y1, 7.30, x1 + pw, y1 + 2.0, 7.36, "pv", "pv"))
            add(B(x1 + 0.05, y1 + 0.1, 7.10, x1 + 0.10, y1 + 1.9, 7.30, "alu", "pv_rack"))
            add(B(x1 + pw - 0.10, y1 + 0.1, 7.10, x1 + pw - 0.05, y1 + 1.9, 7.30, "alu", "pv_rack"))
    # unités extérieures CVC (multi-split / VRV) + chauffe-eau thermodynamique
    for k, yy in enumerate((9.6, 10.8)):
        add(B(5.6, yy, 7.10, 6.6, yy + 0.4, 7.85, "cvc", "ac_unit"))
    add(B(3.3, 9.6, 7.10, 4.0, 10.3, 8.90, "cvc", "hp_water_heater"))
    # écran pare-vue technique (lames alu)
    x = 2.9
    while x < 6.8:
        add(B(x, 12.0, 7.10, x + 0.05, 12.08, 8.40, "alu_noir", "screen"))
        x += 0.12
    # jardinières (jardin suspendu) depuis le mobilier TT -> traitées dans furniture

    # ------------------------------------------------------------------ plafonds bois (lames) séjour + suite
    for (x1, y1, x2, y2, zc) in [(0.25, 21.45, 6.75, 25.25, 3.30), (2.75, 18.45, 6.75, 21.35, 3.30), (0.25, 20.35, 6.75, 25.25, 6.60)]:
        add(B(x1, y1, zc + 0.04, x2, y2, zc + 0.05, "laque_noire", "ceiling_back"))
        x = x1 + 0.03
        while x < x2 - 0.04:
            add(B(x, y1, zc, x + 0.045, y2, zc + 0.04, "chene", "ceiling_slat"))
            x += 0.09
    # gorges lumineuses périmétriques
    add(B(0.25, 21.45, 3.27, 0.3, 25.25, 3.29, "led", "led:cove"))
    add(B(6.7, 18.45, 3.27, 6.75, 25.25, 3.29, "led", "led:cove"))

    # ------------------------------------------------------------------ escalier
    st = M.STAIR
    for base, lvl in ((0.30, "RDC"), (3.70, "R+1")):
        # volée 1 : x 1.5–2.6, montée vers le sud
        for i in range(1, 10):
            y1 = st["y1"] + (i - 1) * st["going"]
            add(B(1.45, y1, base + i * st["riser"] - 0.06, 2.58, y1 + st["going"] + 0.02, base + i * st["riser"], "chene", f"tread:{lvl}"))
        land_z = base + 10 * st["riser"]
        add(B(0.2, 16.3, land_z - 0.18, 2.6, 17.5, land_z, "beton_blanc", f"landing:{lvl}"))
        add(B(0.2, 16.3, land_z - 0.01, 2.6, 17.5, land_z + 0.01, "chene", f"landing_top:{lvl}"))
        # volée 2 : x 0.2–1.3, montée vers le nord
        for j in range(1, 10):
            y2 = 16.3 - (j - 1) * st["going"]
            add(B(0.22, y2 - st["going"] - 0.02, land_z + j * st["riser"] - 0.06, 1.3, y2, land_z + j * st["riser"], "chene", f"tread:{lvl}"))
        # limons béton (crémaillères) le long du mur noyau
        add(B(1.4, st["y1"], base, 1.45, 16.3, land_z, "beton_blanc", "stringer"))
        # garde-corps verre côté volée 1 vers le foyer/cuisine
    for lvl_z in (3.70, 7.10):
        add(B(0.2, 13.78, lvl_z, 1.3, 13.82, lvl_z + 1.0, "verre", "railing:stair"))
    # LED sous marches (lignes continues)
    add(B(2.55, 13.8, 0.35, 2.58, 16.3, 0.37, "led", "led:stair"))

    # ------------------------------------------------------------------ site
    if include_site:
        ex = M.EXTERIOR
        W, D = M.SITE["width"], M.SITE["depth"]
        add(B(-400, -400, -0.10, 400, 400, 0.0, "terre", "ground_base"))
        add(B(-30, -11.0, 0.0, 40, -3.0, 0.02, "asphalte", "street"))
        add(B(-30, -3.0, 0.0, 40, 0.0, 0.14, "trottoir", "sidewalk"))
        add(B(-30, -11.0 - 2.5, 0.0, 40, -11.0, 0.14, "trottoir", "sidewalk2"))
        # sols de la parcelle
        p = ex["parking"]
        add(B(p[0], p[1], 0.0, p[2], p[3], 0.06, "paves", "parking"))
        for q in ex["parking_places"]:
            add(B(q[0] - 0.02, q[1], 0.06, q[0] + 0.02, q[3], 0.065, "marquage", "marking"))
            add(B(q[2] - 0.02, q[1], 0.06, q[2] + 0.02, q[3], 0.065, "marquage", "marking"))
        for q in ex["entry_path"]:
            add(B(q[0], q[1], 0.0, q[2], q[3], 0.08, "sol_pierre", "path"))
        sg = ex["side_garden"]
        add(B(sg[0], 5.5, 0.0, sg[2], 25.5, 0.03, "gravier", "side_gravel"))
        y = 5.8
        while y < 25.2:
            add(B(7.2, y, 0.03, 7.9, y + 0.5, 0.08, "sol_pierre", "stepping"))
            y += 0.8
        t = ex["terrace"]
        add(B(t[0], t[1], 0.0, t[2], t[3], 0.28, "deck", "terrace"))
        g = ex["garden"]
        add(B(g[0], g[1], 0.0, g[2], g[3], 0.05, "gazon", "lawn"))
        add(B(7.0, 25.5, 0.0, 8.8, 27.8, 0.28, "deck", "terrace_side"))
        wf = ex["water_feature"]
        add(B(wf[0] - 0.15, wf[1] - 0.15, 0.0, wf[2] + 0.15, wf[3] + 0.1, 0.45, "basalte", "water_basin"))
        add(B(wf[0], wf[1], 0.30, wf[2], wf[3], 0.40, "eau", "water"))
        add(B(wf[0], 29.75, 0.45, wf[2], 29.8, 1.6, "basalte", "water_wall"))
        # clôtures
        h = ex["boundary_height"]
        add(B(8.8, 0.2, 0.0, 9.0, 29.8, h, "enduit_gris", "fence:e"))
        add(B(0.0, 0.2, 0.0, 0.2, 5.5, h, "enduit_gris", "fence:w"))
        add(B(0.0, 25.5, 0.0, 0.2, 29.8, h, "enduit_gris", "fence:w"))
        add(B(0.0, 29.8, 0.0, 9.0, 30.0, h, "enduit_gris", "fence:s"))
        # mur de façade sur rue + piliers
        fh = ex["front_wall"]["height"]
        add(B(0.0, 0.0, 0.0, 0.3, 0.25, fh + 0.2, "basalte", "pier"))
        add(B(5.3, 0.0, 0.0, 7.6, 0.25, fh, "pierre", "front_wall"))
        add(B(8.7, 0.0, 0.0, 9.0, 0.25, fh + 0.2, "basalte", "pier"))
        add(B(5.3, -0.02, fh - 0.08, 7.6, 0.0, fh - 0.06, "led", "led:front_wall"))
        add(B(5.5, -0.03, 1.15, 6.9, 0.0, 1.55, "alu_noir", "house_number"))
        # portail coulissant télescopique (lames horizontales alu)
        cg = ex["car_gate"]
        z = 0.08
        while z < fh - 0.05:
            add(B(cg["x1"], 0.06, z, cg["x2"], 0.16, z + 0.10, "alu_noir", "gate"))
            z += 0.17
        add(B(cg["x1"], 0.04, 0.02, cg["x2"], 0.18, 0.08, "alu_noir", "gate_rail"))
        pg2 = ex["ped_gate"]
        z = 0.08
        while z < fh - 0.05:
            add(B(pg2["x1"], 0.06, z, pg2["x2"], 0.16, z + 0.12, "alu_noir", "ped_gate"))
            z += 0.16
        add(B(8.72, -0.03, 1.3, 8.85, 0.0, 1.55, "inox", "intercom"))
        mn = ex["meters_niche"]
        add(B(mn[0] - 0.4, mn[1] - 0.02, 0.4, mn[2] - 0.05, mn[1], 1.4, "alu", "meters"))
        # bordures plantées du jardin latéral (haie de bambous en limite)
        add(B(8.3, 4.5, 0.0, 8.8, 25.0, 0.35, "basalte", "planter_box"))
        add(B(0.2, 27.85, 0.0, 0.6, 29.8, 0.35, "basalte", "planter_box"))
    if include_context:
        # volumétrie des parcelles voisines (contexte schématique)
        add(B(-9.0, 6.0, 0.0, -0.5, 23.0, 6.6, "voisin", "neighbor_w"))
        add(B(-9.0, 0.2, 0.0, -0.2, 0.4, 2.2, "enduit_gris", "neighbor_fence"))
        add(B(11.0, 7.0, 0.0, 17.0, 22.0, 6.4, "voisin", "neighbor_e"))
        add(B(17.0, 7.0, 0.0, 18.0, 22.0, 3.4, "voisin", "neighbor_e2"))
        add(B(9.2, 0.2, 0.0, 18.0, 0.4, 2.2, "enduit_gris", "neighbor_fence"))
        add(B(-9.0, -24.0, 0.0, 0.0, -14.0, 7.0, "voisin", "opposite"))
        add(B(1.0, -24.0, 0.0, 10.0, -14.5, 6.6, "voisin", "opposite"))
        add(B(11.0, -24.0, 0.0, 20.0, -14.0, 3.6, "voisin", "opposite"))
        add(B(-9.0, 32.0, 0.0, 0.0, 44.0, 7.0, "voisin", "behind"))
        add(B(10.0, 32.0, 0.0, 18.0, 44.0, 3.4, "voisin", "behind"))
    return bx


def gate_open_boxes():
    """Portail télescopique en position ouverte : 3 vantaux empilés derrière le mur (x 5.4–7.3)."""
    out = []
    fh = M.EXTERIOR["front_wall"]["height"]
    for k in range(3):
        y1 = 0.30 + k * 0.08
        z = 0.08
        while z < fh - 0.05:
            out.append(B(5.4, y1, z, 7.3, y1 + 0.06, z + 0.10, "alu_noir", "gate_open"))
            z += 0.17
    return out


def _frame_around(add, x1, y1, x2, y2, z1, z2, axis):
    t = 0.05
    if axis == "x":
        add(B(x1, y1, z1, x1 + t, y2, z2, "alu_noir", "frame:glasswall"))
        add(B(x2 - t, y1, z1, x2, y2, z2, "alu_noir", "frame:glasswall"))
        add(B(x1, y1, z2 - t, x2, y2, z2, "alu_noir", "frame:glasswall"))
    else:
        add(B(x1, y1, z1, x2, y1 + t, z2, "alu_noir", "frame:glasswall"))
        add(B(x1, y2 - t, z1, x2, y2, z2, "alu_noir", "frame:glasswall"))
        add(B(x1, y1, z2 - t, x2, y2, z2, "alu_noir", "frame:glasswall"))


# couleurs de rendu 2D des matériaux (façades/coupes)
MAT_2D = {
    "beton_blanc": "#f4f2ee", "enduit_blanc": "#efece6", "enduit_gris": "#c9c6bf", "pierre": "#d9c7a6", "basalte": "#4a4a4c",
    "bois": "#9c6b43", "bois_porte": "#8a5a36", "chene": "#b98a5a", "alu": "#7b6a55", "alu_noir": "#2c2c2e", "verre": "#9fc3d6",
    "verre_depoli": "#c5d6de", "beton": "#a9a7a2", "beton_brut": "#9d9b96", "led": "#ffe9a8", "pv": "#1d2f4f", "cvc": "#d8d8d8",
    "inox": "#b8b8b8", "voisin": "#e2ded6", "terre": "#8c7d62", "asphalte": "#3d3d3f", "trottoir": "#bdb9b0", "paves": "#a39c90",
    "marquage": "#ffffff", "sol_pierre": "#cdbd9d", "gravier": "#bab3a6", "deck": "#8e6a4a", "gazon": "#6b9a4b", "eau": "#5b8fa8",
    "sol_porcelaine": "#e8e3da", "parquet": "#b48c63", "sol_marbre": "#f0ede8", "galets": "#a8a196", "dalles": "#c6c1b6",
}


if __name__ == "__main__":
    bx = build()
    from collections import Counter
    print(len(bx), "boîtes")
    print(Counter(b.mat for b in bx).most_common())
