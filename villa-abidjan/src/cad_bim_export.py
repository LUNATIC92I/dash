"""
Exports CAO / BIM depuis le modèle paramétrique :
  - plans_2D/DXF/VILLA_AURA_<niveau>.dxf  (calques : murs, vitrages, ouvertures, pièces, mobilier, limites, cotes)
  - modeles_3D/VILLA_AURA.ifc             (IFC4 : site, bâtiment, niveaux, murs, dalles, portes, fenêtres, espaces)
Les fichiers DXF s'ouvrent dans AutoCAD, BricsCAD, LibreCAD, FreeCAD ; l'IFC dans FreeCAD/BIM, Revit, ArchiCAD, BIMvision.
Repère DXF : X = est, Y = nord (Y = -y du modèle), unités mètres.
"""
from __future__ import annotations
import os, math
import ezdxf
from ezdxf.enums import TextEntityAlignment
import model as M
import geometry as G

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CUT = {"RDC": 1.5, "R+1": 4.9, "TT": 8.0}


def P(x, y):
    return (x, -y)


def rect(msp, x1, y1, x2, y2, layer, closed=True):
    msp.add_lwpolyline([P(x1, y1), P(x2, y1), P(x2, y2), P(x1, y2)], close=closed, dxfattribs={"layer": layer})


def export_dxf():
    out = os.path.join(ROOT, "plans_2D", "DXF")
    os.makedirs(out, exist_ok=True)
    files = []
    for lvl in ("RDC", "R+1", "TT"):
        doc = ezdxf.new("R2018", setup=True)
        doc.units = ezdxf.units.M
        for name, color in [("A-LIMITE", 1), ("A-MURS", 7), ("A-MURS-HACH", 8), ("A-VITRAGE", 4), ("A-OUVERTURES", 3), ("A-PIECES", 2), ("A-MOBILIER", 9),
                            ("A-ESCALIER", 6), ("A-COTES", 5), ("A-EXTERIEUR", 3)]:
            doc.layers.add(name, color=color)
        msp = doc.modelspace()
        rect(msp, 0, 0, M.SITE["width"], M.SITE["depth"], "A-LIMITE")
        cut = CUT[lvl]
        for w in M.WALLS:
            if w.level != lvl and not (lvl == "TT" and w.kind == "parapet"):
                continue
            if w.kind == "glass":
                rect(msp, w.x1, w.y1, w.x2, w.y2, "A-VITRAGE"); continue
            for b in M.split_wall(w):
                if b[4] <= cut <= b[5] or w.kind == "parapet":
                    rect(msp, b[0], b[1], b[2], b[3], "A-MURS")
                    h = msp.add_hatch(color=8, dxfattribs={"layer": "A-MURS-HACH"})
                    h.paths.add_polyline_path([P(b[0], b[1]), P(b[2], b[1]), P(b[2], b[3]), P(b[0], b[3])], is_closed=True)
        for o in M.openings_on(lvl):
            rect(msp, o.x1, o.y1, o.x2, o.y2, "A-OUVERTURES")
            cx, cy = (o.x1 + o.x2) / 2, (o.y1 + o.y2) / 2
            msp.add_text(o.code, height=0.12, dxfattribs={"layer": "A-OUVERTURES"}).set_placement(P(cx, cy), align=TextEntityAlignment.MIDDLE_CENTER)
            if o.kind == "door":
                ax = o.axis; w = o.width
                hinge = (o.x1 if o.hinge == "a" else o.x2, (o.y2 if o.swing > 0 else o.y1)) if ax == "x" else ((o.x2 if o.swing > 0 else o.x1), o.y1 if o.hinge == "a" else o.y2)
                if ax == "x":
                    tip = (hinge[0], hinge[1] + o.swing * w)
                else:
                    tip = (hinge[0] + o.swing * w, hinge[1])
                msp.add_line(P(*hinge), P(*tip), dxfattribs={"layer": "A-OUVERTURES"})
        for r in M.rooms_on(lvl):
            for q in r.rects:
                rect(msp, *q, "A-PIECES")
            b = max(r.rects, key=lambda q: (q[2] - q[0]) * (q[3] - q[1]))
            cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
            msp.add_text(r.name, height=0.16, dxfattribs={"layer": "A-PIECES"}).set_placement(P(cx, cy + 0.1), align=TextEntityAlignment.MIDDLE_CENTER)
            msp.add_text(f"{r.area:.2f} m²", height=0.12, dxfattribs={"layer": "A-PIECES"}).set_placement(P(cx, cy + 0.35), align=TextEntityAlignment.MIDDLE_CENTER)
        for f in M.FURNITURE:
            if f[2] == lvl:
                rect(msp, f[3], f[4], f[5], f[6], "A-MOBILIER")
        if lvl in ("RDC", "R+1"):
            st = M.STAIR
            for i in range(10):
                y = st["y1"] + i * st["going"]; msp.add_line(P(1.45, y), P(2.6, y), dxfattribs={"layer": "A-ESCALIER"})
                y = 16.3 - i * st["going"]; msp.add_line(P(0.2, y), P(1.3, y), dxfattribs={"layer": "A-ESCALIER"})
        if lvl == "RDC":
            ex = M.EXTERIOR
            rect(msp, *ex["parking"], "A-EXTERIEUR"); rect(msp, *ex["terrace"], "A-EXTERIEUR"); rect(msp, *ex["garden"], "A-EXTERIEUR")
            for (x, y, h, k) in ex["trees"]:
                msp.add_circle(P(x, y), 1.0 if k != "bambou" else 0.4, dxfattribs={"layer": "A-EXTERIEUR"})
        # cotes globales
        dim = msp.add_linear_dim(base=(0, 0.8), p1=(0, 0), p2=(M.SITE["width"], 0), dimstyle="EZDXF", dxfattribs={"layer": "A-COTES"})
        dim.render()
        dim = msp.add_linear_dim(base=(-0.8, 0), p1=(0, 0), p2=(0, -M.SITE["depth"]), angle=90, dimstyle="EZDXF", dxfattribs={"layer": "A-COTES"})
        dim.render()
        f = os.path.join(out, f"VILLA_AURA_{lvl.replace('+', 'plus')}.dxf")
        doc.saveas(f); files.append(f)
    return files


def export_ifc():
    import ifcopenshell, ifcopenshell.api, ifcopenshell.guid
    import numpy as np
    run = ifcopenshell.api.run
    f = ifcopenshell.api.run("project.create_file", version="IFC4")
    project = run("root.create_entity", f, ifc_class="IfcProject", name="VILLA AURA")
    run("unit.assign_unit", f)
    ctx = run("context.add_context", f, context_type="Model")
    body = run("context.add_context", f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=ctx)
    site = run("root.create_entity", f, ifc_class="IfcSite", name="Parcelle 9 x 30 m — Abidjan")
    bld = run("root.create_entity", f, ifc_class="IfcBuilding", name="Villa AURA")
    run("aggregate.assign_object", f, relating_object=project, products=[site])
    run("aggregate.assign_object", f, relating_object=site, products=[bld])
    storeys = {}
    for lvl, z in (("RDC", 0.30), ("R+1", 3.70), ("TT", 7.10)):
        stv = run("root.create_entity", f, ifc_class="IfcBuildingStorey", name=M.LEVELS[lvl]["label"])
        stv.Elevation = z
        run("aggregate.assign_object", f, relating_object=bld, products=[stv])
        storeys[lvl] = stv

    def place(el, x, y, z):
        m = np.eye(4); m[0, 3], m[1, 3], m[2, 3] = x, -y, z
        run("geometry.edit_object_placement", f, product=el, matrix=m)

    def box_rep(dx, dy, dz):
        # profil rectangulaire extrudé, origine au coin (x1, -y2)
        return run("geometry.add_wall_representation", f, context=body, length=dx, height=dz, thickness=dy)

    def add_box(ifc_class, name, storey, x1, y1, z1, x2, y2, z2, predefined=None):
        el = run("root.create_entity", f, ifc_class=ifc_class, name=name, predefined_type=predefined)
        rep = box_rep(x2 - x1, y2 - y1, z2 - z1)
        run("geometry.assign_representation", f, product=el, representation=rep)
        place(el, x1, y2, z1)
        run("spatial.assign_container", f, relating_structure=storey, products=[el])
        return el

    n = 0
    for w in M.WALLS:
        stv = storeys[w.level]
        if w.kind == "glass":
            add_box("IfcCurtainWall", f"Paroi vitrée {w.level}", stv, w.x1, w.y1, w.z1, w.x2, w.y2, w.z2); n += 1
            continue
        for b in M.split_wall(w):
            el = add_box("IfcWall", f"Mur {w.kind} {w.level}", stv, b[0], b[1], b[4], b[2], b[3], b[5]); n += 1
            pset = run("pset.add_pset", f, product=el, name="Pset_WallCommon")
            run("pset.edit_pset", f, pset=pset, properties={"IsExternal": w.kind in ("ext", "party", "parapet"), "LoadBearing": w.kind in ("ext", "party")})
    for name, rects, z1, z2, mat in M.SLABS:
        lvl = "RDC" if z2 <= 0.5 else "R+1" if z2 <= 4 else "TT"
        for (x1, y1, x2, y2) in rects:
            add_box("IfcSlab", name, storeys[lvl], x1, y1, z1, x2, y2, z2, "FLOOR" if "Toiture" not in name else "ROOF"); n += 1
    for o in M.OPENINGS:
        zs, zh = M.opening_abs(o)
        cls = "IfcDoor" if o.code.startswith("P") else "IfcWindow"
        el = add_box(cls, f"{o.code} — {o.label}", storeys[o.level], o.x1, o.y1, zs, o.x2, o.y2, zh)
        if cls == "IfcDoor":
            el.OverallWidth, el.OverallHeight = o.width, o.height
        else:
            el.OverallWidth, el.OverallHeight = o.width, o.height
        n += 1
    for r in M.ROOMS:
        ffl = M.LEVELS[r.level]["ffl"]
        for i, (x1, y1, x2, y2) in enumerate(r.rects):
            sp = run("root.create_entity", f, ifc_class="IfcSpace", name=r.code, predefined_type="INTERNAL" if r.category != "exterieur" else "EXTERNAL")
            sp.LongName = r.name
            rep = box_rep(x2 - x1, y2 - y1, M.LEVELS[r.level]["ceiling"])
            run("geometry.assign_representation", f, product=sp, representation=rep)
            place(sp, x1, y2, ffl)
            run("aggregate.assign_object", f, relating_object=storeys[r.level], products=[sp])
            pset = run("pset.add_pset", f, product=sp, name="Pset_SpaceCommon")
            run("pset.edit_pset", f, pset=pset, properties={"Reference": r.code, "NetPlannedArea": round((x2 - x1) * (y2 - y1), 2)})
            n += 1
    path = os.path.join(ROOT, "modeles_3D", "VILLA_AURA.ifc")
    f.write(path)
    return path, n


if __name__ == "__main__":
    print(export_dxf())
    print(export_ifc())
