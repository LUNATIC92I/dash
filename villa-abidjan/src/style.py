"""Charte graphique du dossier VILLA AURA (polices Inter, palette pierre / bronze)."""
import os
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor

FONT_DIR = os.path.join(os.path.dirname(__file__), "fonts")
_REG = False


def register_fonts():
    global _REG
    if _REG:
        return
    for name, f in [("Inter-Light", "Inter-Light"), ("Inter", "Inter-Regular"), ("Inter-Medium", "Inter-Medium"),
                    ("Inter-SemiBold", "Inter-SemiBold"), ("Inter-Bold", "Inter-Bold"),
                    ("Display-Light", "InterDisplay-Light"), ("Display", "InterDisplay-SemiBold")]:
        pdfmetrics.registerFont(TTFont(name, os.path.join(FONT_DIR, f + ".ttf")))
    from reportlab.lib.fonts import addMapping
    addMapping("Inter", 0, 0, "Inter"); addMapping("Inter", 1, 0, "Inter-Bold")
    addMapping("Inter", 0, 1, "Inter"); addMapping("Inter", 1, 1, "Inter-Bold")
    _REG = True


INK = HexColor("#1c1c1e")
GREY = HexColor("#6b6b70")
MID = HexColor("#a7a5a0")
LIGHT = HexColor("#dedbd4")
PAPER = HexColor("#ffffff")
CREAM = HexColor("#f6f3ee")
BRONZE = HexColor("#8a6a45")
SAND = HexColor("#d9c7a6")
STONE = HexColor("#efe9df")
DARK = HexColor("#151517")
BLUE = HexColor("#2f6f9f")
RED = HexColor("#b3342d")
GREEN = HexColor("#4f7a3a")
CYAN = HexColor("#3e9bbd")
ORANGE = HexColor("#c77a23")
VIOLET = HexColor("#7a4f9a")
WALL = HexColor("#2e2e30")
WALL_INT = HexColor("#5a5a5e")
GLASS = HexColor("#7fb3cf")

MM = 72.0 / 25.4      # points par mm
A3L = (420 * MM, 297 * MM)
A4P = (210 * MM, 297 * MM)
