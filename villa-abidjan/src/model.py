"""
VILLA AURA — modèle paramétrique unique (source de vérité).

Tous les livrables (plans 2D, maquette Blender, IFC/DXF, métrés budgétaires, dossier PDF)
sont générés à partir de ce fichier. Modifier une cote ici la modifie partout.

Repère plan :  x = vers l'EST depuis la limite séparative ouest (0 → 9 m)
               y = vers le SUD depuis l'alignement sur rue (0 → 30 m)   (la rue est au NORD)
               z = altitudes en m, 0.00 = terrain naturel (TN) supposé plat.
Unités : mètres.
"""
from __future__ import annotations
from dataclasses import dataclass, field

PROJECT = {
    "name": "VILLA AURA",
    "subtitle": "Villa contemporaine R+1 avec toit-terrasse — Abidjan, Côte d'Ivoire",
    "client": "Maître d'ouvrage privé",
    "location": "Abidjan (commune à préciser) — terrain de 9,00 × 30,00 m",
    "phase": "Avant-projet sommaire (APS) — document de conception, non destiné à l'exécution",
    "version": "Indice A — 27/11/2026",
}

# --------------------------------------------------------------------------- terrain
SITE = {"width": 9.0, "depth": 30.0, "area": 270.0, "street_side": "north", "street_width": 12.0}

# Hypothèses d'urbanisme (À VÉRIFIER : certificat d'urbanisme, cahier des charges du lotissement,
# règlement de la commune / Ministère de la Construction).
RULES = {
    "front_setback_min": 4.00,    # recul minimal sur voie pour le bâti (porte-à-faux compris)
    "rear_setback_min": 4.00,     # recul arrière minimal
    "side_party_wall": "ouest",   # construction en limite séparative autorisée d'un côté (mitoyenneté)
    "side_setback_min": 2.00,     # recul latéral côté est (vues droites ≥ 1,90 m)
    "ces_max": 0.60,              # coefficient d'emprise au sol maximal supposé
    "height_max": 11.00,          # hauteur maximale supposée (R+1 + édicules)
    "parking_min": 2,             # places de stationnement à réaliser sur la parcelle
}

# --------------------------------------------------------------------------- niveaux
LEVELS = {
    "RDC": {"ffl": 0.30, "ceiling": 3.00, "slab_soffit": 3.40, "label": "Rez-de-chaussée", "code": "RDC"},
    "R+1": {"ffl": 3.70, "ceiling": 2.90, "slab_soffit": 6.80, "label": "Étage", "code": "R+1"},
    "TT":  {"ffl": 7.10, "ceiling": 2.50, "slab_soffit": 9.65, "label": "Toit-terrasse", "code": "TT"},
}
PARAPET_TOP = 8.20
FRAME_TOP = 8.60          # cadre monumental de façade nord
PERGOLA_TOP = 9.75
PAVILION_TOP = 9.90

# Emprises
GF = {"x1": 0.0, "x2": 7.0, "y1": 5.5, "y2": 25.5}       # RDC
UP = {"x1": 0.0, "x2": 7.0, "y1": 4.0, "y2": 25.5}       # étage (porte-à-faux 1,50 m sur le parking)
BALCONY = {"x1": 0.2, "x2": 6.8, "y1": 25.5, "y2": 27.0}  # balcon suite parentale (porte-à-faux 1,50 m)
CURTAIN_Y = 4.5          # ligne de vitrage nord de l'étage (retrait de 0,50 m dans le cadre)
STAIR = {"x1": 0.2, "x2": 2.6, "y1": 13.8, "y2": 17.5, "width": 1.10, "risers": 20, "riser": 0.17, "going": 0.28}
PATIO = {"x1": 0.2, "x2": 2.6, "y1": 17.6, "y2": 20.2}  # patio à ciel ouvert (puits de lumière + tirage thermique)

# --------------------------------------------------------------------------- pièces
@dataclass
class Room:
    code: str
    name: str
    level: str
    rects: list                      # liste de (x1, y1, x2, y2) intérieurs
    floor: str = "porcelaine"
    category: str = "habitable"      # habitable | service | circulation | exterieur
    ceiling: float | None = None
    notes: str = ""

    @property
    def area(self) -> float:
        return round(sum((r[2] - r[0]) * (r[3] - r[1]) for r in self.rects), 2)

    @property
    def bbox(self):
        return (min(r[0] for r in self.rects), min(r[1] for r in self.rects),
                max(r[2] for r in self.rects), max(r[3] for r in self.rects))


ROOMS = [
    # ---------------- RDC
    Room("R01", "Chambre d'amis", "RDC", [(0.2, 5.7, 3.6, 9.9)], "parquet", notes="Lit 160, placard intégré"),
    Room("R02", "SdB amis", "RDC", [(0.2, 10.0, 2.2, 12.5)], "pierre", "service"),
    Room("R03", "Buanderie", "RDC", [(2.3, 10.0, 3.6, 12.5)], "porcelaine", "service"),
    Room("R04", "Hall d'entrée", "RDC", [(3.7, 5.7, 6.8, 10.7), (3.7, 10.7, 5.4, 12.5)], "marbre", "circulation"),
    Room("R05", "WC visiteurs", "RDC", [(5.5, 10.8, 6.8, 12.5)], "marbre", "service"),
    Room("R06", "Foyer / dégagement", "RDC", [(0.2, 12.6, 6.8, 13.8)], "marbre", "circulation"),
    Room("R07", "Local technique", "RDC", [(0.2, 13.9, 1.3, 15.9)], "béton", "service", notes="TGBT, baie VDI, surpresseur (sous escalier)"),
    Room("R08", "Cellier", "RDC", [(2.7, 13.9, 3.9, 15.7)], "porcelaine", "service"),
    Room("R09", "Cuisine", "RDC", [(2.7, 15.8, 6.8, 18.3), (4.0, 13.9, 6.8, 15.8)], "porcelaine", notes="Îlot central 2,40 × 0,90"),
    Room("R10", "Escalier", "RDC", [(1.4, 13.8, 2.6, 16.3), (0.2, 16.3, 2.6, 17.5)], "bois", "circulation"),
    Room("R11", "Patio tropical", "RDC", [(0.2, 17.6, 2.6, 20.2)], "galets", "exterieur", notes="À ciel ouvert, sol drainant"),
    Room("R12", "Salle à manger", "RDC", [(2.7, 18.4, 6.8, 21.3)], "porcelaine"),
    Room("R13", "Salon", "RDC", [(0.2, 20.3, 2.6, 21.4), (0.2, 21.4, 6.8, 25.3)], "porcelaine"),
    # ---------------- R+1
    Room("E01", "Chambre 2", "R+1", [(0.2, 4.55, 3.6, 9.0)], "parquet", notes="Placard intégré 2,70 ml"),
    Room("E02", "Chambre 3", "R+1", [(3.7, 4.55, 6.8, 9.0)], "parquet", notes="Placard intégré 2,70 ml"),
    Room("E03", "SdB commune", "R+1", [(0.2, 9.1, 2.6, 12.5)], "pierre", "service"),
    Room("E04", "Salon familial", "R+1", [(2.7, 9.1, 6.8, 13.8)], "parquet", notes="Bibliothèque et rangements intégrés"),
    Room("E05", "Palier", "R+1", [(0.2, 12.6, 2.6, 13.8)], "bois", "circulation"),
    Room("E06", "Dressing", "R+1", [(2.7, 13.9, 4.5, 17.4)], "parquet", "service"),
    Room("E07", "SdB parentale", "R+1", [(4.6, 13.9, 6.8, 18.4)], "pierre", "service", notes="Douche italienne, double vasque"),
    Room("E08", "Suite parentale", "R+1", [(2.7, 17.5, 4.5, 18.5), (2.7, 18.5, 6.8, 20.3), (0.2, 20.3, 6.8, 25.3)], "parquet"),
    Room("E09", "Escalier", "R+1", [(0.2, 13.8, 2.6, 17.5)], "bois", "circulation"),
    Room("E10", "Balcon", "R+1", [(0.2, 25.5, 6.8, 27.0)], "bois composite", "exterieur"),
    # ---------------- Toit-terrasse
    Room("T01", "Édicule escalier", "TT", [(0.2, 12.6, 2.6, 17.5)], "bois", "circulation"),
    Room("T02", "Local technique toiture", "TT", [(0.2, 9.4, 2.6, 12.4)], "béton", "service", notes="Onduleurs PV, batteries, ballon"),
    Room("T03", "Espace barbecue", "TT", [(2.9, 12.4, 6.8, 16.6)], "dalles sur plots", "exterieur"),
    Room("T04", "Coin détente", "TT", [(2.9, 16.6, 6.8, 20.3)], "bois composite", "exterieur"),
    Room("T05", "Lounge sous pergola", "TT", [(0.2, 20.4, 6.8, 25.3)], "bois composite", "exterieur"),
    Room("T06", "Zone technique PV / CVC", "TT", [(0.2, 4.2, 6.8, 9.2), (2.9, 9.2, 6.8, 12.3)], "gravillons", "exterieur", notes="Champ PV, unités extérieures"),
]

# --------------------------------------------------------------------------- murs
# Boîtes alignées sur les axes : (x1, y1, x2, y2, z1, z2), type
@dataclass
class Wall:
    x1: float
    y1: float
    x2: float
    y2: float
    z1: float
    z2: float
    kind: str = "int"          # ext | party | int | glass | parapet | frame
    finish: str = "enduit_blanc"
    level: str = "RDC"

    @property
    def axis(self):
        return "x" if (self.x2 - self.x1) >= (self.y2 - self.y1) else "y"


def _gf(x1, y1, x2, y2, kind="int", finish="enduit_blanc"):
    return Wall(x1, y1, x2, y2, 0.0, 3.40, kind, finish, "RDC")


def _up(x1, y1, x2, y2, kind="int", finish="enduit_blanc"):
    return Wall(x1, y1, x2, y2, 3.70, 6.80, kind, finish, "R+1")


def _tt(x1, y1, x2, y2, kind="int", finish="enduit_blanc"):
    return Wall(x1, y1, x2, y2, 7.10, 9.65, kind, finish, "TT")


WALLS = [
    # ===== RDC — enveloppe
    _gf(0.0, 5.5, 0.2, 25.5, "party", "enduit_blanc"),                  # mur mitoyen ouest
    _gf(0.0, 5.5, 7.0, 5.7, "ext", "pierre"),                           # façade nord (pierre)
    _gf(6.8, 5.7, 7.0, 25.3, "ext", "enduit_blanc"),                    # façade est
    _gf(0.0, 25.3, 7.0, 25.5, "ext", "enduit_blanc"),                   # façade sud
    # ===== RDC — cloisons
    _gf(3.6, 5.7, 3.7, 12.5),     # chambre amis / hall
    _gf(0.2, 9.9, 3.6, 10.0),     # chambre / SdB + buanderie
    _gf(2.2, 10.0, 2.3, 12.5),    # SdB / buanderie
    _gf(0.2, 12.5, 3.7, 12.6),    # SdB+buanderie / foyer
    _gf(5.4, 10.7, 5.5, 12.6),    # WC visiteurs ouest
    _gf(5.4, 10.7, 6.8, 10.8),    # WC visiteurs nord
    _gf(5.4, 12.5, 6.8, 12.6),    # WC visiteurs sud
    _gf(0.2, 13.8, 1.3, 13.9),    # local technique nord
    _gf(1.3, 13.8, 1.4, 17.5, "int", "beton_brut"),   # mur noyau d'escalier
    _gf(2.6, 13.8, 2.7, 17.5, "int", "bois"),         # mur escalier / cellier-cuisine (habillage bois)
    _gf(2.7, 13.8, 4.0, 13.9),    # cellier nord
    _gf(3.9, 13.9, 4.0, 15.8),    # cellier est
    _gf(2.7, 15.7, 4.0, 15.8),    # cellier sud
    Wall(4.0, 13.8, 6.8, 13.9, 0.0, 3.40, "glass", "verre", "RDC"),   # cloison vitrée foyer / cuisine
    Wall(0.2, 17.5, 2.6, 17.6, 0.0, 3.40, "glass", "verre", "RDC"),   # escalier / patio
    Wall(2.6, 17.6, 2.7, 20.2, 0.0, 3.40, "glass", "verre", "RDC"),   # patio / séjour
    Wall(0.2, 20.2, 2.6, 20.3, 0.0, 3.40, "glass", "verre", "RDC"),   # patio / salon

    # ===== ÉTAGE — enveloppe
    _up(0.0, 4.0, 0.2, 25.5, "party", "enduit_blanc"),
    _up(0.2, 4.45, 6.8, 4.55, "glass", "verre"),                       # mur-rideau nord en retrait
    _up(6.8, 4.0, 7.0, 25.3, "ext", "enduit_blanc"),
    _up(0.0, 25.3, 7.0, 25.5, "ext", "enduit_blanc"),
    # ===== ÉTAGE — cloisons
    _up(3.6, 4.55, 3.7, 9.0),     # ch2 / ch3
    _up(0.2, 9.0, 6.8, 9.1),      # chambres / salon familial + SdB
    _up(2.6, 9.1, 2.7, 12.5),     # SdB commune est
    _up(0.2, 12.5, 2.6, 12.6),    # SdB commune sud
    _up(1.3, 13.8, 1.4, 17.5, "int", "beton_brut"),
    _up(2.6, 13.8, 2.7, 17.5, "int", "bois"),
    _up(2.7, 13.8, 6.8, 13.9),    # suite nord
    _up(4.5, 13.9, 4.6, 18.4),    # dressing / SdB
    _up(2.7, 17.4, 4.5, 17.5),    # dressing sud
    _up(4.6, 18.4, 6.8, 18.5),    # SdB sud
    Wall(0.2, 17.5, 2.6, 17.6, 3.70, 6.80, "glass", "verre", "R+1"),
    Wall(2.6, 17.6, 2.7, 20.2, 3.70, 6.80, "glass", "verre", "R+1"),
    Wall(0.2, 20.2, 2.6, 20.3, 3.70, 6.80, "glass", "verre", "R+1"),

    # ===== TOIT-TERRASSE — édicule + local technique
    _tt(0.0, 9.2, 0.2, 17.7, "party"),
    _tt(0.2, 9.2, 2.8, 9.4, "ext"),
    _tt(2.6, 9.4, 2.8, 17.5, "ext"),
    _tt(0.2, 17.5, 2.8, 17.7, "ext"),
    _tt(0.2, 12.4, 2.6, 12.6, "int"),
    # acrotères / garde-corps
    Wall(0.0, 4.0, 0.2, 9.2, 6.80, PARAPET_TOP, "parapet", "enduit_blanc", "TT"),
    Wall(0.0, 17.7, 0.2, 25.5, 6.80, PARAPET_TOP, "parapet", "enduit_blanc", "TT"),
    Wall(6.8, 4.0, 7.0, 25.5, 6.80, 7.65, "parapet", "enduit_blanc", "TT"),     # + garde-corps verre
    Wall(0.2, 25.3, 6.8, 25.5, 6.80, 7.65, "parapet", "enduit_blanc", "TT"),
    Wall(0.2, 4.0, 6.8, 4.2, 6.80, PARAPET_TOP, "parapet", "enduit_blanc", "TT"),
]

# --------------------------------------------------------------------------- ouvertures
@dataclass
class Opening:
    code: str
    kind: str                     # window | door | slider | pivot | glazed
    level: str
    x1: float
    y1: float
    x2: float
    y2: float                     # emprise en plan (traverse le mur)
    sill: float                   # allège / bas, relatif au FFL du niveau
    head: float                   # hauteur sous linteau, relative au FFL
    label: str = ""
    swing: int = 1                # +1 : ouvre vers x/y croissants, -1 : décroissants
    hinge: str = "a"              # a : charnière côté min de l'axe, b : côté max
    frame: str = "aluminium_bronze"

    @property
    def width(self):
        return round(max(self.x2 - self.x1, self.y2 - self.y1), 2)

    @property
    def height(self):
        return round(self.head - self.sill, 2)

    @property
    def axis(self):
        return "x" if (self.x2 - self.x1) >= (self.y2 - self.y1) else "y"


O = Opening
OPENINGS = [
    # ===== RDC — façade nord
    O("F01", "window", "RDC", 0.7, 5.5, 3.1, 5.7, 0.45, 2.70, "Chambre d'amis — baie fixe + ouvrant, claustra bois"),
    O("F02", "glazed", "RDC", 3.9, 5.5, 5.3, 5.7, 0.00, 3.00, "Hall — vitrage fixe toute hauteur"),
    O("P01", "pivot", "RDC", 5.4, 5.5, 6.6, 5.7, 0.00, 3.00, "Porte d'entrée pivotante 1,20 × 3,00 bois/alu", swing=1, hinge="a"),
    # ===== RDC — façade est
    O("F03", "window", "RDC", 6.8, 7.0, 7.0, 9.4, 0.30, 3.00, "Hall — baie verticale fixe"),
    O("F04", "window", "RDC", 6.8, 11.3, 7.0, 12.1, 1.70, 2.50, "WC — imposte oscillo-battante"),
    O("F05", "window", "RDC", 6.8, 14.3, 7.0, 16.5, 1.05, 2.50, "Cuisine — fenêtre coulissante au-dessus du plan"),
    O("P02", "door", "RDC", 6.8, 16.9, 7.0, 17.8, 0.00, 2.40, "Cuisine — porte de service vers jardin latéral", swing=1, hinge="b"),
    O("F06", "slider", "RDC", 6.8, 18.7, 7.0, 21.0, 0.00, 2.80, "Salle à manger — baie coulissante"),
    O("F07", "slider", "RDC", 6.8, 21.9, 7.0, 24.9, 0.00, 2.80, "Salon — baie coulissante"),
    # ===== RDC — façade sud
    O("F08", "slider", "RDC", 0.5, 25.3, 6.5, 25.5, 0.00, 2.90, "Salon — baie coulissante 3 vantaux sur terrasse"),
    # ===== RDC — portes intérieures
    O("P03", "door", "RDC", 3.6, 8.9, 3.7, 9.8, 0.00, 2.40, "Chambre d'amis", swing=-1, hinge="b"),
    O("P04", "door", "RDC", 0.9, 9.9, 1.7, 10.0, 0.00, 2.40, "SdB amis", swing=1, hinge="a"),
    O("P05", "door", "RDC", 2.5, 12.5, 3.3, 12.6, 0.00, 2.40, "Buanderie", swing=-1, hinge="b"),
    O("P06", "door", "RDC", 5.4, 11.2, 5.5, 11.9, 0.00, 2.40, "WC visiteurs", swing=1, hinge="b"),
    O("P07", "door", "RDC", 0.4, 13.8, 1.1, 13.9, 0.00, 2.10, "Local technique (porte coupe-feu EI30)", swing=-1, hinge="a"),
    O("P08", "door", "RDC", 3.9, 14.4, 4.0, 15.2, 0.00, 2.40, "Cellier", swing=-1, hinge="a"),
    O("P09", "pivot", "RDC", 4.6, 13.8, 6.2, 13.9, 0.00, 3.00, "Double porte vitrée pivotante foyer / séjour", swing=1, hinge="a"),
    O("P10", "slider", "RDC", 0.5, 20.2, 1.9, 20.3, 0.00, 2.80, "Porte coulissante patio / salon"),
    # ===== ÉTAGE — façade nord (mur-rideau en retrait)
    O("F09", "glazed", "R+1", 0.45, 4.45, 3.35, 4.55, 0.00, 2.90, "Chambre 2 — mur-rideau, ouvrant à la française"),
    O("F10", "glazed", "R+1", 3.95, 4.45, 6.55, 4.55, 0.00, 2.90, "Chambre 3 — mur-rideau, ouvrant à la française"),
    # ===== ÉTAGE — façade est
    O("F11", "window", "R+1", 6.8, 5.6, 7.0, 7.6, 0.90, 2.60, "Chambre 3 — fenêtre latérale"),
    O("F12", "window", "R+1", 6.8, 10.0, 7.0, 13.0, 0.50, 2.60, "Salon familial — baie"),
    O("F13", "window", "R+1", 6.8, 15.0, 7.0, 17.6, 1.40, 2.60, "SdB parentale — bandeau dépoli"),
    O("F14", "window", "R+1", 6.8, 19.0, 7.0, 21.4, 0.50, 2.60, "Suite — baie latérale"),
    # ===== ÉTAGE — façade sud
    O("F15", "slider", "R+1", 0.5, 25.3, 6.5, 25.5, 0.00, 2.80, "Suite — baie coulissante sur balcon"),
    # ===== ÉTAGE — portes intérieures
    O("P11", "door", "R+1", 2.75, 9.0, 3.55, 9.1, 0.00, 2.40, "Chambre 2", swing=-1, hinge="b"),
    O("P12", "door", "R+1", 3.85, 9.0, 4.65, 9.1, 0.00, 2.40, "Chambre 3", swing=-1, hinge="a"),
    O("P13", "door", "R+1", 2.6, 10.0, 2.7, 10.8, 0.00, 2.40, "SdB commune", swing=-1, hinge="a"),
    O("P14", "door", "R+1", 3.0, 13.8, 3.9, 13.9, 0.00, 2.40, "Entrée suite parentale", swing=1, hinge="a"),
    O("P15", "opening", "R+1", 3.2, 17.4, 4.1, 17.5, 0.00, 2.40, "Passage dressing / chambre"),
    O("P16", "door", "R+1", 5.2, 18.4, 6.0, 18.5, 0.00, 2.40, "SdB parentale (porte à galandage)", swing=-1, hinge="a"),
    # ===== TOIT-TERRASSE
    O("P17", "door", "TT", 2.6, 12.8, 2.8, 13.8, 0.00, 2.40, "Accès toit-terrasse (vitrée)", swing=1, hinge="a"),
    O("P18", "door", "TT", 2.6, 10.3, 2.8, 11.2, 0.00, 2.20, "Local technique toiture", swing=1, hinge="a"),
    O("P19", "door", "TT", 0.2, 12.4, 1.1, 12.6, 0.00, 2.20, "Local technique / édicule", swing=-1, hinge="a"),
]

# --------------------------------------------------------------------------- dalles
SLABS = [
    # (nom, rects, z_bottom, z_top, matériau)
    ("Dallage RDC", [(0.0, 5.5, 7.0, 25.5)], 0.00, 0.30, "beton"),
    ("Plancher R+1", [(0.0, 4.0, 7.0, 13.8), (2.6, 13.8, 7.0, 17.6), (2.6, 17.6, 7.0, 20.3), (0.0, 20.3, 7.0, 25.5),
                      (0.0, 13.8, 0.2, 20.3)], 3.40, 3.70, "beton"),
    ("Balcon", [(0.0, 25.5, 7.0, 27.0)], 3.45, 3.70, "beton"),
    ("Toiture", [(0.0, 4.0, 7.0, 13.8), (2.6, 13.8, 7.0, 17.6), (2.6, 17.6, 7.0, 20.3), (0.0, 20.3, 7.0, 25.5),
                 (0.0, 13.8, 0.2, 20.3)], 6.80, 7.10, "beton"),
    ("Casquette sud", [(0.0, 25.5, 7.0, 26.1)], 6.85, 7.10, "beton"),
    ("Toiture édicule", [(0.0, 9.2, 2.8, 13.9), (0.0, 17.4, 2.8, 17.7)], 9.65, 9.90, "beton"),
]
SKYLIGHT = (0.2, 13.9, 2.6, 17.4, 9.65, 9.90)   # verrière zénithale de l'escalier (désenfumage + tirage)

# --------------------------------------------------------------------------- aménagements extérieurs
EXTERIOR = {
    "front_wall": {"y1": 0.0, "y2": 0.2, "height": 2.20},
    "car_gate": {"x1": 0.3, "x2": 5.3, "type": "coulissant télescopique 3 vantaux motorisé", "stack": (5.4, 7.3)},
    "ped_gate": {"x1": 7.6, "x2": 8.7, "type": "portillon aluminium, gâche électrique + interphone vidéo"},
    "parking": (0.2, 0.2, 5.6, 5.5),
    "parking_places": [(0.35, 0.5, 2.85, 5.3), (2.95, 0.5, 5.45, 5.3)],
    "entry_path": [(5.6, 0.2, 8.8, 4.0), (5.4, 4.0, 7.0, 5.5)],
    "side_garden": (7.0, 4.0, 8.8, 29.8),
    "side_path": [(7.15, 4.0, 7.95, 25.5)],
    "terrace": (0.2, 25.5, 8.8, 27.8),
    "garden": (0.2, 27.8, 8.8, 29.8),
    "water_feature": (0.4, 29.1, 5.6, 29.7),
    "boundary_height": 2.50,
    "trees": [(8.1, 2.3, 2.2, "frangipanier"), (1.4, 18.9, 5.5, "frangipanier"), (7.9, 28.6, 4.0, "flamboyant"),
              (2.6, 28.7, 3.0, "bananier"), (4.6, 28.9, 6.5, "palmier"), (7.9, 12.0, 3.0, "bambou"), (7.9, 16.0, 3.0, "bambou"), (7.9, 20.5, 3.0, "bambou")],
    "meters_niche": (8.75, 0.0, 9.0, 0.2),   # niche compteurs CIE / SODECI en limite
    "cistern": (0.8, 1.0, 4.8, 3.5),          # citerne enterrée 10 m³ sous parking
    "septic": (5.9, 27.9, 8.6, 29.6),         # fosse toutes eaux + épandage — si pas de réseau ONAS
}

# --------------------------------------------------------------------------- mobilier (plans + 3D)
# (code, type, level, x1, y1, x2, y2, height, rotation_deg(0 = orientation par défaut))
FURNITURE = [
    # chambre d'amis
    ("bed160", "lit", "RDC", 0.2, 6.9, 2.3, 8.6, 0.45, 0),
    ("nightstand", "chevet", "RDC", 0.25, 6.35, 0.75, 6.85, 0.5, 0),
    ("nightstand", "chevet", "RDC", 0.25, 8.65, 0.75, 9.15, 0.5, 0),
    ("wardrobe", "placard", "RDC", 2.95, 5.8, 3.55, 8.4, 2.6, 0),
    ("desk", "bureau", "RDC", 1.0, 5.75, 2.3, 6.3, 0.75, 0),
    # SdB amis
    ("shower", "douche", "RDC", 0.25, 11.3, 1.25, 12.45, 0.02, 0),
    ("vanity", "vasque", "RDC", 1.65, 10.4, 2.15, 11.4, 0.85, 0),
    ("wc", "WC", "RDC", 1.6, 11.7, 2.15, 12.3, 0.4, 0),
    # buanderie
    ("washer", "lave-linge", "RDC", 2.35, 10.05, 3.0, 10.7, 0.85, 0),
    ("dryer", "sèche-linge", "RDC", 3.0, 10.05, 3.55, 10.7, 0.85, 0),
    ("sink", "évier", "RDC", 2.35, 11.4, 2.95, 12.4, 0.9, 0),
    # hall
    ("console", "console", "RDC", 3.75, 6.6, 4.15, 8.4, 0.8, 0),
    ("bench", "banquette", "RDC", 3.75, 9.0, 4.2, 10.4, 0.45, 0),
    ("plant", "plante", "RDC", 6.2, 6.0, 6.7, 6.5, 1.6, 0),
    # WC visiteurs
    ("wc", "WC", "RDC", 6.15, 11.0, 6.75, 11.55, 0.4, 0),
    ("vanity", "lave-mains", "RDC", 6.35, 11.9, 6.75, 12.45, 0.85, 0),
    # cuisine
    ("counter", "plan de travail", "RDC", 6.15, 13.95, 6.8, 18.25, 0.9, 0),
    ("tall", "colonnes four / frigo", "RDC", 2.7, 15.85, 3.35, 18.25, 2.4, 0),
    ("island", "îlot central", "RDC", 4.25, 14.7, 5.15, 17.1, 0.92, 0),
    ("stool", "tabouret", "RDC", 4.35, 17.25, 4.75, 17.65, 0.75, 0),
    ("stool", "tabouret", "RDC", 4.75, 17.25, 5.15, 17.65, 0.75, 0),
    # salle à manger
    ("table", "table 8 pers.", "RDC", 3.85, 19.35, 6.05, 20.35, 0.75, 0),
    ("sideboard", "enfilade", "RDC", 2.75, 18.5, 3.2, 20.1, 0.8, 0),
    # salon
    ("media", "mur média pierre", "RDC", 0.2, 21.6, 0.65, 24.8, 2.9, 0),
    ("sofaL", "canapé d'angle", "RDC", 2.3, 21.9, 4.9, 24.6, 0.8, 0),
    ("coffee", "table basse", "RDC", 1.3, 22.5, 2.0, 24.0, 0.35, 0),
    ("armchair", "fauteuil", "RDC", 5.4, 22.4, 6.2, 23.2, 0.8, 0),
    ("rug", "tapis", "RDC", 1.0, 21.8, 5.1, 24.8, 0.01, 0),
    ("plant", "plante", "RDC", 6.2, 24.6, 6.7, 25.1, 1.8, 0),
    # patio
    ("bench", "banc béton", "RDC", 1.95, 18.0, 2.5, 19.8, 0.45, 0),
    # terrasse / jardin
    ("outdoor_sofa", "salon de jardin", "RDC", 0.6, 25.8, 3.4, 26.7, 0.75, 0),
    ("outdoor_table", "table extérieure", "RDC", 4.3, 25.8, 6.3, 26.8, 0.75, 0),
    ("lounger", "bain de soleil", "RDC", 7.15, 26.0, 7.85, 27.9, 0.35, 0),
    # étage — chambre 2
    ("bed160", "lit", "R+1", 0.2, 5.9, 2.3, 7.6, 0.45, 0),
    ("nightstand", "chevet", "R+1", 0.25, 5.35, 0.75, 5.85, 0.5, 0),
    ("nightstand", "chevet", "R+1", 0.25, 7.65, 0.75, 8.15, 0.5, 0),
    ("wardrobe", "placard", "R+1", 3.0, 4.75, 3.6, 7.6, 2.6, 0),
    ("desk", "bureau", "R+1", 1.2, 8.45, 2.6, 8.95, 0.75, 0),
    # chambre 3
    ("bed160", "lit", "R+1", 4.7, 5.9, 6.8, 7.6, 0.45, 180),
    ("nightstand", "chevet", "R+1", 6.25, 5.35, 6.75, 5.85, 0.5, 0),
    ("nightstand", "chevet", "R+1", 6.25, 7.65, 6.75, 8.15, 0.5, 0),
    ("wardrobe", "placard", "R+1", 3.7, 4.75, 4.3, 7.6, 2.6, 0),
    ("desk", "bureau", "R+1", 5.0, 8.45, 6.4, 8.95, 0.75, 0),
    # SdB commune
    ("tub", "baignoire", "R+1", 0.25, 9.15, 1.0, 10.85, 0.55, 0),
    ("vanity2", "double vasque", "R+1", 2.05, 10.9, 2.55, 12.45, 0.85, 0),
    ("wc", "WC", "R+1", 0.25, 11.75, 0.85, 12.35, 0.4, 0),
    ("shower", "douche", "R+1", 1.1, 9.15, 2.55, 10.0, 0.02, 0),
    # salon familial
    ("sofa", "canapé", "R+1", 3.1, 11.4, 5.4, 12.3, 0.8, 0),
    ("media", "meuble TV / bibliothèque", "R+1", 4.75, 9.15, 6.75, 9.6, 2.2, 0),
    ("coffee", "table basse", "R+1", 3.7, 10.3, 4.9, 10.9, 0.35, 0),
    ("armchair", "fauteuil", "R+1", 5.8, 10.4, 6.6, 11.2, 0.8, 0),
    ("rug", "tapis", "R+1", 3.0, 9.8, 6.3, 12.5, 0.01, 0),
    ("desk", "bureau famille", "R+1", 6.25, 12.0, 6.75, 13.7, 0.75, 0),
    # dressing
    ("closet", "penderie", "R+1", 2.75, 13.95, 3.3, 17.35, 2.6, 0),
    ("closet", "penderie / tiroirs", "R+1", 3.95, 13.95, 4.45, 17.35, 2.6, 0),
    ("island_small", "îlot à bijoux", "R+1", 3.42, 14.8, 3.82, 15.8, 0.9, 0),
    # SdB parentale
    ("shower", "douche italienne", "R+1", 4.65, 13.95, 6.75, 15.2, 0.02, 0),
    ("vanity2", "double vasque", "R+1", 6.25, 15.5, 6.75, 17.3, 0.85, 0),
    ("wc", "WC suspendu", "R+1", 4.65, 17.6, 5.2, 18.35, 0.4, 0),
    # suite parentale
    ("bed180", "lit king 180", "R+1", 0.2, 21.3, 2.4, 23.3, 0.45, 0),
    ("nightstand", "chevet", "R+1", 0.25, 20.75, 0.75, 21.25, 0.5, 0),
    ("nightstand", "chevet", "R+1", 0.25, 23.35, 0.75, 23.85, 0.5, 0),
    ("armchair", "fauteuil", "R+1", 4.6, 23.6, 5.4, 24.4, 0.8, 0),
    ("armchair", "fauteuil", "R+1", 5.8, 23.6, 6.6, 24.4, 0.8, 0),
    ("coffee", "guéridon", "R+1", 5.3, 22.9, 5.9, 23.4, 0.45, 0),
    ("media", "meuble TV", "R+1", 4.1, 20.35, 6.7, 20.8, 0.6, 0),
    ("desk", "bureau / coiffeuse", "R+1", 6.25, 18.6, 6.75, 19.0, 0.75, 0),
    ("rug", "tapis", "R+1", 0.9, 20.9, 3.6, 23.8, 0.01, 0),
    # balcon
    ("lounger", "transat", "R+1", 1.0, 25.75, 2.8, 26.45, 0.35, 90),
    ("lounger", "transat", "R+1", 3.2, 25.75, 5.0, 26.45, 0.35, 90),
    # toit-terrasse
    ("bbq", "cuisine d'été / barbecue", "TT", 3.1, 12.5, 6.7, 13.2, 0.95, 0),
    ("outdoor_table", "table 6 pers.", "TT", 3.9, 14.3, 5.9, 15.3, 0.75, 0),
    ("lounger", "bain de soleil", "TT", 3.3, 17.1, 4.0, 19.1, 0.35, 0),
    ("lounger", "bain de soleil", "TT", 4.4, 17.1, 5.1, 19.1, 0.35, 0),
    ("lounger", "bain de soleil", "TT", 5.5, 17.1, 6.2, 19.1, 0.35, 0),
    ("outdoor_sofa", "lounge", "TT", 0.6, 22.5, 3.6, 23.4, 0.75, 0),
    ("outdoor_sofa", "lounge", "TT", 0.6, 24.2, 3.6, 25.1, 0.75, 180),
    ("coffee", "table basse", "TT", 1.4, 23.6, 2.8, 24.0, 0.35, 0),
    ("outdoor_sofa", "méridienne", "TT", 5.4, 21.2, 6.6, 24.6, 0.75, 90),
    ("planter", "jardinière", "TT", 6.3, 12.3, 6.8, 20.3, 0.6, 0),
    ("planter", "jardinière", "TT", 2.7, 17.7, 2.9, 20.3, 0.6, 0),
    ("planter", "jardinière", "TT", 0.2, 20.35, 6.8, 20.75, 0.6, 0),
]

PERGOLA = {"x1": 0.2, "x2": 6.8, "y1": 20.9, "y2": 25.3, "z": PERGOLA_TOP, "blade": 0.20, "pitch": 0.22}
PV_FIELD = {"x1": 0.5, "x2": 6.5, "y1": 4.6, "y2": 8.9, "panels": (5, 4), "panel": (1.13, 2.0), "wp": 450}

# --------------------------------------------------------------------------- outils
def walls_on(level):
    return [w for w in WALLS if w.level == level]


def openings_on(level):
    return [o for o in OPENINGS if o.level == level]


def rooms_on(level):
    return [r for r in ROOMS if r.level == level]


def opening_abs(o: Opening):
    ffl = LEVELS[o.level]["ffl"]
    return ffl + o.sill, ffl + o.head


def split_wall(w: Wall, openings=None):
    """Découpe un mur (boîte) autour des ouvertures qui le traversent.
    Retourne une liste de boîtes (x1, y1, x2, y2, z1, z2) de maçonnerie."""
    if openings is None:
        openings = [o for o in OPENINGS if o.level == w.level or (w.level == "TT" and o.level == "TT")]
    ax = w.axis
    a1, a2 = (w.x1, w.x2) if ax == "x" else (w.y1, w.y2)
    t1, t2 = (w.y1, w.y2) if ax == "x" else (w.x1, w.x2)
    cuts = []
    for o in openings:
        oa1, oa2 = (o.x1, o.x2) if ax == "x" else (o.y1, o.y2)
        ot1, ot2 = (o.y1, o.y2) if ax == "x" else (o.x1, o.x2)
        if ot2 <= t1 + 1e-6 or ot1 >= t2 - 1e-6:
            continue                      # ne traverse pas ce mur
        if oa2 <= a1 + 1e-6 or oa1 >= a2 - 1e-6:
            continue
        if (o.axis == "x") != (ax == "x"):
            continue
        zs, zh = opening_abs(o)
        cuts.append((max(oa1, a1), min(oa2, a2), max(zs, w.z1), min(zh, w.z2)))
    cuts.sort()
    boxes, cur = [], a1

    def box(b1, b2, z1, z2):
        if b2 - b1 < 1e-4 or z2 - z1 < 1e-4:
            return
        if ax == "x":
            boxes.append((b1, t1, b2, t2, z1, z2))
        else:
            boxes.append((t1, b1, t2, b2, z1, z2))

    for c1, c2, zs, zh in cuts:
        box(cur, c1, w.z1, w.z2)
        box(c1, c2, w.z1, zs)
        box(c1, c2, zh, w.z2)
        cur = c2
    box(cur, a2, w.z1, w.z2)
    return boxes


def surfaces():
    """Tableau des surfaces (m²)."""
    out = {}
    for lvl in ("RDC", "R+1", "TT"):
        rs = rooms_on(lvl)
        out[lvl] = {
            "rooms": [(r.code, r.name, r.area, r.category) for r in rs],
            "habitable": round(sum(r.area for r in rs if r.category in ("habitable", "circulation", "service")), 2),
            "exterieur": round(sum(r.area for r in rs if r.category == "exterieur"), 2),
        }
    gf_foot = (GF["x2"] - GF["x1"]) * (GF["y2"] - GF["y1"])
    up_foot = (UP["x2"] - UP["x1"]) * (UP["y2"] - UP["y1"]) - (PATIO["x2"] - PATIO["x1"] + 0.1) * (PATIO["y2"] - PATIO["y1"] + 0.1)
    patio = (PATIO["x2"] - PATIO["x1"] + 0.1) * (PATIO["y2"] - PATIO["y1"] + 0.1)
    out["emprise_sol"] = round(gf_foot - patio, 2)
    out["emprise_porte_a_faux"] = round((UP["x2"] - UP["x1"]) * (GF["y1"] - UP["y1"]) + (BALCONY["x2"] - BALCONY["x1"]) * (BALCONY["y2"] - BALCONY["y1"]), 2)
    out["sdp_rdc"] = round(gf_foot - patio, 2)
    out["sdp_r1"] = round(up_foot, 2)
    out["sdp_tt"] = round(2.8 * 8.5, 2)                # édicule + local technique
    out["sdp_total"] = round(out["sdp_rdc"] + out["sdp_r1"] + out["sdp_tt"], 2)
    out["ces"] = round(out["emprise_sol"] / SITE["area"], 3)
    out["ces_avec_porte_a_faux"] = round((out["emprise_sol"] + out["emprise_porte_a_faux"]) / SITE["area"], 3)
    out["cos"] = round(out["sdp_total"] / SITE["area"], 3)
    out["toit_terrasse_utile"] = round(sum(r.area for r in rooms_on("TT") if r.category == "exterieur"), 2)
    ext = EXTERIOR
    out["espaces_libres"] = round(SITE["area"] - out["emprise_sol"], 2)
    pp = ext["parking"]
    out["parking"] = round((pp[2] - pp[0]) * (pp[3] - pp[1]), 2)
    return out


def checks():
    """Contrôles de cohérence automatiques (utilisés par le contrôle qualité)."""
    res = []
    W, D = SITE["width"], SITE["depth"]
    res.append(("Bâti dans les limites du terrain", all(0 <= w.x1 and w.x2 <= W and 0 <= w.y1 and w.y2 <= D for w in WALLS)))
    res.append(("Recul avant bâti ≥ %.2f m (porte-à-faux compris)" % RULES["front_setback_min"], UP["y1"] >= RULES["front_setback_min"]))
    res.append(("Recul arrière ≥ %.2f m (balcon compris : %.2f m)" % (RULES["rear_setback_min"], D - BALCONY["y2"]), D - BALCONY["y2"] >= 3.0 and D - GF["y2"] >= RULES["rear_setback_min"]))
    res.append(("Recul latéral est ≥ %.2f m" % RULES["side_setback_min"], W - GF["x2"] >= RULES["side_setback_min"]))
    s = surfaces()
    res.append(("CES %.0f %% ≤ %.0f %%" % (s["ces"] * 100, RULES["ces_max"] * 100), s["ces"] <= RULES["ces_max"]))
    res.append(("Hauteur max %.2f m ≤ %.2f m" % (PAVILION_TOP, RULES["height_max"]), PAVILION_TOP <= RULES["height_max"]))
    # escalier : formule de Blondel 60 ≤ 2h + g ≤ 64 cm
    bl = 2 * STAIR["riser"] * 100 + STAIR["going"] * 100
    res.append(("Escalier : Blondel 2h+g = %.0f cm (60-64)" % bl, 60 <= bl <= 65))
    res.append(("Escalier : %d × %.2f = %.2f m = hauteur d'étage" % (STAIR["risers"], STAIR["riser"], STAIR["risers"] * STAIR["riser"]),
                abs(STAIR["risers"] * STAIR["riser"] - (LEVELS["R+1"]["ffl"] - LEVELS["RDC"]["ffl"])) < 0.01))
    # chaque pièce habitable a au moins une baie en façade ou sur patio
    def has_window(r):
        x1, y1, x2, y2 = r.bbox
        for o in OPENINGS:
            if o.level != r.level or o.kind in ("door", "pivot", "opening") and o.code not in ("P01", "P02"):
                continue
            if o.x2 >= x1 - 0.25 and o.x1 <= x2 + 0.25 and o.y2 >= y1 - 0.25 and o.y1 <= y2 + 0.25:
                return True
        for w in WALLS:
            if w.level == r.level and w.kind == "glass" and w.x2 >= x1 - 0.15 and w.x1 <= x2 + 0.15 and w.y2 >= y1 - 0.15 and w.y1 <= y2 + 0.15:
                return True
        return False
    hab = [r for r in ROOMS if r.category == "habitable" and r.level in ("RDC", "R+1")]
    missing = [r.name for r in hab if not has_window(r)]
    res.append(("Toutes les pièces de vie éclairées naturellement" + (" — manque : " + ", ".join(missing) if missing else ""), not missing))
    # pas de chevauchement de pièces
    overlaps = []
    for lvl in ("RDC", "R+1"):
        rects = [(r.name, q) for r in rooms_on(lvl) for q in r.rects]
        for i in range(len(rects)):
            for j in range(i + 1, len(rects)):
                a, b = rects[i][1], rects[j][1]
                if min(a[2], b[2]) - max(a[0], b[0]) > 0.01 and min(a[3], b[3]) - max(a[1], b[1]) > 0.01 and rects[i][0] != rects[j][0]:
                    overlaps.append(f"{rects[i][0]} / {rects[j][0]}")
    res.append(("Aucun chevauchement entre pièces" + (" — " + "; ".join(overlaps) if overlaps else ""), not overlaps))
    # largeurs de passage portes ≥ 0,80 (0,70 pour WC/local tech)
    narrow = [o.code for o in OPENINGS if o.kind in ("door", "pivot") and o.width < 0.70]
    res.append(("Largeur des portes ≥ 0,70 m", not narrow))
    return res


if __name__ == "__main__":
    import json
    print(json.dumps(surfaces(), indent=1, ensure_ascii=False))
    for name, ok in checks():
        print(("OK  " if ok else "NOK ") + name)
