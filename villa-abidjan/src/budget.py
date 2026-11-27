"""
Estimation budgétaire prévisionnelle (FCFA) — 3 scénarios — et calendrier des travaux.
Quantités : métrés automatiques depuis model.py / geometry.py.
Prix unitaires : estimations de marché Abidjan (ordre de grandeur 2025-2026), HT, fourniture + pose,
À CONFIRMER PAR CONSULTATION D'ENTREPRISES (devis). Exporte budget/VILLA_AURA_budget_previsionnel.xlsx.
"""
from __future__ import annotations
import os, math, datetime
import model as M
import geometry as G

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCEN = ["Standing moderne", "Haut standing", "Luxe premium"]
TVA = 0.18


# ============================================================================ métrés
def quantities():
    s = M.surfaces()
    q = {}
    q["parcelle"] = 270.0
    q["emprise"] = (M.GF["x2"] - M.GF["x1"]) * (M.GF["y2"] - M.GF["y1"])
    q["sdp"] = s["sdp_total"]
    # dalles (hors dallage) depuis le modèle
    slab_area = 0.0
    for name, rects, z1, z2, mat in M.SLABS:
        if name == "Dallage RDC":
            continue
        slab_area += sum((r[2] - r[0]) * (r[3] - r[1]) for r in rects)
    q["dalles"] = round(slab_area, 1)
    # maçonnerie : surfaces de murs (hors vitrages), par type
    ext = intw = 0.0
    for w in M.WALLS:
        if w.kind == "glass":
            continue
        for b in M.split_wall(w):
            L = max(b[2] - b[0], b[3] - b[1]); H = b[5] - b[4]
            if w.kind in ("ext", "party", "parapet"):
                ext += L * H
            else:
                intw += L * H
    q["murs_ext"] = round(ext, 1)
    q["cloisons"] = round(intw, 1)
    # clôtures
    q["clotures_ml"] = round(29.6 + 5.3 + 4.3 + 9.0 + 2.3, 1)
    q["clotures_m2"] = round(q["clotures_ml"] * M.EXTERIOR["boundary_height"], 1)
    # menuiseries
    q["vitrage"] = round(sum(o.width * o.height for o in M.OPENINGS if o.kind in ("window", "glazed", "slider")) +
                         sum((w.x2 - w.x1 + w.y2 - w.y1 - 0.1) * (w.z2 - w.z1 - 0.3) for w in M.WALLS if w.kind == "glass" and w.level != "R+1" or (w.kind == "glass" and w.y1 > 17)), 1)
    q["portes_int"] = sum(1 for o in M.OPENINGS if o.kind == "door" and o.code not in ("P02",)) + 1
    q["placards_ml"] = round(sum(max(f[5] - f[3], f[6] - f[4]) for f in M.FURNITURE if f[0] in ("wardrobe", "closet")), 1)
    q["garde_corps_ml"] = round(6.6 + 3.0 + 21.1 + 6.6 + 2.6 + 2.4 + 2.2, 1)
    # sols par type
    floors = {}
    for r in M.ROOMS:
        if r.level in ("RDC", "R+1") or r.code in ("T01", "T02"):
            floors[r.floor] = floors.get(r.floor, 0) + r.area
    q["sol_porcelaine"] = round(floors.get("porcelaine", 0) + floors.get("béton", 0), 1)
    q["sol_parquet"] = round(floors.get("parquet", 0) + floors.get("bois", 0), 1)
    q["sol_marbre"] = round(floors.get("marbre", 0) + floors.get("pierre", 0), 1)
    wet = [r for r in M.ROOMS if r.code in ("R02", "R05", "E03", "E07", "R03")]
    q["faience"] = round(sum(2 * ((r.bbox[2] - r.bbox[0]) + (r.bbox[3] - r.bbox[1])) * 2.4 for r in wet), 1)
    q["terrasse_toit"] = round(sum(r.area for r in M.rooms_on("TT") if r.floor in ("bois composite", "dalles sur plots")), 1)
    q["etancheite"] = round(sum((r[2] - r[0]) * (r[3] - r[1]) for n, rr, *_ in M.SLABS if n in ("Toiture", "Toiture édicule", "Balcon", "Casquette sud") for r in rr), 1)
    q["pergola"] = round((M.PERGOLA["x2"] - M.PERGOLA["x1"]) * (M.PERGOLA["y2"] - M.PERGOLA["y1"]), 1)
    hab = sum(r.area for r in M.ROOMS if r.level in ("RDC", "R+1") and r.category != "exterieur")
    q["faux_plafonds"] = round(hab, 1)
    q["peinture_int"] = round(q["cloisons"] * 2 + q["murs_ext"] * 0.9 + hab * 1.0 - q["faience"], 1)
    q["peinture_ext"] = round(q["murs_ext"] * 0.8 + 60, 1)
    q["parement_pierre"] = 32.0
    q["bardage_bois"] = 26.0
    ex = M.EXTERIOR
    q["paves"] = round((ex["parking"][2] - ex["parking"][0]) * (ex["parking"][3] - ex["parking"][1]) + 13.0, 1)
    q["deck_rdc"] = round((ex["terrace"][2] - ex["terrace"][0]) * (ex["terrace"][3] - ex["terrace"][1]), 1)
    q["jardin"] = round(s["espaces_libres"] - q["paves"] - q["deck_rdc"], 1)
    q["pv_kwc"] = M.PV_FIELD["panels"][0] * M.PV_FIELD["panels"][1] // 2 * M.PV_FIELD["wp"] / 1000
    q["fouilles"] = round(q["emprise"] * 0.55, 0)
    q["beton_fond"] = round(q["emprise"] * 0.20, 0)
    q["beton_struct"] = round(q["sdp"] * 0.13, 0)
    return q


# ============================================================================ bordereau (lot, désignation, unité, clé quantité / valeur, PU std, PU HS, PU luxe, note)
def lines(q):
    L = []
    def a(lot, des, unit, qty, p1, p2, p3, note=""):
        L.append(dict(lot=lot, des=des, unit=unit, qty=qty, pu=(p1, p2, p3), note=note))
    # 02 terrassement
    a("Terrassement", "Installation de chantier, clôture provisoire, branchements provisoires", "ft", 1, 1_500_000, 2_000_000, 2_800_000)
    a("Terrassement", "Décapage, nettoyage, implantation par géomètre", "m²", q["parcelle"], 1_500, 2_000, 2_500)
    a("Terrassement", "Fouilles en rigoles et en puits, évacuation des déblais", "m³", q["fouilles"], 6_500, 7_500, 8_500, "selon rapport géotechnique")
    a("Terrassement", "Remblai compacté + hérisson + film polyane sous dallage", "m²", q["emprise"], 6_500, 7_500, 9_000)
    # 03 fondations
    a("Fondations", "Béton de propreté dosé 150 kg/m³", "m²", q["emprise"] * 0.55, 6_000, 6_500, 7_000)
    a("Fondations", "Béton armé fondations (semelles, longrines, amorces) — acier + coffrage compris", "m³", q["beton_fond"], 230_000, 250_000, 275_000, "ratio à confirmer par BET")
    a("Fondations", "Soubassement maçonné agglos pleins + chape d'arase étanche", "m²", 62, 18_000, 20_000, 23_000)
    a("Fondations", "Dallage RDC béton armé 12 cm (treillis soudé)", "m²", q["emprise"], 22_000, 25_000, 28_000)
    a("Fondations", "Traitement anti-termites du sol", "m²", q["emprise"], 2_500, 3_000, 3_500)
    # 04 gros œuvre / structure
    a("Gros œuvre", "Béton armé poteaux, poutres, chaînages, linteaux (porte-à-faux compris)", "m³", q["beton_struct"], 245_000, 265_000, 295_000, "ratio à confirmer par BET")
    a("Gros œuvre", "Dalles pleines BA (étage, toiture, balcon, édicule) — coffrage, étaiement, acier", "m²", q["dalles"], 38_000, 42_000, 48_000)
    a("Gros œuvre", "Escalier béton armé en U (3 volées + paliers) et mur noyau", "ft", 1, 2_800_000, 3_600_000, 4_800_000)
    a("Gros œuvre", "Cadre monumental de façade en béton architectural (coffrage soigné)", "ft", 1, 2_500_000, 4_500_000, 7_500_000)
    # 05 élévation
    a("Élévation", "Murs extérieurs et mitoyen en agglos creux 20 cm (y compris acrotères)", "m²", q["murs_ext"], 9_500, 10_500, 12_000)
    a("Élévation", "Cloisons en agglos 10 cm (ou carreaux de plâtre pour le luxe)", "m²", q["cloisons"], 7_500, 8_500, 11_000)
    # 06 toiture & étanchéité
    a("Toiture et étanchéité", "Forme de pente, isolation thermique, étanchéité multicouche SBS + relevés", "m²", q["etancheite"], 28_000, 38_000, 55_000)
    a("Toiture et étanchéité", "Protection circulable : dalles sur plots / lames composite (toit-terrasse)", "m²", q["terrasse_toit"], 25_000, 45_000, 75_000)
    a("Toiture et étanchéité", "Pergola aluminium (fixe en standing, bioclimatique motorisée sinon)", "m²", q["pergola"], 110_000, 220_000, 350_000)
    a("Toiture et étanchéité", "Évacuations EP (avaloirs, trop-pleins, descentes Ø100)", "ft", 1, 900_000, 1_200_000, 1_600_000)
    # 07 électricité
    a("Électricité", "Installation courants forts + faibles (tableaux, câblage, Cat. 6A)", "m² SDP", q["sdp"], 18_000, 28_000, 40_000)
    a("Électricité", "Appareillage et luminaires (spots LED, suspensions, rubans, extérieurs)", "ft", 1, 3_000_000, 7_000_000, 15_000_000)
    a("Électricité", "Branchement CIE triphasé + compteur + mise à la terre + parafoudre", "ft", 1, 1_200_000, 1_300_000, 1_500_000)
    # 08 plomberie
    a("Plomberie", "Réseaux EF / ECS / EU / EV, gaines techniques, raccordement SODECI", "ft", 1, 4_500_000, 6_000_000, 8_000_000)
    a("Plomberie", "Citerne enterrée 10 m³ + surpresseur + filtration", "ft", 1, 2_500_000, 3_000_000, 3_800_000)
    a("Plomberie", "Assainissement : regards, collecteurs, raccordement (ou fosse + épandage)", "ft", 1, 1_800_000, 2_200_000, 2_800_000)
    a("Plomberie", "Production d'eau chaude (électrique / thermodynamique 270 L)", "ft", 1, 600_000, 1_800_000, 2_500_000)
    # 09 menuiseries
    a("Menuiseries", "Menuiseries extérieures aluminium + vitrages (coulissants, fixes, mur-rideau)", "m²", q["vitrage"], 85_000, 140_000, 220_000)
    a("Menuiseries", "Porte d'entrée pivotante 1,20 × 3,00 bois massif / alu", "u", 1, 1_200_000, 2_500_000, 4_500_000)
    a("Menuiseries", "Portes intérieures bloc-portes (h 2,40 en HS/luxe)", "u", q["portes_int"], 150_000, 280_000, 450_000)
    a("Menuiseries", "Placards, dressing et rangements intégrés", "ml", q["placards_ml"] + 6, 180_000, 300_000, 450_000)
    a("Menuiseries", "Garde-corps vitrés feuilletés (balcon, toit, escalier, patio)", "ml", q["garde_corps_ml"], 90_000, 150_000, 220_000)
    a("Menuiseries", "Brise-soleil : ailettes alu façade nord, casquettes est, claustra et volets bois", "ft", 1, 2_000_000, 4_500_000, 8_000_000)
    # 10 carrelage & revêtements
    a("Revêtements", "Sols en grès cérame (60×60 standing ; 120×120 rectifié HS/luxe)", "m²", q["sol_porcelaine"], 14_000, 25_000, 45_000)
    a("Revêtements", "Parquet (stratifié / contrecollé chêne / massif)", "m²", q["sol_parquet"], 18_000, 32_000, 55_000)
    a("Revêtements", "Marbre / pierre naturelle (hall, salles de bain)", "m²", q["sol_marbre"], 25_000, 45_000, 85_000)
    a("Revêtements", "Faïence / pierre murale des pièces d'eau", "m²", q["faience"], 12_000, 22_000, 40_000)
    a("Revêtements", "Parement pierre en façade et bardage bois", "m²", q["parement_pierre"] + q["bardage_bois"], 25_000, 40_000, 65_000)
    a("Revêtements", "Enduits intérieurs et extérieurs (ciment / minéral)", "m²", q["murs_ext"] * 1.8 + q["cloisons"] * 2, 3_500, 4_000, 4_800)
    a("Revêtements", "Faux plafonds plaque de plâtre + lames bois (séjour, suite)", "m²", q["faux_plafonds"], 9_000, 16_000, 28_000)
    # 11 peinture
    a("Peinture", "Peinture intérieure (murs + plafonds), finition velours / mate lessivable", "m²", q["peinture_int"], 2_500, 3_500, 5_000)
    a("Peinture", "Revêtement de façade (peinture siloxane / enduit minéral teinté)", "m²", q["peinture_ext"], 4_500, 6_500, 9_000)
    # 12 cuisine
    a("Cuisine", "Cuisine équipée avec îlot (meubles, plan, électroménager)", "ft", 1, 3_500_000, 8_000_000, 18_000_000)
    # 13 sanitaires
    a("Sanitaires", "Appareils sanitaires et robinetterie (4 WC, 6 vasques, 3 douches, 1 baignoire)", "ft", 1, 3_000_000, 6_500_000, 14_000_000)
    # 14 climatisation
    a("Climatisation", "Climatisation inverter 8 unités (splits / multi-split / VRV)", "ft", 1, 4_000_000, 7_500_000, 14_000_000)
    a("Climatisation", "VMC hygroréglable + brasseurs d'air + verrière motorisée", "ft", 1, 900_000, 1_800_000, 3_000_000)
    # 15 domotique & énergie
    a("Domotique et énergie", "Domotique (éclairage, CVC, scènes) + supervision énergétique", "ft", 1, 1_200_000, 4_000_000, 9_000_000)
    a("Domotique et énergie", "Sécurité : alarme, caméras IP, contrôle d'accès, visiophone", "ft", 1, 1_300_000, 2_500_000, 5_000_000)
    a("Domotique et énergie", "Réseau informatique (baie, switch PoE, Wi-Fi 6 maillé)", "ft", 1, 500_000, 1_200_000, 2_500_000)
    a("Domotique et énergie", "Photovoltaïque (3 / 4,5 / 4,5 kWc) + onduleur hybride", "ft", 1, 3_200_000, 5_200_000, 6_500_000)
    a("Domotique et énergie", "Batteries lithium (option : 0 / 5 / 15 kWh)", "ft", 1, 0, 3_000_000, 8_500_000)
    # 16 aménagements extérieurs
    a("Aménagement extérieur", "Clôtures maçonnées enduites h 2,50 m", "ml", q["clotures_ml"], 45_000, 60_000, 85_000)
    a("Aménagement extérieur", "Portail coulissant télescopique motorisé + portillon + piliers", "ft", 1, 2_000_000, 3_500_000, 6_000_000)
    a("Aménagement extérieur", "Pavés drainants parking et allées", "m²", q["paves"], 12_000, 18_000, 28_000)
    a("Aménagement extérieur", "Terrasse bois / composite RDC sur lambourdes", "m²", q["deck_rdc"], 30_000, 55_000, 85_000)
    a("Aménagement extérieur", "Jardin paysager, plantations, arrosage automatique", "ft", 1, 1_000_000, 2_500_000, 5_000_000)
    a("Aménagement extérieur", "Lame d'eau / bassin d'agrément", "ft", 1, 0, 1_500_000, 3_500_000)
    a("Aménagement extérieur", "Éclairage extérieur et de façade (projecteurs, bandeaux LED)", "ft", 1, 600_000, 1_500_000, 3_000_000)
    # 17 mobilier
    a("Mobilier et décoration", "Mobilier intérieur et extérieur, luminaires décoratifs, rideaux, décoration", "ft", 1, 8_000_000, 20_000_000, 45_000_000)
    return L


HONORAIRES = {  # (archi %, BET %, contrôle technique %, forfaits : géotech, topo, permis/taxes, assurance %)
    "archi": (0.06, 0.07, 0.08), "bet": (0.025, 0.03, 0.035), "ct": (0.008, 0.01, 0.01), "assurance": (0.008, 0.01, 0.012),
    "geotech": 1_500_000, "topo": 400_000, "permis": 1_800_000,
}
IMPREVUS = (0.10, 0.10, 0.08)


def compute():
    q = quantities()
    L = lines(q)
    out = {"q": q, "lines": L, "lots": {}, "travaux": [0, 0, 0]}
    for ln in L:
        tot = [ln["qty"] * p for p in ln["pu"]]
        ln["tot"] = tot
        out["lots"].setdefault(ln["lot"], [0, 0, 0])
        for i in range(3):
            out["lots"][ln["lot"]][i] += tot[i]
    mob = out["lots"]["Mobilier et décoration"]
    trav = [sum(v[i] for k, v in out["lots"].items() if k != "Mobilier et décoration") for i in range(3)]
    out["travaux"] = trav
    etudes = [trav[i] * (HONORAIRES["archi"][i] + HONORAIRES["bet"][i] + HONORAIRES["ct"][i] + HONORAIRES["assurance"][i]) +
              HONORAIRES["geotech"] + HONORAIRES["topo"] + HONORAIRES["permis"] for i in range(3)]
    out["etudes"] = etudes
    imp = [(trav[i] + etudes[i]) * IMPREVUS[i] for i in range(3)]
    out["imprevus"] = imp
    out["mobilier"] = mob
    out["total_ht"] = [trav[i] + etudes[i] + imp[i] + mob[i] for i in range(3)]
    out["total_ttc"] = [t * (1 + TVA) for t in out["total_ht"]]
    out["ratio_travaux_m2"] = [trav[i] / q["sdp"] for i in range(3)]
    out["ratio_total_m2"] = [out["total_ht"][i] / q["sdp"] for i in range(3)]
    return out


# ============================================================================ calendrier
PHASES = [
    # n, titre, durée (semaines), [(prédécesseur, décalage)], travaux, matériaux, intervenants, contrôles
    (1, "Études préliminaires et analyse du terrain", 3, [], "Programme, visite de site, analyse documentaire (ACD, cahier des charges du lotissement), faisabilité, budget-cible.", "—", "Architecte, maître d'ouvrage", "Validation du programme et de l'enveloppe financière"),
    (2, "Étude topographique et étude géotechnique", 4, [(1, -1)], "Levé topographique et bornage contradictoire ; sondages, essais pressiométriques / pénétrométriques, mission G2 AVP.", "—", "Géomètre-expert, laboratoire géotechnique (ex. LBTP)", "Rapport G2 : contrainte admissible, nappe, risques ; plan de bornage"),
    (3, "Conception architecturale et validation des plans", 8, [(1, 0)], "Esquisse, APS (ce dossier), APD, maquette 3D, choix des matériaux, validation client.", "—", "Architecte, architecte d'intérieur", "Validation APD signée, conformité aux règles d'urbanisme"),
    (4, "Études structurelles et techniques", 6, [(2, 0), (3, -2)], "Descente de charges, dimensionnement BA (Eurocodes / BAEL), notes de calcul, plans d'exécution ; études fluides, électricité, CVC, PV.", "—", "BET structure, BET fluides / électricité", "Visa des plans d'exécution, revue par contrôleur technique"),
    (5, "Démarches administratives et permis de construire", 12, [(3, 0)], "Dossier de permis de construire (MCLU / guichet unique), certificat d'urbanisme, déclaration d'ouverture de chantier, assurances.", "—", "Architecte agréé (OACI), maître d'ouvrage", "Obtention et affichage du permis ; purge des délais de recours"),
    (6, "Préparation du terrain et terrassement", 2, [(5, 0), (4, 0)], "Installation de chantier, implantation par géomètre, décapage, fouilles, évacuation des déblais.", "Engins, gravier, piquets d'implantation", "Entreprise de gros œuvre, géomètre", "PV d'implantation, contrôle du fond de fouille (G3)"),
    (7, "Fondations et soubassement", 5, [(6, 0)], "Béton de propreté, ferraillage et coulage des semelles / longrines, soubassement, réseaux enterrés, dallage RDC.", "Béton dosé 350 kg/m³, aciers HA FeE500, agglos pleins, polyane", "Gros œuvre, BET structure", "Réception des fonds de fouille et des armatures avant coulage, éprouvettes béton"),
    (8, "Élévation des murs et structure porteuse", 6, [(7, 0)], "Poteaux, murs RDC, chaînages, poutres, escalier RDC.", "Agglos 20/10, béton, aciers", "Gros œuvre", "Aplomb, alignement, contrôle des armatures"),
    (9, "Dalles et construction de l'étage", 10, [(8, 0)], "Dalle R+1 avec porte-à-faux, élévation étage, escalier, dalle de toiture, édicule.", "Béton, aciers, étais, coffrages", "Gros œuvre, BET structure", "Réception des coffrages / ferraillages, décintrement selon BET"),
    (10, "Charpente éventuelle, toiture et étanchéité", 4, [(9, 0)], "Formes de pente, isolation, étanchéité multicouche, relevés, évacuations EP, pergola (pose ultérieure).", "Membranes SBS, isolant, avaloirs", "Étancheur", "Essai de mise en eau 48 h, garantie décennale étancheur"),
    (11, "Plomberie et installations électriques", 6, [(9, -2)], "Réseaux encastrés EF / ECS / EU, gaines, saignées, tubes électriques, câblage VDI, attentes CVC.", "PER / multicouche, PVC, gaines ICTA, câbles", "Plombier, électricien, frigoriste", "Essais d'étanchéité sous pression, contrôle de continuité"),
    (12, "Menuiseries et baies vitrées", 5, [(10, 0)], "Pose des menuiseries aluminium, mur-rideau, porte pivotante (commandes passées dès la phase 4 : délais 8–12 semaines).", "Profils alu RPT, vitrages feuilletés", "Menuisier alu", "Contrôle des cotes, étanchéité à l'eau, fonctionnement"),
    (13, "Enduits, plafonds et revêtements", 8, [(11, 0), (12, -3)], "Enduits, chapes, faux plafonds, carrelage, faïence, pierre, parquet, parements extérieurs.", "Ciment, plâtre, grès cérame, marbre, parquet", "Plâtrier, carreleur, poseur", "Planéité, joints, calepinage validé"),
    (14, "Peinture et finitions intérieures", 5, [(13, -1)], "Préparation, impressions, peintures, menuiseries intérieures, placards, garde-corps.", "Peintures, portes, verre feuilleté", "Peintre, menuisier", "Réception visuelle par pièce"),
    (15, "Cuisine, sanitaires et équipements", 4, [(14, -2)], "Pose cuisine et électroménager, appareils sanitaires, robinetterie, unités de climatisation.", "Cuisine, sanitaires, splits", "Cuisiniste, plombier, frigoriste", "Mise en service, essais d'écoulement"),
    (16, "Façade, jardin, portail et aménagement extérieur", 6, [(12, 0)], "Revêtement de façade, cadre, ailettes, clôtures, portail motorisé, pavés, terrasse, jardin, lame d'eau.", "Pierre, bois, alu, végétaux", "Façadier, serrurier, paysagiste", "Conformité aspect / échantillons validés"),
    (17, "Domotique, sécurité et équipements solaires", 4, [(14, -1)], "Domotique, alarme, caméras, contrôle d'accès, Wi-Fi, PV + onduleur + batteries, programmation.", "Équipements KNX / IP, modules PV", "Intégrateur domotique, installateur PV", "Tests fonctionnels, autoconsommation, alarmes"),
    (18, "Essais techniques, réception et remise des clés", 3, [(15, 0), (16, 0), (17, 0)], "Essais globaux, OPR, levée des réserves, DOE, formation du client, remise des clés.", "—", "Maître d'œuvre, toutes entreprises, contrôleur technique", "PV de réception, DOE, garanties (parfait achèvement, biennale, décennale)"),
]


def schedule():
    start, end = {}, {}
    for n, t, d, preds, *_ in PHASES:
        st = max([end[p] + lag for p, lag in preds], default=0)
        st = max(st, 0)
        start[n], end[n] = st, st + d
    return start, end


# ============================================================================ Excel
def export_excel(path=None):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side, NamedStyle
    from openpyxl.chart import BarChart, Reference
    from openpyxl.utils import get_column_letter
    data = compute()
    q = data["q"]
    path = path or os.path.join(ROOT, "budget", "VILLA_AURA_budget_previsionnel.xlsx")
    wb = Workbook()
    dark = PatternFill("solid", fgColor="1C1C1E"); cream = PatternFill("solid", fgColor="F6F3EE"); sand = PatternFill("solid", fgColor="E9DCC6")
    white_b = Font(name="Calibri", bold=True, color="FFFFFF"); bold = Font(name="Calibri", bold=True); title = Font(name="Calibri", bold=True, size=16, color="8A6A45")
    thin = Side(style="thin", color="D8D4CC"); border = Border(bottom=thin)
    money = '#,##0 "F"'

    # ---------------- Hypothèses
    ws = wb.active; ws.title = "Hypothèses"
    ws["A1"] = "VILLA AURA — Budget prévisionnel (APS)"; ws["A1"].font = title
    ws["A2"] = "Estimation d'ordre de grandeur, marché d'Abidjan 2025-2026, montants HT en FCFA. À confirmer par consultation d'entreprises sur DCE."
    rows = [("Surface de la parcelle (m²)", q["parcelle"]), ("Emprise du bâti RDC (m²)", q["emprise"]), ("Surface de plancher totale (m²)", q["sdp"]),
            ("Surface de dalles BA (m²)", q["dalles"]), ("Murs extérieurs / mitoyen / acrotères (m²)", q["murs_ext"]), ("Cloisons (m²)", q["cloisons"]),
            ("Vitrages extérieurs (m²)", q["vitrage"]), ("Toit-terrasse aménagé (m²)", q["terrasse_toit"]), ("Puissance PV (kWc)", q["pv_kwc"]), ("TVA appliquée au total TTC", TVA)]
    ws["A4"] = "Quantités issues du modèle paramétrique"; ws["A4"].font = bold
    for i, (k, v) in enumerate(rows):
        ws.cell(row=5 + i, column=1, value=k); ws.cell(row=5 + i, column=2, value=v)
    r = 5 + len(rows) + 1
    ws.cell(row=r, column=1, value="Honoraires et frais (en % du montant des travaux)").font = bold
    for j, s in enumerate(SCEN):
        ws.cell(row=r, column=2 + j, value=s).font = bold
    hon = [("Architecte (mission complète)", "archi"), ("BET structure + fluides", "bet"), ("Contrôle technique", "ct"), ("Assurances (TRC / DO)", "assurance")]
    for i, (lab, k) in enumerate(hon):
        ws.cell(row=r + 1 + i, column=1, value=lab)
        for j in range(3):
            c = ws.cell(row=r + 1 + i, column=2 + j, value=HONORAIRES[k][j]); c.number_format = "0.0%"
    rf = r + 1 + len(hon)
    for i, (lab, k) in enumerate([("Étude géotechnique (forfait)", "geotech"), ("Levé topographique / bornage (forfait)", "topo"), ("Permis, taxes, frais administratifs (forfait)", "permis")]):
        ws.cell(row=rf + i, column=1, value=lab)
        for j in range(3):
            c = ws.cell(row=rf + i, column=2 + j, value=HONORAIRES[k]); c.number_format = money
    ri = rf + 3
    ws.cell(row=ri, column=1, value="Imprévus (% travaux + études)")
    for j in range(3):
        c = ws.cell(row=ri, column=2 + j, value=IMPREVUS[j]); c.number_format = "0%"
    HROW = {"archi": r + 1, "bet": r + 2, "ct": r + 3, "assurance": r + 4, "geotech": rf, "topo": rf + 1, "permis": rf + 2, "imprevus": ri}
    re_ = ri + 2
    ws.cell(row=re_, column=1, value="Éléments NON inclus").font = bold
    excl = ["Acquisition du terrain, frais de notaire, ACD / titre foncier", "Extension des réseaux publics hors parcelle (si inexistants)", "Révision des prix / inflation au-delà de 12 mois",
            "Frais financiers, assurance emprunteur", "Œuvres d'art, électroménager hors cuisine, équipements multimédia", "Piscine (non prévue : emprise insuffisante — variante possible en toit-terrasse avec renfort de structure)",
            "Fondations spéciales (pieux, radier) si le rapport géotechnique l'impose", "Gardiennage et frais d'exploitation"]
    for i, e in enumerate(excl):
        ws.cell(row=re_ + 1 + i, column=1, value="• " + e)
    ws.column_dimensions["A"].width = 70
    for col in "BCD":
        ws.column_dimensions[col].width = 20

    # ---------------- Détail
    wd = wb.create_sheet("Détail")
    hdr = ["Lot", "Désignation", "Unité", "Quantité", "PU " + SCEN[0], "PU " + SCEN[1], "PU " + SCEN[2], "Total " + SCEN[0], "Total " + SCEN[1], "Total " + SCEN[2], "Remarque"]
    for j, h in enumerate(hdr):
        c = wd.cell(row=1, column=j + 1, value=h); c.fill = dark; c.font = white_b; c.alignment = Alignment(wrap_text=True, vertical="center")
    wd.row_dimensions[1].height = 32
    row = 2
    lot_rows = {}
    for ln in data["lines"]:
        wd.cell(row=row, column=1, value=ln["lot"]); wd.cell(row=row, column=2, value=ln["des"]); wd.cell(row=row, column=3, value=ln["unit"])
        c = wd.cell(row=row, column=4, value=round(ln["qty"], 2)); c.number_format = "#,##0.00"
        for j in range(3):
            c = wd.cell(row=row, column=5 + j, value=ln["pu"][j]); c.number_format = money
            col = get_column_letter(5 + j)
            c = wd.cell(row=row, column=8 + j, value=f"=D{row}*{col}{row}"); c.number_format = money
        wd.cell(row=row, column=11, value=ln["note"])
        if row % 2 == 0:
            for j in range(11):
                wd.cell(row=row, column=j + 1).fill = cream
        lot_rows.setdefault(ln["lot"], []).append(row)
        row += 1
    last = row - 1
    for col, w in zip("ABCDEFGHIJK", (22, 70, 8, 11, 15, 15, 15, 17, 17, 17, 28)):
        wd.column_dimensions[col].width = w
    wd.freeze_panes = "C2"
    wd.auto_filter.ref = f"A1:K{last}"

    # ---------------- Synthèse (formules)
    sy = wb.create_sheet("Synthèse", 0)
    sy["A1"] = "VILLA AURA — Synthèse budgétaire (FCFA HT)"; sy["A1"].font = title
    sy["A2"] = f"Surface de plancher : {q['sdp']:.1f} m² · trois scénarios de finition · formules liées à l'onglet « Détail »"
    for j, h in enumerate(["Poste"] + SCEN):
        c = sy.cell(row=4, column=1 + j, value=h); c.fill = dark; c.font = white_b
    r = 5
    order = ["Terrassement", "Fondations", "Gros œuvre", "Élévation", "Toiture et étanchéité", "Électricité", "Plomberie", "Menuiseries", "Revêtements", "Peinture",
             "Cuisine", "Sanitaires", "Climatisation", "Domotique et énergie", "Aménagement extérieur"]
    first_lot = r
    for lot in order:
        sy.cell(row=r, column=1, value=lot)
        rows_ = lot_rows[lot]
        for j in range(3):
            col = get_column_letter(8 + j)
            c = sy.cell(row=r, column=2 + j, value=f"=SUM('Détail'!{col}{rows_[0]}:{col}{rows_[-1]})"); c.number_format = money
        r += 1
    last_lot = r - 1
    sy.cell(row=r, column=1, value="SOUS-TOTAL TRAVAUX").font = bold
    for j in range(3):
        col = get_column_letter(2 + j)
        c = sy.cell(row=r, column=2 + j, value=f"=SUM({col}{first_lot}:{col}{last_lot})"); c.number_format = money; c.font = bold; c.fill = sand
    sy.cell(row=r, column=1).fill = sand
    rt = r; r += 1
    sy.cell(row=r, column=1, value="Études et honoraires (architecte, BET, CT, assurances, géotech, topo, permis)")
    for j in range(3):
        col = get_column_letter(2 + j); hc = get_column_letter(2 + j)
        f = (f"={col}{rt}*(Hypothèses!{hc}{HROW['archi']}+Hypothèses!{hc}{HROW['bet']}+Hypothèses!{hc}{HROW['ct']}+Hypothèses!{hc}{HROW['assurance']})"
             f"+Hypothèses!{hc}{HROW['geotech']}+Hypothèses!{hc}{HROW['topo']}+Hypothèses!{hc}{HROW['permis']}")
        c = sy.cell(row=r, column=2 + j, value=f); c.number_format = money
    re2 = r; r += 1
    sy.cell(row=r, column=1, value="Mobilier et décoration")
    mob_rows = lot_rows["Mobilier et décoration"]
    for j in range(3):
        col = get_column_letter(8 + j)
        c = sy.cell(row=r, column=2 + j, value=f"=SUM('Détail'!{col}{mob_rows[0]}:{col}{mob_rows[-1]})"); c.number_format = money
    rm = r; r += 1
    sy.cell(row=r, column=1, value="Imprévus")
    for j in range(3):
        col = get_column_letter(2 + j)
        c = sy.cell(row=r, column=2 + j, value=f"=({col}{rt}+{col}{re2})*Hypothèses!{col}{HROW['imprevus']}"); c.number_format = money
    rim = r; r += 1
    sy.cell(row=r, column=1, value="TOTAL GÉNÉRAL HT").font = Font(bold=True, color="FFFFFF")
    sy.cell(row=r, column=1).fill = dark
    for j in range(3):
        col = get_column_letter(2 + j)
        c = sy.cell(row=r, column=2 + j, value=f"={col}{rt}+{col}{re2}+{col}{rm}+{col}{rim}"); c.number_format = money; c.font = white_b; c.fill = dark
    rht = r; r += 1
    sy.cell(row=r, column=1, value="TOTAL GÉNÉRAL TTC (TVA 18 %)").font = bold
    for j in range(3):
        col = get_column_letter(2 + j)
        c = sy.cell(row=r, column=2 + j, value=f"={col}{rht}*(1+Hypothèses!B{5 + 9})"); c.number_format = money; c.font = bold
    r += 2
    sy.cell(row=r, column=1, value="Ratio travaux / m² de surface de plancher (HT)")
    for j in range(3):
        col = get_column_letter(2 + j)
        c = sy.cell(row=r, column=2 + j, value=f"={col}{rt}/Hypothèses!B7"); c.number_format = money
    r += 1
    sy.cell(row=r, column=1, value="Ratio coût total / m² de surface de plancher (HT)")
    for j in range(3):
        col = get_column_letter(2 + j)
        c = sy.cell(row=r, column=2 + j, value=f"={col}{rht}/Hypothèses!B7"); c.number_format = money
    sy.column_dimensions["A"].width = 64
    for col in "BCD":
        sy.column_dimensions[col].width = 22
    ch = BarChart(); ch.type = "bar"; ch.style = 10; ch.title = "Répartition par lot (HT)"; ch.y_axis.title = "FCFA"
    ch.add_data(Reference(sy, min_col=2, max_col=4, min_row=4, max_row=last_lot), titles_from_data=True)
    ch.set_categories(Reference(sy, min_col=1, min_row=first_lot, max_row=last_lot))
    ch.height, ch.width = 12, 22
    sy.add_chart(ch, "F4")

    # ---------------- Quantités
    wq = wb.create_sheet("Métrés")
    wq["A1"] = "Métrés automatiques (issus de model.py)"; wq["A1"].font = title
    for i, (k, v) in enumerate(sorted(q.items())):
        wq.cell(row=3 + i, column=1, value=k); c = wq.cell(row=3 + i, column=2, value=round(v, 2) if isinstance(v, float) else v)
    wq.column_dimensions["A"].width = 30

    # ---------------- Calendrier
    wc = wb.create_sheet("Calendrier")
    st, en = schedule()
    total = max(en.values())
    wc["A1"] = f"VILLA AURA — Calendrier prévisionnel ({total} semaines ≈ {total / 4.345:.1f} mois)"; wc["A1"].font = title
    hdr = ["N°", "Phase", "Début (sem.)", "Durée (sem.)", "Fin (sem.)", "Prédécesseurs", "Intervenants", "Contrôles qualité"]
    for j, h in enumerate(hdr):
        c = wc.cell(row=3, column=j + 1, value=h); c.fill = dark; c.font = white_b
    for w_ in range(total):
        c = wc.cell(row=3, column=9 + w_, value=w_ + 1); c.fill = dark; c.font = Font(color="FFFFFF", size=7); c.alignment = Alignment(horizontal="center")
        wc.column_dimensions[get_column_letter(9 + w_)].width = 2.6
    colors = ["8A6A45", "2F6F9F", "4F7A3A", "B3342D"]
    for i, (n, t, d, preds, trav, mat, inter, ctrl) in enumerate(PHASES):
        rr = 4 + i
        vals = [n, t, st[n] + 1, d, en[n], ", ".join(f"{p}{'+' if l >= 0 else ''}{l if l else ''}" for p, l in preds) or "—", inter, ctrl]
        for j, v in enumerate(vals):
            wc.cell(row=rr, column=j + 1, value=v)
        col = colors[0] if n <= 5 else colors[1] if n <= 10 else colors[2] if n <= 17 else colors[3]
        for w_ in range(st[n], en[n]):
            wc.cell(row=rr, column=9 + w_).fill = PatternFill("solid", fgColor=col)
    for col, w in zip("ABCDEFGH", (5, 46, 11, 11, 10, 14, 34, 44)):
        wc.column_dimensions[col].width = w
    wc.freeze_panes = "I4"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    wb.save(path)
    return path, data


if __name__ == "__main__":
    p, d = export_excel()
    q = d["q"]
    print(p)
    for k in ("sdp", "dalles", "murs_ext", "cloisons", "vitrage", "faience", "etancheite", "terrasse_toit", "peinture_int", "placards_ml"):
        print(f"{k:16s} {q[k]}")
    for i, s in enumerate(SCEN):
        print(f"{s:18s} travaux {d['travaux'][i]/1e6:7.1f} M | études {d['etudes'][i]/1e6:5.1f} | imprévus {d['imprevus'][i]/1e6:5.1f} | mobilier {d['mobilier'][i]/1e6:5.1f} | TOTAL HT {d['total_ht'][i]/1e6:7.1f} M | TTC {d['total_ttc'][i]/1e6:7.1f} M | travaux/m² {d['ratio_travaux_m2'][i]:,.0f}")
    st, en = schedule()
    print("durée totale", max(en.values()), "semaines")
