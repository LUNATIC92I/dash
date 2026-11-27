"""
Construction de la maquette Blender de la VILLA AURA à partir de model.py / geometry.py,
puis rendus Cycles des vues extérieures et intérieures.

Usage :
  python blender_build.py build                 -> modeles_3D/villa_aura.blend (+ .glb)
  python blender_build.py render <vue|all> [--samples N] [--res WxH]
Repère Blender : X = x (est), Y = -y (nord = +Y), Z = z.
"""
from __future__ import annotations
import math, os, sys, random, time
import bpy, bmesh
from mathutils import Vector, Euler

sys.path.insert(0, os.path.dirname(__file__))
import model as M
import geometry as G

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BLEND = os.path.join(ROOT, "modeles_3D", "villa_aura.blend")
rng = random.Random(7)

# ============================================================================ matériaux
def _bsdf(mat):
    nt = mat.node_tree
    return nt, nt.nodes.get("Principled BSDF"), nt.nodes.get("Material Output")


def new_mat(name, color=(0.8, 0.8, 0.8), rough=0.5, metal=0.0, **kw):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt, p, out = _bsdf(m)
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    for k, v in kw.items():
        if k in p.inputs:
            p.inputs[k].default_value = v
    return m


def tex_coord(nt):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    return tc.outputs["Object"]


def noise_mix(m, c1, c2, scale=8.0, detail=6.0, bump=0.05, rough=(0.5, 0.7), coord=None):
    nt, p, _ = _bsdf(m)
    co = coord or tex_coord(nt)
    n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = detail
    nt.links.new(co, n.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*c1, 1); ramp.color_ramp.elements[1].color = (*c2, 1)
    ramp.color_ramp.elements[0].position = 0.35; ramp.color_ramp.elements[1].position = 0.7
    nt.links.new(n.outputs["Fac"], ramp.inputs["Fac"]); nt.links.new(ramp.outputs["Color"], p.inputs["Base Color"])
    rr = nt.nodes.new("ShaderNodeMapRange"); rr.inputs["To Min"].default_value = rough[0]; rr.inputs["To Max"].default_value = rough[1]
    nt.links.new(n.outputs["Fac"], rr.inputs["Value"]); nt.links.new(rr.outputs["Result"], p.inputs["Roughness"])
    if bump:
        bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = bump
        nt.links.new(n.outputs["Fac"], bp.inputs["Height"]); nt.links.new(bp.outputs["Normal"], p.inputs["Normal"])
    return m


def wood(m, c1, c2, scale=3.0, axis="X", rough=0.45, bump=0.03):
    nt, p, _ = _bsdf(m)
    co = tex_coord(nt)
    mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1, 18, 1) if axis == "X" else (18, 1, 1)
    nt.links.new(co, mp.inputs["Vector"])
    w = nt.nodes.new("ShaderNodeTexWave"); w.inputs["Scale"].default_value = scale * 4; w.inputs["Distortion"].default_value = 3
    w.inputs["Detail"].default_value = 3; w.bands_direction = "X" if axis == "X" else "Y"
    nt.links.new(mp.outputs["Vector"], w.inputs["Vector"])
    n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 40
    nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])
    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "FLOAT"; mix.inputs[0].default_value = 0.3
    nt.links.new(w.outputs["Fac"], mix.inputs[2]); nt.links.new(n.outputs["Fac"], mix.inputs[3])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*c1, 1); ramp.color_ramp.elements[1].color = (*c2, 1)
    nt.links.new(mix.outputs[0], ramp.inputs["Fac"]); nt.links.new(ramp.outputs["Color"], p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = rough
    bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = bump
    nt.links.new(mix.outputs[0], bp.inputs["Height"]); nt.links.new(bp.outputs["Normal"], p.inputs["Normal"])
    return m


def tiles(m, c_tile, c_joint, size=1.2, rough=0.25, var=0.04, mortar=0.004):
    nt, p, _ = _bsdf(m)
    co = tex_coord(nt)
    br = nt.nodes.new("ShaderNodeTexBrick")
    br.inputs["Scale"].default_value = 1.0 / size
    br.inputs["Mortar Size"].default_value = mortar
    br.inputs["Brick Width"].default_value = 1.0; br.inputs["Row Height"].default_value = 0.5
    br.offset = 0.0
    c2 = tuple(max(0, c - var) for c in c_tile)
    br.inputs["Color1"].default_value = (*c_tile, 1); br.inputs["Color2"].default_value = (*c2, 1)
    br.inputs["Mortar"].default_value = (*c_joint, 1)
    nt.links.new(co, br.inputs["Vector"])
    n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 3; nt.links.new(co, n.inputs["Vector"])
    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "OVERLAY"; mix.inputs[0].default_value = 0.15
    nt.links.new(br.outputs["Color"], mix.inputs[6]); nt.links.new(n.outputs["Color"], mix.inputs[7])
    nt.links.new(mix.outputs[2], p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = rough
    bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.2; bp.invert = True
    nt.links.new(br.outputs["Fac"], bp.inputs["Height"]); nt.links.new(bp.outputs["Normal"], p.inputs["Normal"])
    return m


def glass(name, tint=(0.92, 0.96, 0.97), rough=0.0, frosted=False):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    p = nt.nodes.new("ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = (*tint, 1)
    p.inputs["Roughness"].default_value = 0.25 if frosted else rough
    p.inputs["Transmission Weight"].default_value = 1.0
    p.inputs["IOR"].default_value = 1.45
    tr = nt.nodes.new("ShaderNodeBsdfTransparent"); tr.inputs["Color"].default_value = (*tint, 1)
    lp = nt.nodes.new("ShaderNodeLightPath")
    mx = nt.nodes.new("ShaderNodeMixShader")
    mxf = nt.nodes.new("ShaderNodeMath"); mxf.operation = "MAXIMUM"
    nt.links.new(lp.outputs["Is Shadow Ray"], mxf.inputs[0]); nt.links.new(lp.outputs["Is Diffuse Ray"], mxf.inputs[1])
    nt.links.new(mxf.outputs[0], mx.inputs["Fac"])
    nt.links.new(p.outputs[0], mx.inputs[1]); nt.links.new(tr.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs["Surface"])
    return m


def emission(name, color=(1.0, 0.78, 0.52), strength=25.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    e = nt.nodes.new("ShaderNodeEmission"); e.inputs["Color"].default_value = (*color, 1); e.inputs["Strength"].default_value = strength
    nt.links.new(e.outputs[0], out.inputs["Surface"])
    return m


MATS = {}


def build_materials():
    S = lambda c: tuple((x / 255.0) ** 2.2 for x in c)   # sRGB -> linéaire
    MATS["beton_blanc"] = noise_mix(new_mat("beton_blanc"), S((236, 233, 226)), S((246, 244, 239)), scale=12, bump=0.02, rough=(0.55, 0.75))
    MATS["enduit_blanc"] = noise_mix(new_mat("enduit_blanc"), S((232, 228, 220)), S((242, 239, 233)), scale=30, bump=0.015, rough=(0.7, 0.85))
    MATS["enduit_gris"] = noise_mix(new_mat("enduit_gris"), S((176, 172, 164)), S((198, 194, 186)), scale=20, bump=0.02, rough=(0.8, 0.9))
    MATS["voisin"] = noise_mix(new_mat("voisin"), S((168, 160, 148)), S((184, 177, 165)), scale=8, bump=0.0, rough=(0.8, 0.9))
    MATS["pierre"] = tiles(new_mat("pierre"), S((214, 196, 165)), S((180, 165, 138)), size=0.6, rough=0.6, var=0.06, mortar=0.003)
    MATS["basalte"] = noise_mix(new_mat("basalte"), S((52, 52, 54)), S((78, 77, 76)), scale=25, bump=0.08, rough=(0.5, 0.7))
    MATS["beton"] = noise_mix(new_mat("beton"), S((150, 148, 143)), S((172, 170, 165)), scale=10, bump=0.05)
    MATS["beton_brut"] = noise_mix(new_mat("beton_brut"), S((140, 138, 133)), S((165, 162, 156)), scale=6, bump=0.08, rough=(0.6, 0.85))
    MATS["bois"] = wood(new_mat("bois"), S((92, 60, 38)), S((136, 96, 64)), scale=2.5, axis="Y", rough=0.5)
    MATS["bois_porte"] = wood(new_mat("bois_porte"), S((92, 55, 32)), S((138, 92, 58)), scale=2, axis="Y", rough=0.4)
    MATS["chene"] = wood(new_mat("chene"), S((96, 70, 48)), S((136, 104, 74)), scale=5, axis="X", rough=0.35)
    MATS["parquet"] = wood(new_mat("parquet"), S((112, 84, 58)), S((150, 118, 86)), scale=6, axis="X", rough=0.3)
    MATS["deck"] = wood(new_mat("deck"), S((112, 80, 56)), S((140, 104, 74)), scale=4, axis="X", rough=0.6)
    MATS["alu"] = new_mat("alu", S((120, 100, 78)), 0.32, 1.0)                  # aluminium anodisé bronze
    MATS["alu_noir"] = new_mat("alu_noir", S((32, 32, 34)), 0.35, 0.9)
    MATS["inox"] = new_mat("inox", S((200, 200, 200)), 0.2, 1.0)
    MATS["verre"] = glass("verre")
    MATS["verre_depoli"] = glass("verre_depoli", frosted=True)
    MATS["led"] = emission("led", strength=30)
    MATS["led_cool"] = emission("led_cool", (0.75, 0.88, 1.0), 20)
    MATS["pv"] = new_mat("pv", S((18, 30, 60)), 0.12, 0.3, **{"Coat Weight": 1.0})
    MATS["cvc"] = new_mat("cvc", S((214, 214, 210)), 0.4)
    MATS["terre"] = noise_mix(new_mat("terre"), S((92, 96, 66)), S((116, 112, 82)), scale=4)
    MATS["asphalte"] = noise_mix(new_mat("asphalte"), S((48, 48, 50)), S((66, 66, 68)), scale=60, bump=0.1, rough=(0.7, 0.9))
    MATS["trottoir"] = tiles(new_mat("trottoir"), S((186, 182, 172)), S((150, 146, 138)), size=0.5, rough=0.8)
    MATS["paves"] = tiles(new_mat("paves"), S((150, 142, 128)), S((90, 100, 70)), size=0.4, rough=0.75, var=0.08, mortar=0.04)
    MATS["marquage"] = new_mat("marquage", (0.85, 0.85, 0.85), 0.6)
    MATS["sol_pierre"] = tiles(new_mat("sol_pierre"), S((205, 190, 160)), S((170, 158, 132)), size=0.6, rough=0.55)
    MATS["gravier"] = noise_mix(new_mat("gravier"), S((172, 164, 150)), S((206, 200, 190)), scale=180, bump=0.3, rough=(0.8, 0.95))
    MATS["galets"] = noise_mix(new_mat("galets"), S((140, 134, 124)), S((210, 206, 198)), scale=60, bump=0.5)
    MATS["gazon"] = noise_mix(new_mat("gazon"), S((52, 92, 34)), S((84, 128, 50)), scale=120, bump=0.4, rough=(0.7, 0.9))
    MATS["eau"] = new_mat("eau", S((40, 80, 100)), 0.02, 0.0, **{"Transmission Weight": 0.6, "IOR": 1.33})
    MATS["sol_porcelaine"] = tiles(new_mat("sol_porcelaine"), S((204, 194, 178)), S((176, 168, 156)), size=1.2, rough=0.12, var=0.02, mortar=0.002)
    MATS["sol_marbre"] = noise_mix(new_mat("sol_marbre"), S((236, 232, 226)), S((214, 208, 200)), scale=3, detail=12, bump=0.0, rough=(0.05, 0.15))
    MATS["dalles"] = tiles(new_mat("dalles"), S((196, 190, 178)), S((120, 116, 108)), size=0.6, rough=0.7, mortar=0.006)
    # intérieurs
    MATS["tissu_sable"] = noise_mix(new_mat("tissu_sable", **{"Sheen Weight": 0.6}), S((156, 140, 116)), S((168, 152, 128)), scale=400, bump=0.1, rough=(0.85, 0.95))
    MATS["tissu_creme"] = noise_mix(new_mat("tissu_creme", **{"Sheen Weight": 0.5}), S((206, 198, 184)), S((216, 209, 196)), scale=400, bump=0.08, rough=(0.85, 0.95))
    MATS["tissu_bleu"] = noise_mix(new_mat("tissu_bleu", **{"Sheen Weight": 0.5}), S((40, 62, 84)), S((52, 76, 100)), scale=400, bump=0.1, rough=(0.85, 0.95))
    MATS["tissu_terracotta"] = noise_mix(new_mat("tissu_terracotta", **{"Sheen Weight": 0.5}), S((168, 92, 60)), S((184, 108, 74)), scale=400, bump=0.1, rough=(0.85, 0.95))
    MATS["tissu_vert"] = noise_mix(new_mat("tissu_vert", **{"Sheen Weight": 0.5}), S((70, 92, 70)), S((84, 106, 82)), scale=400, bump=0.1, rough=(0.85, 0.95))
    MATS["tapis"] = noise_mix(new_mat("tapis"), S((176, 166, 150)), S((150, 140, 124)), scale=60, bump=0.2, rough=(0.9, 1.0))
    MATS["laque_anthracite"] = new_mat("laque_anthracite", S((44, 46, 48)), 0.35)
    MATS["laque_vert"] = new_mat("laque_vert", S((44, 66, 58)), 0.35)
    MATS["laque_blanc"] = new_mat("laque_blanc", S((236, 234, 230)), 0.3)
    MATS["laque_noire"] = new_mat("laque_noire", S((20, 20, 20)), 0.6)
    MATS["marbre"] = noise_mix(new_mat("marbre"), S((240, 238, 234)), S((196, 192, 188)), scale=2.5, detail=14, bump=0.0, rough=(0.08, 0.15))
    MATS["marbre_noir"] = noise_mix(new_mat("marbre_noir"), S((22, 22, 24)), S((60, 58, 56)), scale=2.5, detail=14, bump=0.0, rough=(0.08, 0.15))
    MATS["ceramique"] = new_mat("ceramique", S((244, 244, 242)), 0.08)
    MATS["miroir"] = new_mat("miroir", (0.9, 0.9, 0.9), 0.02, 1.0)
    MATS["ecran"] = new_mat("ecran", (0.01, 0.01, 0.012), 0.08)
    MATS["feuille"] = noise_mix(new_mat("feuille", **{"Subsurface Weight": 0.0}), S((40, 86, 32)), S((76, 124, 46)), scale=20, bump=0.1, rough=(0.4, 0.6))
    MATS["feuille2"] = noise_mix(new_mat("feuille2"), S((54, 100, 40)), S((96, 140, 60)), scale=20, bump=0.1, rough=(0.4, 0.6))
    MATS["fleur"] = new_mat("fleur", S((246, 236, 220)), 0.5)
    MATS["fleur_rouge"] = new_mat("fleur_rouge", S((200, 40, 24)), 0.5)
    MATS["bambou_tige"] = new_mat("bambou_tige", S((120, 130, 60)), 0.4)
    MATS["tronc"] = noise_mix(new_mat("tronc"), S((80, 66, 52)), S((110, 94, 76)), scale=30, bump=0.3)
    MATS["terre_pot"] = new_mat("terre_pot", S((60, 48, 38)), 0.9)
    MATS["pot"] = noise_mix(new_mat("pot"), S((120, 116, 110)), S((140, 136, 130)), scale=20, bump=0.05)
    MATS["papier"] = new_mat("papier", S((236, 226, 208)), 0.6, **{"Transmission Weight": 0.3})
    MATS["lampe"] = emission("lampe", (1.0, 0.75, 0.48), 12)
    MATS["livres"] = noise_mix(new_mat("livres"), S((120, 60, 40)), S((40, 70, 90)), scale=40, detail=1, bump=0.0, rough=(0.6, 0.8))
    MATS["art"] = noise_mix(new_mat("art"), S((190, 110, 60)), S((30, 50, 70)), scale=2, detail=3, bump=0.0, rough=(0.7, 0.8))
    MATS["vehicule"] = new_mat("vehicule", S((30, 34, 40)), 0.15, 0.6, **{"Coat Weight": 1.0})


# ============================================================================ primitives
_collections = {}


def coll(name):
    if name in _collections:
        return _collections[name]
    c = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    _collections[name] = c
    return c


def W(x, y, z=0.0):
    """plan -> blender"""
    return Vector((x, -y, z))


class MeshBatch:
    """Accumule des primitives par matériau puis crée un objet par (collection, matériau)."""
    def __init__(self):
        self.data = {}

    def bm(self, key):
        if key not in self.data:
            self.data[key] = bmesh.new()
        return self.data[key]

    def box(self, x1, y1, z1, x2, y2, z2, mat, col="villa"):
        b = self.bm((col, mat))
        X1, X2 = sorted((x1, x2)); Y1, Y2 = sorted((-y1, -y2)); Z1, Z2 = sorted((z1, z2))
        if X2 - X1 < 1e-5 or Y2 - Y1 < 1e-5 or Z2 - Z1 < 1e-5:
            return
        vs = [b.verts.new(v) for v in [(X1, Y1, Z1), (X2, Y1, Z1), (X2, Y2, Z1), (X1, Y2, Z1), (X1, Y1, Z2), (X2, Y1, Z2), (X2, Y2, Z2), (X1, Y2, Z2)]]
        for f in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]:
            b.faces.new([vs[i] for i in f])

    def cyl(self, x, y, z1, z2, r, mat, col="villa", seg=24, r2=None):
        b = self.bm((col, mat))
        ret = bmesh.ops.create_cone(b, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=z2 - z1,
                                    matrix=__import__("mathutils").Matrix.Translation((x, -y, (z1 + z2) / 2)))
        return ret

    def sphere(self, x, y, z, r, mat, col="villa", scale=(1, 1, 1), sub=2):
        sub = max(sub, 2)
        b = self.bm((col, mat))
        import mathutils
        mtx = mathutils.Matrix.Translation((x, -y, z)) @ mathutils.Matrix.Diagonal((*[r * s for s in scale], 1))
        bmesh.ops.create_icosphere(b, subdivisions=sub, radius=1.0, matrix=mtx)

    def leaves(self, cx, cy, cz, radius, n, mat="feuille", col="vegetation", size=(0.14, 0.06), squash=1.0, droop=0.0):
        """amas de feuilles : quads orientés aléatoirement, répartis dans une sphère (plus denses en surface)."""
        import mathutils
        b = self.bm((col, mat))
        for _ in range(n):
            u = rng.random() ** 0.35
            th = rng.uniform(0, 2 * math.pi); ph = math.acos(rng.uniform(-1, 1))
            dx, dy, dz = u * radius * math.sin(ph) * math.cos(th), u * radius * math.sin(ph) * math.sin(th), u * radius * math.cos(ph) * squash
            s = rng.uniform(0.7, 1.3)
            rot = mathutils.Euler((rng.uniform(-1.2, 1.2) + droop, rng.uniform(-1.2, 1.2), rng.uniform(0, 6.28))).to_matrix().to_4x4()
            mtx = mathutils.Matrix.Translation((cx + dx, -(cy + dy), cz + dz)) @ rot @ mathutils.Matrix.Diagonal((size[0] * s, size[1] * s, 1, 1))
            bmesh.ops.create_grid(b, x_segments=1, y_segments=1, size=0.5, matrix=mtx)

    def rbox(self, x1, y1, z1, x2, y2, z2, mat, col="villa", rot=0.0, cx=None, cy=None):
        """boîte tournée autour de (cx, cy) en plan (degrés)."""
        b = self.bm((col, mat))
        import mathutils
        cx = (x1 + x2) / 2 if cx is None else cx; cy = (y1 + y2) / 2 if cy is None else cy
        a = math.radians(rot)
        pts = []
        for (x, y, z) in [(x1, y1, z1), (x2, y1, z1), (x2, y2, z1), (x1, y2, z1), (x1, y1, z2), (x2, y1, z2), (x2, y2, z2), (x1, y2, z2)]:
            dx, dy = x - cx, y - cy
            rx, ry = cx + dx * math.cos(a) - dy * math.sin(a), cy + dx * math.sin(a) + dy * math.cos(a)
            pts.append(b.verts.new((rx, -ry, z)))
        for f in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]:
            b.faces.new([pts[i] for i in f])

    def flush(self, bevel_mats=("beton_blanc", "enduit_blanc", "pierre", "basalte", "bois", "chene", "laque_anthracite", "laque_vert", "laque_blanc",
                                "marbre", "marbre_noir", "tissu_sable", "tissu_creme", "tissu_bleu", "tissu_terracotta", "tissu_vert", "parquet", "bois_porte")):
        for (col, mat), b in self.data.items():
            me = bpy.data.meshes.new(f"{col}_{mat}")
            bmesh.ops.recalc_face_normals(b, faces=b.faces[:])
            b.to_mesh(me); b.free()
            me.materials.append(MATS.get(mat) or MATS["enduit_blanc"])
            ob = bpy.data.objects.new(f"{col}_{mat}", me)
            coll(col).objects.link(ob)
            for poly in me.polygons:
                poly.use_smooth = mat.startswith("tissu") or mat in ("feuille", "feuille2", "ceramique", "tronc", "fleur")
            if mat in bevel_mats:
                mod = ob.modifiers.new("bevel", "BEVEL")
                mod.width = 0.012 if not mat.startswith("tissu") else 0.04
                mod.segments = 2 if not mat.startswith("tissu") else 3
                mod.limit_method = "ANGLE"
                mod.harden_normals = False
        self.data = {}


# ============================================================================ mobilier
def furniture(mb: MeshBatch):
    for code, label, lvl, x1, y1, x2, y2, h, rot in M.FURNITURE:
        z = M.LEVELS[lvl]["ffl"] + 0.012
        if lvl == "R+1" and y1 >= 25.5:
            z = 3.712
        col = "mobilier"
        w, d = x2 - x1, y2 - y1
        cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
        if code in ("bed160", "bed180"):
            head_west = rot == 0
            hx1, hx2 = (x1, x1 + 0.08) if head_west else (x2 - 0.08, x2)
            mb.box(x1 + 0.05, y1 + 0.05, z, x2 - 0.05, y2 - 0.05, z + 0.12, "laque_anthracite", col)
            mb.box(x1 + 0.08, y1 + 0.03, z + 0.12, x2 - 0.03, y2 - 0.03, z + 0.36, "tissu_creme", col)
            mb.box(hx1, y1 - 0.25, z, hx2, y2 + 0.25, z + 1.15, "tissu_sable", col)        # tête de lit large
            dx1, dx2 = (x1 + 0.8, x2 + 0.02) if head_west else (x1 - 0.02, x2 - 0.8)
            mb.box(dx1, y1, z + 0.30, dx2, y2, z + 0.42, "tissu_bleu" if code == "bed180" else "tissu_vert", col)   # plaid
            for k in range(2):
                py1 = y1 + 0.12 + k * (d - 0.24) / 2
                px1, px2 = (x1 + 0.12, x1 + 0.55) if head_west else (x2 - 0.55, x2 - 0.12)
                mb.box(px1, py1 + 0.02, z + 0.36, px2, py1 + (d - 0.24) / 2 - 0.02, z + 0.52, "tissu_creme", col)
            # suspension
        elif code == "nightstand":
            mb.box(x1, y1, z, x2, y2, z + h, "chene", col)
            mb.cyl(cx, cy, z + h, z + h + 0.32, 0.03, "laiton" if "laiton" in MATS else "alu", col, 12)
            mb.cyl(cx, cy, z + h + 0.30, z + h + 0.52, 0.14, "lampe", col, 24, r2=0.11)
        elif code in ("wardrobe", "closet", "tall"):
            mat = "chene" if code != "tall" else "laque_vert"
            mb.box(x1, y1, z, x2, y2, z + h, mat, col)
            n = max(2, int((y2 - y1 if w < d else x2 - x1) / 0.55))
            for i in range(1, n):
                if w < d:
                    yy = y1 + (y2 - y1) * i / n
                    xx = x1 if cx > 3.5 else x2
                    mb.box(xx - 0.005, yy - 0.004, z + 0.1, xx + 0.005, yy + 0.004, z + h - 0.05, "laque_anthracite", col)
            if code == "closet":
                for k in range(5):
                    mb.box(x1 + 0.05, y1 + 0.3 + k * 0.6, z + 1.0, x2 - 0.05, y1 + 0.5 + k * 0.6, z + 1.3, "tissu_" + ["sable", "bleu", "creme", "terracotta", "vert"][k], col)
        elif code == "desk":
            mb.box(x1, y1, z + h - 0.04, x2, y2, z + h, "chene", col)
            for (lx, ly) in [(x1 + 0.03, y1 + 0.03), (x2 - 0.06, y1 + 0.03), (x1 + 0.03, y2 - 0.06), (x2 - 0.06, y2 - 0.06)]:
                mb.box(lx, ly, z, lx + 0.03, ly + 0.03, z + h - 0.04, "alu_noir", col)
            mb.box(cx - 0.18, cy - 0.12, z + h, cx + 0.18, cy + 0.12, z + h + 0.02, "ecran", col)
        elif code == "shower":
            mb.box(x1, y1, z, x2, y2, z + 0.015, "marbre", col)
            # paroi vitrée fixe
            if w > d:
                mb.box(x1 + 0.6, y2 - 0.01, z, x2, y2 + 0.01, z + 2.0, "verre", col)
            else:
                mb.box(x2 - 0.01, y1, z, x2 + 0.01, y2 - 0.5, z + 2.0, "verre", col)
            mb.cyl(cx, cy, z + 2.15, z + 2.17, 0.15, "inox", col)
            mb.box(cx - 0.01, cy - 0.01, z + 2.17, cx + 0.01, cy + 0.01, z + 2.4, "inox", col)
        elif code in ("vanity", "vanity2"):
            mb.box(x1, y1, z + 0.3, x2, y2, z + 0.8, "chene", col)
            mb.box(x1 - 0.01, y1 - 0.01, z + 0.8, x2 + 0.01, y2 + 0.01, z + 0.85, "marbre", col)
            nb = 2 if code == "vanity2" else 1
            for k in range(nb):
                by = y1 + (y2 - y1) * (k + 0.5) / nb if d > w else cy
                bx_ = cx if d > w else x1 + (x2 - x1) * (k + 0.5) / nb
                mb.box(bx_ - 0.17, by - 0.22, z + 0.85, bx_ + 0.17, by + 0.22, z + 0.97, "ceramique", col)
                wall_x = x2 + 0.03 if cx > 3.5 else x1 - 0.03
                mb.box(wall_x - 0.02 if cx > 3.5 else wall_x, by - 0.03, z + 0.97, wall_x if cx > 3.5 else wall_x + 0.02, by + 0.03, z + 1.12, "inox", col)
            # miroir rétroéclairé
            mx = x2 + 0.02 if cx > 3.5 else x1 - 0.03
            mb.box(mx - 0.01, y1 + 0.05, z + 1.05, mx + 0.01, y2 - 0.05, z + 2.05, "miroir", col)
            mb.box(mx - 0.012, y1 + 0.03, z + 1.03, mx + 0.012, y2 - 0.03, z + 1.05, "led", col)
        elif code == "wc":
            mb.box(x1 + 0.08, y1 + 0.05, z + 0.0, x2 - 0.08, y2 - 0.05, z + 0.40, "ceramique", col)
        elif code in ("washer", "dryer"):
            mb.box(x1 + 0.01, y1, z, x2 - 0.01, y2, z + h, "laque_blanc", col)
            mb.cyl(cx, y2 + 0.005, z + 0.35, z + 0.36, 0.18, "ecran", col)
        elif code == "sink":
            mb.box(x1, y1, z, x2, y2, z + h, "laque_blanc", col)
        elif code == "console":
            mb.box(x1, y1, z + h - 0.05, x2, y2, z + h, "marbre_noir", col)
            mb.box(x1 + 0.05, y1 + 0.1, z, x2 - 0.05, y1 + 0.14, z + h - 0.05, "alu", col)
            mb.box(x1 + 0.05, y2 - 0.14, z, x2 - 0.05, y2 - 0.1, z + h - 0.05, "alu", col)
            mb.sphere(cx, y1 + 0.4, z + h + 0.15, 0.15, "ceramique", col, (1, 1, 1.3))
            mb.box(x1 - 0.12, y1 + 0.2, z + 1.2, x1 - 0.1, y2 - 0.2, z + 2.4, "art", col)    # œuvre au mur
        elif code == "bench":
            mb.box(x1, y1, z, x2, y2, z + h, "beton_blanc" if "béton" in label else "chene", col)
            if "béton" not in label:
                mb.box(x1 + 0.02, y1 + 0.02, z + h, x2 - 0.02, y2 - 0.02, z + h + 0.06, "tissu_terracotta", col)
        elif code == "plant":
            plant(mb, cx, cy, z, h, col)
        elif code == "counter":
            mb.box(x1, y1, z, x2, y2, z + 0.86, "laque_anthracite", col)
            mb.box(x1 - 0.02, y1, z + 0.86, x2, y2, z + 0.9, "marbre", col)
            mb.box(x1 + 0.12, 14.6, z + 0.9, x2 - 0.12, 15.5, z + 0.905, "ecran", col)     # plaque induction
            mb.box(x1 + 0.1, 15.9, z + 0.8, x2 - 0.12, 16.6, z + 0.9, "inox", col)         # évier sous fenêtre
            mb.box(x2 - 0.06, 16.2, z + 0.9, x2 - 0.04, 16.24, z + 1.25, "inox", col)
            mb.box(x2 - 0.35, 14.5, z + 1.9, x2, 15.6, z + 2.3, "inox", col)                # hotte
            mb.box(x2 - 0.04, y1, z + 0.9, x2, y2, z + 1.05, "marbre", col)                  # crédence
        elif code == "tall":
            pass
        elif code == "island":
            mb.box(x1 + 0.08, y1 + 0.08, z, x2 - 0.08, y2 - 0.08, z + 0.86, "laque_vert", col)
            mb.box(x1, y1 - 0.25, z + 0.86, x2, y2 + 0.05, z + 0.92, "marbre", col)
            for k in range(3):
                py = y1 + 0.3 + k * 0.8
                mb.cyl(cx, py, z + 1.95, z + 2.95, 0.004, "alu_noir", col, 6)
                mb.cyl(cx, py, z + 1.75, z + 1.95, 0.12, "laiton" if "laiton" in MATS else "alu", col, 24, r2=0.05)
                mb.cyl(cx, py, z + 1.745, z + 1.75, 0.10, "lampe", col, 24)
        elif code == "stool":
            mb.cyl(cx, cy, z, z + 0.7, 0.025, "alu_noir", col, 8)
            mb.cyl(cx, cy, z + 0.7, z + 0.76, 0.18, "tissu_sable", col, 24)
        elif code == "table":
            outdoor = False
            mb.box(x1, y1, z + h - 0.05, x2, y2, z + h, "chene", col)
            mb.box(x1 + 0.3, cy - 0.05, z, x1 + 0.4, cy + 0.05, z + h - 0.05, "alu_noir", col)
            mb.box(x2 - 0.4, cy - 0.05, z, x2 - 0.3, cy + 0.05, z + h - 0.05, "alu_noir", col)
            chairs(mb, x1, y1, x2, y2, z, col, "tissu_sable")
            for k in range(2):
                px = x1 + 0.6 + k * (w - 1.2)
                mb.cyl(px, cy, z + 1.75, z + 3.0, 0.004, "alu_noir", col, 6)
                mb.sphere(px, cy, z + 1.65, 0.18, "papier", col, (1, 1, 0.7))
                mb.sphere(px, cy, z + 1.65, 0.1, "lampe", col)
        elif code == "sideboard":
            mb.box(x1, y1, z + 0.12, x2, y2, z + h, "chene", col)
            mb.box(x1 + 0.1, y1 + 0.1, z, x1 + 0.14, y2 - 0.1, z + 0.12, "alu_noir", col)
            mb.box(x2 - 0.14, y1 + 0.1, z, x2 - 0.1, y2 - 0.1, z + 0.12, "alu_noir", col)
            mb.sphere(x1 + 0.4, cy, z + h + 0.12, 0.12, "ceramique", col, (1, 1, 1.4))
        elif code == "media":
            if lvl == "RDC":
                mb.box(x1, y1, z, x2, y2, z + h, "marbre_noir", col)
                mb.box(x2, cy - 0.85, z + 1.0, x2 + 0.04, cy + 0.85, z + 1.98, "ecran", col)
                mb.box(x2, y1 + 0.1, z + 0.3, x2 + 0.35, y2 - 0.1, z + 0.6, "chene", col)
                mb.box(x2 - 0.02, y1, z + h - 0.03, x2 + 0.02, y2, z + h, "led", col)
            else:
                mb.box(x1, y1, z, x2, y2, z + h, "chene", col)
                if h > 1.5:
                    for k in range(4):
                        mb.box(x1 + 0.05, y2 - 0.02, z + 0.5 + k * 0.42, x2 - 0.05, y2 + 0.001, z + 0.52 + k * 0.42, "laque_anthracite", col)
                        mb.box(x1 + 0.1 + (k % 2) * 0.6, y1 + 0.05, z + 0.53 + k * 0.42, x1 + 0.7 + (k % 2) * 0.6, y2 - 0.03, z + 0.8 + k * 0.42, "livres", col)
                mb.box(cx - 0.7, y2 + 0.01, z + h + 0.1 if h < 1 else z + 0.9, cx + 0.7, y2 + 0.04, z + h + 0.9 if h < 1 else z + 0.9 + 0.8, "ecran", col)
        elif code in ("sofaL", "sofa", "armchair", "outdoor_sofa"):
            sofa(mb, code, x1, y1, x2, y2, z, rot, col, lvl)
        elif code == "coffee":
            mb.box(x1, y1, z + h - 0.04, x2, y2, z + h, "marbre" if lvl != "TT" else "beton_blanc", col)
            mb.box(x1 + 0.1, y1 + 0.1, z, x2 - 0.1, y2 - 0.1, z + h - 0.04, "alu_noir" if lvl != "TT" else "beton_blanc", col)
            mb.box(cx - 0.12, cy - 0.15, z + h, cx + 0.12, cy + 0.15, z + h + 0.05, "livres", col)
        elif code == "rug":
            mb.box(x1, y1, z, x2, y2, z + 0.012, "tapis", col)
        elif code == "outdoor_table":
            mb.box(x1, y1, z + 0.71, x2, y2, z + 0.75, "beton_blanc" if lvl == "TT" else "chene", col)
            mb.box(cx - 0.05, y1 + 0.2, z, cx + 0.05, y2 - 0.2, z + 0.71, "alu_noir", col)
            chairs(mb, x1, y1, x2, y2, z, col, "tissu_creme")
        elif code == "lounger":
            if rot == 90:
                mb.box(x1, y1 + 0.05, z + 0.15, x2, y2 - 0.05, z + 0.3, "deck", col)
                mb.box(x1, y1 + 0.08, z + 0.3, x2 - 0.5, y2 - 0.08, z + 0.37, "tissu_creme", col)
                mb.rbox(x2 - 0.6, y1 + 0.08, z + 0.3, x2 - 0.05, y2 - 0.08, z + 0.37, "tissu_creme", col)
            else:
                mb.box(x1 + 0.05, y1, z + 0.15, x2 - 0.05, y2, z + 0.3, "deck", col)
                mb.box(x1 + 0.08, y1 + 0.5, z + 0.3, x2 - 0.08, y2, z + 0.37, "tissu_creme", col)
                mb.box(x1 + 0.08, y1, z + 0.3, x2 - 0.08, y1 + 0.55, z + 0.75, "tissu_creme", col)
        elif code == "tub":
            mb.box(x1, y1, z, x2, y2, z + h, "ceramique", col)
            mb.box(x1 + 0.07, y1 + 0.07, z + h - 0.12, x2 - 0.07, y2 - 0.07, z + h + 0.001, "eau", col)
        elif code == "island_small":
            mb.box(x1, y1, z, x2, y2, z + h, "chene", col)
            mb.box(x1 - 0.02, y1 - 0.02, z + h, x2 + 0.02, y2 + 0.02, z + h + 0.03, "verre", col)
        elif code == "bbq":
            mb.box(x1, y1, z, x2, y2, z + h - 0.04, "basalte", col)
            mb.box(x1, y1 - 0.02, z + h - 0.04, x2, y2, z + h, "beton_blanc", col)
            mb.box(x1 + 0.6, y1 + 0.1, z + h, x1 + 1.5, y2 - 0.1, z + h + 0.25, "inox", col)
            mb.box(x1 + 2.2, y1 + 0.1, z + h - 0.06, x1 + 2.7, y2 - 0.1, z + h + 0.001, "inox", col)
        elif code == "planter":
            mb.box(x1, y1, z, x2, y2, z + h, "beton_blanc", col)
            mb.box(x1 + 0.03, y1 + 0.03, z + h - 0.06, x2 - 0.03, y2 - 0.03, z + h - 0.05, "terre_pot", col)
            n = int(max(w, d) / 0.35)
            for k in range(n):
                t = (k + 0.5) / n
                px, py = (x1 + w * t, cy) if w > d else (cx, y1 + d * t)
                mb.leaves(px, py, z + h + 0.18, 0.2, 60, rng.choice(["feuille", "feuille2"]), col, (0.14, 0.05))


def chairs(mb, x1, y1, x2, y2, z, col, fab):
    w = x2 - x1
    n = max(2, int(w / 0.65))
    for side in (-1, 1):
        for k in range(n):
            cx = x1 + w * (k + 0.5) / n
            cy = (y1 - 0.32) if side < 0 else (y2 + 0.32)
            mb.box(cx - 0.22, cy - 0.21, z + 0.42, cx + 0.22, cy + 0.21, z + 0.48, fab, col)
            by = cy - 0.21 if side < 0 else cy + 0.17
            mb.box(cx - 0.22, by, z + 0.48, cx + 0.22, by + 0.04, z + 0.88, fab, col)
            for (lx, ly) in [(-0.19, -0.18), (0.17, -0.18), (-0.19, 0.16), (0.17, 0.16)]:
                mb.box(cx + lx, cy + ly, z, cx + lx + 0.025, cy + ly + 0.025, z + 0.42, "alu_noir", col)


def sofa(mb, code, x1, y1, x2, y2, z, rot, col, lvl):
    fab = {"RDC": "tissu_sable", "R+1": "tissu_creme", "TT": "tissu_creme"}[lvl]
    frame = "alu_noir" if lvl == "TT" else "laque_anthracite"
    if code == "armchair":
        fab = "tissu_terracotta" if lvl == "RDC" else "tissu_bleu"
    d_seat = 0.9
    if code == "sofaL":
        # assise principale le long de x2 (dossier côté est), retour sur y1
        mb.box(x2 - d_seat, y1, z + 0.05, x2, y2, z + 0.42, fab, col)
        mb.box(x2 - 0.2, y1, z + 0.42, x2, y2, z + 0.82, fab, col)
        mb.box(x1, y1, z + 0.05, x2 - d_seat, y1 + d_seat, z + 0.42, fab, col)
        mb.box(x1, y1, z + 0.42, x2 - d_seat, y1 + 0.2, z + 0.82, fab, col)
        mb.box(x1, y1 + d_seat - 0.02, z + 0.05, x1 + 0.2, y1 + d_seat, z + 0.6, fab, col)
        mb.box(x2 - d_seat, y2 - 0.2, z + 0.05, x2, y2, z + 0.6, fab, col)
        for k in range(3):
            py = y1 + d_seat + 0.2 + k * 0.5
            mb.rbox(x2 - 0.42, py, z + 0.42, x2 - 0.26, py + 0.42, z + 0.78, rng.choice(["tissu_terracotta", "tissu_bleu", "tissu_creme"]), col, rot=10)
        mb.box(x2 - d_seat + 0.02, y1 + 0.02, z, x2 - 0.02, y2 - 0.02, z + 0.05, frame, col)
        return
    horiz = (x2 - x1) >= (y2 - y1) if rot in (0, 180) else False
    if rot == 90:
        horiz = False
    if horiz:
        back_y = (y2 - 0.2, y2) if rot == 0 else (y1, y1 + 0.2)
        mb.box(x1, y1, z + 0.05, x2, y2, z + 0.42, fab, col)
        mb.box(x1, back_y[0], z + 0.42, x2, back_y[1], z + 0.82, fab, col)
        mb.box(x1, y1, z + 0.05, x1 + 0.15, y2, z + 0.62, fab, col)
        mb.box(x2 - 0.15, y1, z + 0.05, x2, y2, z + 0.62, fab, col)
        mb.box(x1 + 0.02, y1 + 0.02, z, x2 - 0.02, y2 - 0.02, z + 0.05, frame, col)
    else:
        back_x = (x2 - 0.2, x2)
        mb.box(x1, y1, z + 0.05, x2, y2, z + 0.42, fab, col)
        mb.box(back_x[0], y1, z + 0.42, back_x[1], y2, z + 0.82, fab, col)
        mb.box(x1, y1, z + 0.05, x2, y1 + 0.15, z + 0.62, fab, col)
        mb.box(x1, y2 - 0.15, z + 0.05, x2, y2, z + 0.62, fab, col)
        mb.box(x1 + 0.02, y1 + 0.02, z, x2 - 0.02, y2 - 0.02, z + 0.05, frame, col)


def plant(mb, x, y, z, h, col="mobilier"):
    mb.cyl(x, y, z, z + 0.45, 0.22, "pot", col, 24, r2=0.18)
    mb.cyl(x, y, z + 0.44, z + 0.45, 0.2, "terre_pot", col, 24)
    for k in range(5):
        mb.cyl(x + rng.uniform(-0.05, 0.05), y + rng.uniform(-0.05, 0.05), z + 0.45, z + h * rng.uniform(0.55, 0.9), 0.012, "tronc", col, 6)
    mb.leaves(x, y, z + h * 0.72, 0.38, int(260 * h), "feuille2", col, (0.22, 0.09), squash=1.3)


def tree(mb, x, y, h, kind, col="vegetation"):
    if kind == "palmier":
        mb.cyl(x, y, 0.0, h, 0.14, "tronc", col, 14, r2=0.10)
        for k in range(16):
            a = k / 16 * 2 * math.pi + rng.uniform(-0.1, 0.1)
            lift = rng.uniform(0.2, 0.7)
            for s in range(16):
                t = (s + 1) / 16
                r = 0.15 + t * 2.0
                zz = h + lift * t * 1.2 - (t ** 2) * 1.6
                px, py = x + r * math.cos(a), y + r * math.sin(a)
                ln = 0.55 * math.sin(math.pi * min(1, t + 0.1))
                for side in (-1, 1):
                    ang = math.degrees(a) + side * 65
                    mb.rbox(px, py - 0.015, zz - 0.08 * t, px + ln, py + 0.015, zz - 0.08 * t + 0.006, "feuille2", col, rot=ang, cx=px, cy=py)
    elif kind == "bambou":
        for k in range(9):
            bx, by = x + rng.uniform(-0.3, 0.3), y + rng.uniform(-0.8, 0.8)
            hh = h * rng.uniform(0.8, 1.15)
            mb.cyl(bx, by, 0.0, hh, 0.022, "bambou_tige", col, 6)
            mb.leaves(bx, by, hh * 0.78, 0.45, 140, "feuille", col, (0.16, 0.025), squash=1.6, droop=0.6)
    elif kind == "bananier":
        mb.cyl(x, y, 0.0, h * 0.6, 0.1, "feuille2", col, 10)
        for k in range(9):
            a = k / 9 * 2 * math.pi + rng.uniform(-0.2, 0.2)
            for sgm in range(6):
                t = sgm / 6
                r = 0.15 + t * 1.2
                zz = h * 0.6 + 0.6 * t - 0.5 * t * t
                mb.rbox(x + r * math.cos(a) - 0.11, y + r * math.sin(a) - 0.2, zz, x + r * math.cos(a) + 0.11, y + r * math.sin(a) + 0.2, zz + 0.006,
                        "feuille2", col, rot=math.degrees(a) + 90)
    else:  # frangipanier / flamboyant : tronc + branches + houppier en amas de feuilles
        spread = 1.7 if kind == "flamboyant" else 1.05
        mb.cyl(x, y, 0.0, h * 0.5, 0.12, "tronc", col, 10, r2=0.08)
        for k in range(5 if kind == "flamboyant" else 4):
            a = k / 5 * 2 * math.pi + rng.uniform(-0.3, 0.3)
            ex, ey = x + spread * 0.55 * math.cos(a), y + spread * 0.55 * math.sin(a)
            mb.cyl((x + ex) / 2, (y + ey) / 2, h * 0.45, h * 0.75, 0.05, "tronc", col, 6)
            mb.leaves(ex, ey, h * 0.78, spread * 0.55, 380 if kind == "flamboyant" else 220, rng.choice(["feuille", "feuille2"]), col,
                      (0.16, 0.07) if kind == "flamboyant" else (0.26, 0.09), squash=0.6)
        mb.leaves(x, y, h * 0.85, spread * 0.6, 300, "feuille", col, (0.16, 0.07), squash=0.6)
        if kind == "frangipanier":
            for _ in range(40):
                a = rng.uniform(0, 2 * math.pi); r = rng.uniform(0, spread)
                mb.sphere(x + r * math.cos(a), y + r * math.sin(a), h * 0.8 + rng.uniform(0, h * 0.2), 0.045, "fleur", col)
        if kind == "flamboyant":
            for _ in range(5):
                a = rng.uniform(0, 2 * math.pi); r = rng.uniform(0.3, spread)
                mb.leaves(x + r * math.cos(a), y + r * math.sin(a), h * 0.92, 0.35, 60, "fleur_rouge", col, (0.08, 0.06), squash=0.5)


def vegetation(mb):
    for (x, y, h, kind) in M.EXTERIOR["trees"]:
        tree(mb, x, y, h, kind)
    # massifs bas le long de la limite est (bacs plantés)
    for yy in [5.0 + 0.9 * k for k in range(22)]:
        mb.leaves(8.55, yy + 0.45, 0.75, 0.42, 160, rng.choice(["feuille", "feuille2"]), "vegetation", (0.16, 0.07), squash=0.9)
    for yy in [28.1 + 0.6 * k for k in range(3)]:
        mb.leaves(0.4, yy, 0.7, 0.35, 120, "feuille2", "vegetation", (0.2, 0.08))
    # mur végétal du patio (sur le mur mitoyen)
    for zz in [0.4 + 0.45 * k for k in range(14)]:
        for yy in [17.9 + 0.45 * k for k in range(6)]:
            mb.leaves(0.3, yy, zz, 0.28, 70, rng.choice(["feuille", "feuille2"]), "vegetation", (0.13, 0.08), squash=1.0)
    # jardinière devant la chambre d'amis
    for xx in [0.5 + 0.45 * k for k in range(7)]:
        mb.leaves(xx, 5.2, 0.45, 0.25, 70, "feuille2", "vegetation", (0.14, 0.06))


def car(mb, x1, y1, x2, y2):
    """véhicule stylisé (volume simplifié)"""
    cx = (x1 + x2) / 2
    mb.box(x1 + 0.05, y1, 0.32, x2 - 0.05, y2, 0.85, "vehicule", "contexte")
    mb.box(x1 + 0.12, y1 + 1.2, 0.85, x2 - 0.12, y2 - 1.1, 1.35, "verre", "contexte")
    mb.box(x1 + 0.14, y1 + 1.25, 1.35, x2 - 0.14, y2 - 1.15, 1.40, "vehicule", "contexte")
    for (wx, wy) in [(x1 + 0.05, y1 + 0.75), (x2 - 0.05, y1 + 0.75), (x1 + 0.05, y2 - 0.75), (x2 - 0.05, y2 - 0.75)]:
        b = mb.bm(("contexte", "ecran"))
        import mathutils
        bmesh.ops.create_cone(b, cap_ends=True, segments=20, radius1=0.33, radius2=0.33, depth=0.22,
                              matrix=mathutils.Matrix.Translation((wx, -wy, 0.33)) @ mathutils.Matrix.Rotation(math.pi / 2, 4, "Y"))


# ============================================================================ éclairages
def area_light(name, x, y, z, size=(1, 1), power=60, color=(1.0, 0.85, 0.7), col="eclairage", rot=(0, 0, 0)):
    ld = bpy.data.lights.new(name, "AREA")
    ld.shape = "RECTANGLE"; ld.size, ld.size_y = size; ld.energy = power; ld.color = color
    ob = bpy.data.objects.new(name, ld); ob.location = W(x, y, z); ob.rotation_euler = rot
    ob.visible_camera = False
    coll(col).objects.link(ob)
    return ob


def point_light(name, x, y, z, power=30, color=(1.0, 0.8, 0.6), radius=0.05, col="eclairage"):
    ld = bpy.data.lights.new(name, "POINT"); ld.energy = power; ld.color = color; ld.shadow_soft_size = radius
    ob = bpy.data.objects.new(name, ld); ob.location = W(x, y, z)
    coll(col).objects.link(ob)
    return ob


def spot_light(name, x, y, z, power=200, color=(1.0, 0.8, 0.6), angle=40, aim=(0, 0, -1), col="eclairage"):
    ld = bpy.data.lights.new(name, "SPOT"); ld.energy = power; ld.color = color; ld.spot_size = math.radians(angle); ld.spot_blend = 0.6
    ld.shadow_soft_size = 0.05
    ob = bpy.data.objects.new(name, ld); ob.location = W(x, y, z)
    d = Vector((aim[0], -aim[1], aim[2]))
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    coll(col).objects.link(ob)
    return ob


def interior_lights():
    """Plafonniers LED encastrés (puissance raisonnable) — utilisés de nuit et en appoint le jour."""
    for r in M.ROOMS:
        if r.level not in ("RDC", "R+1") or r.category == "exterieur":
            continue
        ceil = M.LEVELS[r.level]["ffl"] + M.LEVELS[r.level]["ceiling"]
        for (x1, y1, x2, y2) in r.rects:
            a = (x2 - x1) * (y2 - y1)
            if a < 1.0:
                continue
            area_light(f"L_{r.code}", (x1 + x2) / 2, (y1 + y2) / 2, ceil - 0.02, (min(1.6, (x2 - x1) * 0.5), min(1.6, (y2 - y1) * 0.5)),
                       power=18 * a, col="eclairage_interieur")


def exterior_night_lights():
    # appliques / projecteurs de façade et de jardin
    for x in (0.6, 3.4, 6.4):
        spot_light("wash_N_%s" % x, x, 5.2, 0.05, 120, aim=(0, -0.05, 1), angle=30, col="eclairage_nuit")
    for y in (6.0, 10.0, 14.0, 18.0, 22.0):
        spot_light("wash_E_%s" % y, 7.2, y, 0.05, 90, aim=(-0.1, 0, 1), angle=35, col="eclairage_nuit")
    for (x, y, h, kind) in M.EXTERIOR["trees"]:
        spot_light(f"tree_{x}_{y}", x + 0.4, y, 0.05, 150, (1.0, 0.85, 0.65), 50, (-0.2, 0, 1), col="eclairage_nuit")
    spot_light("gate", 6.5, 0.3, 2.6, 60, aim=(0, 0.3, -1), col="eclairage_nuit")
    for x in (1.2, 3.0, 4.8):
        point_light("water_%s" % x, x, 29.4, 0.35, 15, (0.8, 0.9, 1.0), col="eclairage_nuit")
    area_light("pergola_glow", 3.5, 23.0, 9.4, (6.0, 4.0), 250, col="eclairage_nuit")
    area_light("terrace_glow", 3.5, 26.2, 3.3, (6.0, 1.2), 200, col="eclairage_nuit")
    area_light("entry_glow", 3.5, 4.8, 3.05, (6.0, 1.2), 260, col="eclairage_nuit")


# ============================================================================ scène
def setup_world(night=False, sun_az=310, sun_el=48, strength=1.0):
    s = bpy.context.scene
    w = bpy.data.worlds.get("monde") or bpy.data.worlds.new("monde")
    s.world = w
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    nt.links.new(bg.outputs[0], out.inputs[0])
    if night:
        bg.inputs["Color"].default_value = (0.006, 0.01, 0.025, 1); bg.inputs["Strength"].default_value = 1.0
    else:
        sky = nt.nodes.new("ShaderNodeTexSky"); sky.sky_type = "MULTIPLE_SCATTERING"
        sky.sun_disc = False
        sky.sun_elevation = math.radians(sun_el); sky.sun_rotation = math.radians(sun_az)
        sky.air_density = 1.0; sky.aerosol_density = 1.6
        nt.links.new(sky.outputs[0], bg.inputs["Color"]); bg.inputs["Strength"].default_value = 0.22 * strength
    # soleil
    sun = bpy.data.objects.get("Soleil")
    if sun is None:
        ld = bpy.data.lights.new("Soleil", "SUN"); sun = bpy.data.objects.new("Soleil", ld); s.collection.objects.link(sun)
    sun.data.energy = 0.0 if night else 3.4 * strength
    sun.data.angle = math.radians(1.2)
    sun.data.color = (1.0, 0.95, 0.88)
    az, el = math.radians(sun_az), math.radians(sun_el)
    # azimut : 0 = nord (+Y), sens horaire vers l'est (+X)
    d = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))
    sun.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    for name in ("eclairage_nuit",):
        c = bpy.data.collections.get(name)
        if c:
            c.hide_render = not night
    led = MATS.get("led")
    if led:
        led.node_tree.nodes["Emission"].inputs["Strength"].default_value = 40 if night else 3


def build_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _collections.clear()
    build_materials()
    MATS["laiton"] = new_mat("laiton", (0.75, 0.55, 0.28), 0.25, 1.0)
    mb = MeshBatch()
    for b in G.build(include_context=True, include_site=True):
        col = "contexte" if b.tag.startswith(("neighbor", "opposite", "behind", "street", "sidewalk", "ground_base")) else "villa"
        if b.tag.startswith("neighbor_e"):
            col = "voisin_est"
        if b.tag == "gate":
            col = "portail_ferme"
        mb.box(b.x1, b.y1, b.z1, b.x2, b.y2, b.z2, b.mat, col)
    for b in G.gate_open_boxes():
        mb.box(b.x1, b.y1, b.z1, b.x2, b.y2, b.z2, b.mat, "portail_ouvert")
    furniture(mb)
    vegetation(mb)
    car(mb, 0.55, 0.7, 2.65, 5.25)
    mb.flush()
    interior_lights()
    exterior_night_lights()
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.cycles.use_denoising = True
    s.cycles.denoiser = "OPENIMAGEDENOISE"
    s.cycles.max_bounces = 8; s.cycles.diffuse_bounces = 4; s.cycles.glossy_bounces = 4; s.cycles.transmission_bounces = 8
    s.cycles.transparent_max_bounces = 16
    s.cycles.caustics_reflective = False; s.cycles.caustics_refractive = False
    s.cycles.sample_clamp_indirect = 8.0
    s.cycles.use_adaptive_sampling = True
    s.cycles.adaptive_threshold = 0.02
    s.view_settings.view_transform = "AgX"
    try:
        s.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    s.render.image_settings.file_format = "JPEG"; s.render.image_settings.quality = 92
    setup_world()
    return s


# ============================================================================ caméras
# (nom, type, position plan (x, y, z), cible plan (x, y, z), focale mm, nuit, soleil (az, el), exposition, lumières intérieures)
VIEWS = {
    # ---- extérieurs
    "ext_01_facade_principale": ("ext", (4.6, -12.5, 1.65), (4.2, 10.0, 4.4), 28, False, (330, 52), 0.0, False),
    "ext_02_aerienne_45": ("ext", (24.0, -14.0, 24.0), (4.0, 14.0, 2.5), 32, False, (300, 50), 0.0, False),
    "ext_03_laterale_gauche": ("ext", (-6.5, -9.0, 9.5), (5.0, 16.0, 3.5), 24, False, (290, 45), 0.0, False),
    "ext_04_laterale_droite": ("ext", (19.5, 5.5, 7.5), (5.0, 16.5, 3.6), 24, False, (70, 50), 0.0, False),
    "ext_05_arriere": ("ext", (6.5, 41.0, 6.5), (3.6, 20.0, 4.6), 30, False, (160, 50), 0.1, False),
    "ext_06_nocturne": ("ext", (6.4, -12.0, 1.6), (4.0, 10.0, 4.4), 30, True, (330, 52), 0.0, True),
    "ext_07_portail_parking": ("ext", (8.0, -5.5, 1.6), (2.5, 3.0, 1.6), 26, False, (320, 50), 0.0, False),
    "ext_08_terrasse_jardin": ("ext", (5.3, 29.55, 1.6), (2.6, 22.5, 2.6), 20, False, (200, 55), 0.15, True),
    "ext_09_toiture_terrasse": ("ext", (12.0, 34.0, 15.0), (3.5, 17.0, 7.5), 28, False, (250, 50), 0.1, False),
    # ---- intérieurs
    "int_01_salon": ("int", (6.4, 20.6, 1.45), (1.0, 23.6, 1.2), 18, False, (200, 60), 0.0, True),
    "int_02_salle_a_manger": ("int", (5.9, 24.6, 1.5), (3.4, 17.6, 1.0), 18, False, (200, 60), 0.0, True),
    "int_03_cuisine": ("int", (6.4, 18.65, 1.6), (3.4, 14.6, 1.0), 17, False, (200, 60), 0.0, True),
    "int_04_suite_parentale": ("int", (6.4, 25.0, 5.2), (0.8, 21.4, 4.6), 18, False, (200, 60), 0.0, True),
    "int_05_dressing": ("int", (3.62, 17.6, 5.25), (3.62, 13.9, 4.9), 15, False, (200, 60), 0.0, True),
    "int_06_sdb_parentale": ("int", (5.6, 18.25, 5.3), (5.4, 14.0, 4.8), 15, False, (200, 60), 0.0, True),
    "int_07_chambre_2": ("int", (2.9, 8.85, 5.2), (0.8, 5.0, 4.7), 16, False, (330, 60), 0.0, True),
    "int_08_escalier": ("int", (2.05, 12.75, 1.55), (2.05, 17.4, 2.3), 16, False, (200, 70), 0.0, True),
    "int_09_hall": ("int", (5.2, 13.5, 1.6), (4.8, 5.8, 1.6), 18, False, (330, 55), 0.0, True),
    "int_10_salon_familial": ("int", (6.45, 13.6, 5.2), (3.0, 9.6, 4.8), 17, False, (330, 60), 0.0, True),
    "int_11_terrasse": ("ext", (6.6, 27.6, 1.6), (1.0, 22.5, 1.6), 18, False, (210, 55), 0.15, True),
    "int_12_rooftop": ("ext", (6.4, 12.9, 8.75), (1.5, 24.0, 7.8), 18, False, (250, 50), 0.15, False),
}


GATE_OPEN = {"ext_01_facade_principale", "ext_02_aerienne_45", "ext_06_nocturne", "ext_03_laterale_gauche"}


def set_camera(name):
    kind, pos, tgt, lens, night, (az, el), expo, lights = VIEWS[name]
    s = bpy.context.scene
    cam = bpy.data.objects.get("Camera")
    if cam is None:
        cd = bpy.data.cameras.new("Camera"); cam = bpy.data.objects.new("Camera", cd); s.collection.objects.link(cam)
    s.camera = cam
    cam.data.lens = lens; cam.data.sensor_width = 36; cam.data.clip_start = 0.05; cam.data.clip_end = 400
    p, t = W(*pos), W(*tgt)
    cam.location = p
    d = t - p
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    # corriger les fuyantes verticales (shift) pour les vues frontales à hauteur d'homme
    cam.data.shift_y = 0.0
    if kind == "ext" and abs(pos[2] - tgt[2]) < 4 and pos[2] < 3:
        flat = Vector((d.x, d.y, 0.0))
        cam.rotation_euler = flat.to_track_quat("-Z", "Y").to_euler()
        dist = flat.length
        cam.data.shift_y = (tgt[2] - pos[2]) / dist * lens / 36.0
    if kind == "int":
        flat = Vector((d.x, d.y, 0.0))
        cam.rotation_euler = flat.to_track_quat("-Z", "Y").to_euler()
        cam.data.shift_y = (tgt[2] - pos[2]) / max(flat.length, 0.1) * lens / 36.0 * 0.5
    setup_world(night=night, sun_az=az, sun_el=el)
    s.view_settings.exposure = expo - (0.35 if kind == 'int' else 0.0)
    c = bpy.data.collections.get("voisin_est")
    if c:
        c.hide_render = name in ("ext_04_laterale_droite",)
    gate_open = name in GATE_OPEN
    for cname, hide in (("portail_ouvert", not gate_open), ("portail_ferme", gate_open)):
        c = bpy.data.collections.get(cname)
        if c:
            c.hide_render = hide
    c = bpy.data.collections.get("eclairage_interieur")
    if c:
        c.hide_render = not lights
        for ob in c.objects:
            ob.data.energy = ob.data.energy  # inchangé
    return kind


def render(name, samples=None, res=(1920, 1200)):
    kind = set_camera(name)
    s = bpy.context.scene
    s.cycles.samples = samples or (64 if kind == "ext" else 96)
    s.render.resolution_x, s.render.resolution_y = res
    s.render.resolution_percentage = 100
    folder = "rendus_exterieurs" if name.startswith("ext") else "rendus_interieurs"
    s.render.filepath = os.path.join(ROOT, folder, name + ".jpg")
    t = time.time()
    bpy.ops.render.render(write_still=True)
    print(f"[render] {name} {res[0]}x{res[1]} {s.cycles.samples} spp — {time.time() - t:.0f}s", flush=True)


if __name__ == "__main__":
    args = sys.argv[1:]
    cmd = args[0] if args else "build"
    samples = None; res = (1920, 1200)
    if "--samples" in args:
        samples = int(args[args.index("--samples") + 1])
    if "--res" in args:
        res = tuple(int(v) for v in args[args.index("--res") + 1].split("x"))
    build_scene()
    if cmd == "build":
        os.makedirs(os.path.dirname(BLEND), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
        try:
            bpy.ops.export_scene.gltf(filepath=os.path.join(ROOT, "modeles_3D", "villa_aura.glb"), export_format="GLB", use_selection=False, export_lights=False)
        except Exception as e:
            print("glTF export skipped:", e)
        print("saved", BLEND)
    elif cmd == "render":
        names = list(VIEWS) if args[1] == "all" else args[1].split(",")
        for n in names:
            render(n, samples, res)
