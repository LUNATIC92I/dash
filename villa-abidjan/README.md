# VILLA AURA — Villa contemporaine R+1 avec toit-terrasse (Abidjan)

Dossier de conception architecturale complet (**avant-projet sommaire, APS**) pour une villa de très haut standing sur une parcelle de **9,00 × 30,00 m (270 m²)** à Abidjan.

Tous les livrables proviennent d'un **modèle paramétrique unique** (`src/model.py`) :
- plans 2D ;
- maquette 3D Blender et rendus ;
- maquette BIM IFC et plans DXF ;
- métrés, budget et calendrier ;
- dossier PDF.

Plans, vues 3D, surfaces et budget restent donc cohérents entre eux.

> Document de conception : ce n'est pas un plan d'exécution certifié. La structure, les réseaux, l'altimétrie et les règles d'urbanisme doivent être validés par les bureaux d'études et l'administration (voir le chapitre 14 du dossier).

## Livrables

| Dossier | Contenu |
|---|---|
| `pdf_final/VILLA_AURA_Dossier_Architectural_APS.pdf` | **Dossier complet** (A3 paysage + A4 portrait, sommaire, pagination, signets) |
| `plans_2D/` | 16 planches A3 vectorielles (A01 à A16) + recueil complet `VILLA_AURA_plans_2D_complet.pdf` |
| `plans_2D/DXF/` | Plans DXF par niveau (calques A-MURS, A-VITRAGE, A-OUVERTURES, A-PIECES, A-MOBILIER…) |
| `modeles_3D/` | `villa_aura.blend` (Blender 5, caméras des 21 vues), `villa_aura.glb`, `VILLA_AURA.ifc` (IFC4) |
| `rendus_exterieurs/` | 9 vues : façade, aérienne 45°, latérales gauche et droite, arrière, nocturne, portail et parking, terrasse et jardin, toit-terrasse |
| `rendus_interieurs/` | 12 vues : salon, salle à manger, cuisine, suite, dressing, SdB parentale, chambre, escalier, hall, salon familial, terrasse, rooftop |
| `budget/VILLA_AURA_budget_previsionnel.xlsx` | Budget 3 scénarios avec formules modifiables, métrés, hypothèses, exclusions, calendrier de Gantt |
| `documents_techniques/` | Notice technique, phases et calendrier (PDF + CSV), budget (PDF), rapport de contrôle qualité |
| `src/` | Sources Python permettant de modifier et de régénérer tout le projet |

## Le projet en bref

- **Implantation** (hypothèses à confirmer par le certificat d'urbanisme) :
  - mitoyenneté côté ouest (mur aveugle) ;
  - recul de 2,00 m côté est (jardin latéral) ;
  - recul sur voie ≥ 4,00 m ;
  - recul de fond ≥ 4,00 m.
- **Emprise et surfaces** : CES 49 %, ≈ 301 m² de surface de plancher, 108 m² de toit-terrasse aménagé.
- **RDC (+0,30)** :
  - portail télescopique et 2 places de stationnement ;
  - hall de 18,6 m² ;
  - chambre d'amis avec salle d'eau, WC visiteurs, buanderie ;
  - local technique sous l'escalier, cellier ;
  - cuisine à îlot, salle à manger, salon de 28 m² ;
  - patio tropical à ciel ouvert, terrasse et jardin avec lame d'eau.
- **Étage (+3,70)** :
  - suite parentale de 42 m² avec dressing, salle de bain à douche italienne et double vasque, balcon sud ;
  - 2 chambres ;
  - salle de bain commune ;
  - salon familial.
- **Toit-terrasse (+7,10)** : lounge sous pergola bioclimatique, barbecue, coin détente, jardinières, photovoltaïque de 4,5 kWc, local technique.
- **Concept** :
  - cadre monumental en béton blanc ;
  - mur-rideau protégé par des ailettes en aluminium bronze ;
  - axe de perspective de 20 m ;
  - patio qui assure le tirage thermique ;
  - protections solaires adaptées au climat d'Abidjan.
- **Budget HT** (ordre de grandeur, à confirmer par devis) :

  | Scénario | Total HT |
  |---|---|
  | Standing moderne | ≈ 186 M FCFA |
  | Haut standing | ≈ 303 M FCFA |
  | Luxe premium | ≈ 487 M FCFA |

- **Calendrier** : 70 semaines (≈ 16 mois), études et permis compris.

## Prérequis

- Python 3.11+ ;
- `pip install bpy reportlab openpyxl pillow numpy ezdxf ifcopenshell pymupdf` (`bpy` = Blender 5.x en module Python ; Blender 4.2+ en application convient aussi pour ouvrir le `.blend`) ;
- Polices : Inter (incluse dans `src/fonts`, licence SIL OFL).

## Régénérer le projet

```bash
cd src
python model.py                       # contrôles de cohérence + tableau des surfaces
python blender_build.py build         # maquette .blend + .glb
python blender_build.py render all    # 21 rendus Cycles (CPU : ≈ 1 h à 1800×1125)
python blender_build.py render ext_01_facade_principale --samples 128 --res 3600x2250   # une vue en haute définition
python plans.py                       # 16 planches PDF
python cad_bim_export.py              # DXF + IFC
python budget.py                      # Excel budget + calendrier
python dossier.py                     # dossier PDF final + documents techniques
```

## Modifier le projet

Toutes les données se trouvent dans `src/model.py` :

| Élément | Variables |
|---|---|
| Terrain et règles d'urbanisme | `SITE`, `RULES` |
| Niveaux | `LEVELS` |
| Emprises | `GF`, `UP`, `BALCONY` |
| Pièces | `ROOMS` (rectangles intérieurs, sols, catégories) |
| Murs | `WALLS` (boîtes, type, finition) |
| Ouvertures | `OPENINGS` (allège, hauteur, type, sens d'ouverture) |
| Mobilier | `FURNITURE` (utilisé par les plans d'aménagement et la 3D) |
| Extérieurs | `EXTERIOR` (portail, parking, jardin, arbres, citerne) |

Les prix unitaires et les phases se modifient dans `src/budget.py`, ou directement dans le classeur Excel (formules).

## Dépannage

| Problème | Solution |
|---|---|
| `bpy` introuvable | Utiliser la version de Python attendue par la version de `bpy` (Python 3.13 pour bpy 5.x). |
| Rendus noirs ou bruités | Augmenter `--samples`. Les intérieurs utilisent le débruitage OpenImageDenoise. |
| Police manquante dans les PDF | Vérifier `src/fonts/*.ttf`. |
| IFC illisible dans un viewer ancien | Ouvrir avec un viewer compatible IFC4 (FreeCAD 1.0, BIMvision, Revit 2023+). |

## Limites

- Les rendus sont des visualisations procédurales produites avec Blender / Cycles. Le bâtiment est exact, mais le mobilier, la végétation et les matériaux sont indicatifs (pas de bibliothèque d'assets commerciale).
- Les prix sont des estimations du marché ivoirien 2025-2026 à confirmer par une consultation d'entreprises.
- FreeCAD n'était pas disponible dans l'environnement de production : la maquette BIM est fournie en IFC4 (lisible par FreeCAD/BIM) et en DXF.
