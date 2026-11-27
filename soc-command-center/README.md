# SOC COMMAND CENTER

Plateforme web de supervision SOC « cyber war room » : carte mondiale des menaces animée, flux d'événements en temps réel, renseignement sur les menaces (IOC, malware, APT, vulnérabilités exploitées), statistiques interactives, terminal SOC et mode DÉMONSTRATION clairement identifié.

Le tableau de bord est **honnête par conception** :

- les données **réelles** viennent uniquement des sources connectées, et chaque enregistrement nomme sa source ;
- les données **simulées** (mode DEMO) portent toujours le badge `SIMULATED`, n'utilisent que des plages réservées (IP RFC 5737, domaines `.example`) et sont supprimées dès que le mode DEMO est coupé ;
- le dashboard **n'effectue aucune attribution** : un « pays d'origine » est la géolocalisation de l'infrastructure telle que rapportée par la source ;
- les cartes FortiGuard, Check Point et Kaspersky n'offrent pas d'API publique documentée pour leurs données : elles sont **liées, jamais scrapées**.

![Vue 1920x1080 en mode démo](screenshots/demo-1920x1080.png)

---

## 1. Architecture

```
soc-command-center/
├── index.html                 Interface (aucun framework)
├── css/
│   ├── style.css              Thème, layout, composants (glassmorphism, grilles, HUD)
│   ├── animations.css         Animations (pause globale + prefers-reduced-motion)
│   └── responsive.css         4K / 1080p / laptop / tablette
├── js/
│   ├── geo.js                 Référentiel pays (ISO2, centroïdes, régions)
│   ├── store.js               Bus d'événements, store central dédupliqué, registre de timers
│   ├── api-manager.js         Fetch + timeout, retries, circuit breaker, cache, WebSocket
│   ├── interactions.js        Toasts, panneau détail, plein écran, compact, pause, raccourcis
│   ├── clock.js               Horloges temps réel (Intl.DateTimeFormat)
│   ├── threat-intelligence.js Synchronisation des sources, panneau Intelligence, recherche IOC
│   ├── threat-map.js          Carte Leaflet + overlay Canvas (arcs, impacts, pulsations)
│   ├── alerts.js              Flux Live Security Events
│   ├── soc-metrics.js         Cartes KPI animées (split REAL / SIM)
│   ├── charts.js              7 graphiques Chart.js interactifs
│   ├── attack-simulation.js   Moteur du mode DEMONSTRATION (6 scénarios + activité ambiante)
│   ├── terminal.js            Terminal SOC (interpréteur de commandes sur les données)
│   └── app.js                 Démarrage isolé des modules, nettoyage
├── config/config.js           Configuration front (aucun secret)
├── assets/
│   ├── icons/                 Logo, favicon (SVG)
│   └── vendor/                Leaflet 1.9.4, Chart.js 4.4.1, topojson-client, world-atlas (hors-ligne)
├── server/
│   ├── server.js              Proxy sécurisé + collecteurs + WebSocket (Node ≥ 18, 0 dépendance)
│   ├── lib/                   util.js (HTTP/timeout/IOC), websocket.js (RFC 6455 minimal)
│   ├── connectors/            1 module par source (contrat commun)
│   └── cache/                 Cache disque des données normalisées (ignoré par git)
├── tests/                     Tests unitaires, intégration proxy, E2E navigateur
├── .env.example               Modèle de configuration des clés API
└── package.json
```

### Flux de données

```
 Fournisseurs TI ──(HTTPS, clés côté serveur, intervalle respectueux)──▶ server/connectors/*
                                                                            │ normalisation
                                                                            ▼
                                     cache mémoire + disque  ◀── server.js (statut, backoff, données périmées conservées)
                                                                            │ REST /api/*  +  WebSocket /ws (notifications)
                                                                            ▼
 Navigateur : api-manager ─▶ threat-intelligence (ingestion) ─▶ store ─▶ carte / flux / KPI / graphiques / terminal
                                                              ▲
                                 attack-simulation (DEMO, simulated:true)
```

- **Le navigateur ne contacte jamais les fournisseurs** et ne détient aucune clé.
- Le proxy interroge chaque fournisseur à son propre rythme (respect des quotas) ; le front interroge le proxy à la fréquence choisie dans l'UI (15 s → 5 min) et reçoit en plus des notifications WebSocket.
- Une source en panne n'impacte pas les autres : statut `error`, nouvelle tentative avec backoff exponentiel, dernières données valides servies et marquées `stale`.

### Contrat d'un connecteur

```js
module.exports = {
  id, name, homepage, requiresKey, envKey, intervalMs,
  async fetch({ key }) { return { events, iocs, vulns, adversaries, meta }; },
  async lookup({ key }, value, type) { return [ioc, ...]; },   // optionnel (recherche IOC)
};
```

Ajouter une source = créer `server/connectors/ma-source.js` et l'ajouter à `server/connectors/index.js`.

---

## 2. Sources de Threat Intelligence : étude et intégration

| Source | API officielle ? | Intégration | Clé | Fréquence proxy |
|---|---|---|---|---|
| **CISA KEV** | Oui, flux JSON public | Connecteur `cisa-kev` (vulnérabilités exploitées, usage ransomware) | Non | 6 h |
| **abuse.ch ThreatFox** | Oui (`threatfox-api.abuse.ch/api/v1/`) | Connecteur `threatfox` (IOC 24 h, recherche IOC/hash) | Auth-Key gratuite | 15 min |
| **abuse.ch URLhaus** | Oui (`urlhaus-api.abuse.ch/v1/`) | Connecteur `urlhaus` (URLs malveillantes, recherche host/url/payload) | Auth-Key gratuite | 10 min |
| **AbuseIPDB** | Oui (API v2) | Connecteur `abuseipdb` (blacklist ≥ 90 %, `check` pour la recherche) | Oui | 6 h (quota blacklist gratuit : 5/jour) |
| **AlienVault OTX** (+ pulses) | Oui (API v1) | Connecteur `otx` (pulses abonnés 7 j, IOC, adversaires, pays ciblés, recherche) | Oui | 15 min |
| **Cloudflare Radar** | Oui (API v4 `radar/attacks`) | Connecteur `cloudflare-radar` (couloirs origine→cible L3/L7, agrégats 24 h) | Token « Radar: Read » | 30 min |
| **Fortinet FortiGuard Threat Map** | Pas d'API publique documentée pour la carte | Lien externe | — | — |
| **Check Point Live Cyber Threat Map** | Pas d'API publique documentée pour la carte | Lien externe | — | — |
| **Kaspersky Cyberthreat Map** | Pas d'API publique documentée pour les données de la carte | Lien externe | — | — |

Ce qui apparaît sur la carte (sans rien inventer) :

- **Cloudflare Radar** : arcs origine → cible (part du trafic d'attaque observé, *pas* des incidents individuels). Ils sont rejoués périodiquement pour rester visibles ; la fréquence de rejeu n'est pas un volume.
- **AbuseIPDB** : un point au pays de l'IP signalée — **aucune destination** n'est tracée car aucune n'est connue.
- **OTX** : un marqueur sur chaque pays ciblé déclaré par l'auteur du pulse — **aucune origine** n'est tracée.
- ThreatFox / URLhaus / KEV n'ont pas de géolocalisation : ils alimentent le flux, l'Intelligence, les KPI et les graphiques IOC, pas la carte.

> Note : depuis 2025, les API abuse.ch exigent une Auth-Key (vérifié : `401 Unauthorized` sans clé).

---

## 3. Prérequis

- **Node.js ≥ 18** (fetch natif). Aucune dépendance npm à installer pour l'exécution.
- Un navigateur récent (Chrome, Edge, Firefox, Safari).
- Accès Internet sortant depuis le serveur vers les fournisseurs TI (et, optionnellement, vers Google Fonts et le fond de carte CARTO).
- Pour les tests E2E seulement : `playwright` + Chromium.

## 4. Installation

```bash
cd soc-command-center
cp .env.example .env      # puis renseigner les clés disponibles
```

## 5. Configuration des API

Éditer `.env` (jamais commité, jamais servi au navigateur) :

| Variable | Où l'obtenir |
|---|---|
| `ABUSECH_AUTH_KEY` | https://auth.abuse.ch/ (gratuit) — active ThreatFox **et** URLhaus |
| `ABUSEIPDB_API_KEY` | https://www.abuseipdb.com/account/api |
| `OTX_API_KEY` | https://otx.alienvault.com/ → Settings → API key |
| `CLOUDFLARE_API_TOKEN` | https://dash.cloudflare.com/profile/api-tokens → token personnalisé « Account › Radar › Read » |
| `PORT`, `HOST` | Par défaut `8080` et `127.0.0.1` (local uniquement) |
| `MANUAL_REFRESH_COOLDOWN_MS` | Délai minimal entre deux « SYNC » manuels d'une même source (60 s) |
| `DISABLE_COLLECTORS=1` | Démarre sans interroger les fournisseurs (cache uniquement) |

Sans aucune clé, le dashboard fonctionne : **CISA KEV** (public) est synchronisé, les autres sources apparaissent « Not configured », et le mode DEMO reste disponible.

Options front dans `config/config.js` : fuseaux horaires des horloges, fréquences proposées, sites protégés fictifs de la démo, fond de carte, mode DEMO au démarrage, etc.

## 6. Lancement

```bash
npm start            # = node server/server.js
# → http://127.0.0.1:8080
```

Le serveur affiche l'état de chaque connecteur au démarrage. Pour une exposition réseau (mur d'écrans), mettre `HOST=0.0.0.0` **derrière un reverse proxy avec TLS et authentification**.

Ouverture directe de `index.html` (file://) : l'interface fonctionne (horloges, carte, démo, terminal) mais sans source réelle ; pour joindre un proxy distant, définir `apiBase` dans `config/config.js`.

## 7. Mode démonstration

- Bouton **DEMO ON/OFF** (ou touche `D`, ou `demo on|off` dans le terminal). Activé par défaut au premier lancement (`demo.enabledAtStartup`).
- Badge permanent **DEMO MODE · SIMULATED DATA** + bandeau rayé sous l'en-tête tant que le mode est actif.
- 6 scénarios : **DDoS, campagne de phishing, infection malware, ransomware, exfiltration, activité C2** (panneau Intelligence ou `simulate <scenario>`). Chaque scénario génère des arcs sur la carte, des événements (avec technique MITRE ATT&CK), des IOC, un incident (OPEN → CONTAINED → RESOLVED) et des hôtes « compromis ».
- Activité ambiante réglable (Low / Normal / High), bouton **STOP ALL**.
- Sélecteur de périmètre **ALL / REAL / SIM** : toutes les vues (carte, flux, KPI, graphiques, terminal) se filtrent ; chaque KPI affiche la ventilation `REAL n · SIM m`.
- Désactiver le mode DEMO **supprime toutes les données simulées**.

## 8. Guide d'utilisation

| Zone | Utilisation |
|---|---|
| En-tête | Statut plateforme, LIVE (WebSocket / polling / offline), sources TI `n/6`, horloge locale + UTC + uptime + dernière synchro, horloges Abidjan / UTC / New York / Londres / Tokyo (point jaune = 07-19 h) |
| Barre d'outils | Périmètre ALL/REAL/SIM, fréquence d'actualisation, DEMO, pause animations, mode compact, plein écran, aide raccourcis |
| KPI | Clic : Critical/High/Medium/Low → filtre le flux ; IPs/domaines/hashes → onglet IOC ; incidents/hôtes → liste des incidents |
| Live Security Events | Recherche, filtres de sévérité (Maj+clic = uniquement), pause/reprise avec compteur de nouveaux événements, défilement auto, export CSV, clic = détail (acquitter / résoudre pour la démo) |
| Carte | Molette/boutons = zoom, glisser = déplacement, filtres par catégorie (Maj+clic = uniquement), clic marqueur = détail complet de l'événement, clic pays = synthèse pays, RESET, BASEMAP (fond raster en ligne), top ciblés / top sources cliquables |
| Attack Intelligence | Onglets LATEST / IOC (IP, domaine, URL, hash) / MALWARE / APT / KEV / SEARCH. La recherche accepte IP, domaine, URL, MD5/SHA1/SHA256, CVE : cache local + interrogations live des sources configurées, avec source, date, confiance |
| Sources | État, dernière synchro, compteurs, erreur, **SYNC** (re-synchronisation forcée, cooldown), liens fournisseurs et cartes externes |
| Graphiques | Régions (cible vs origine), pays d'origine, top 10 pays ciblés, répartition par catégorie, alertes 24 h, top 10 catégories, évolution des IOC. Clic = filtrer/centrer la carte, légende = masquer une série |
| Terminal | `help status threats alerts [n] critical [n] sources clock clear` + `ioc <v>`, `demo on|off`, `simulate <s>`, `sync [id]`, `scope`, `filter`, `incidents`, `history`. ↑/↓ historique, Tab complétion, Ctrl+L. Aucune commande système n'est exécutée. |

Raccourcis : `F` plein écran · `C` compact · `P` pause animations · `D` démo · `/` recherche flux · `` ` `` terminal · `1/2/3` périmètre · `[` `]` replier panneaux · `Esc` fermer · `?` aide.

## 9. Fiabilité, sécurité, performance

- **Sécurité** : clés uniquement côté serveur ; en-têtes CSP stricts, `nosniff`, `X-Frame-Options: DENY`, `no-referrer` ; aucun fichier `server/`, `tests/`, dotfile ou `.env` servi ; protection contre la traversée de répertoires ; limitation de débit (600 req/min/IP, 30 recherches IOC/min) ; échappement HTML systématique des données externes ; liens externes `noopener noreferrer`.
- **Résilience** : timeouts (proxy et navigateur), retries bornés, circuit breaker par endpoint, cache mémoire + `localStorage` côté front, cache disque côté proxy, backoff exponentiel, données périmées servies et signalées, chaque module UI démarré isolément.
- **Anti-doublons** : IDs stables par source, IOC fusionnés sur (type, valeur) avec la liste des sources, snapshots géographiques remplacés à chaque synchro.
- **Performance** : rendu Canvas unique (pays + marqueurs + effets), qualité adaptative selon les FPS mesurés, plafonds d'arcs/marqueurs/lignes, graphiques mis à jour par lot et uniquement s'ils sont visibles, rendu suspendu quand l'onglet est caché, nettoyage des timers et du WebSocket au déchargement.
- **Accessibilité** : `prefers-reduced-motion` respecté (arcs statiques, animations CSS coupées), navigation clavier, rôles ARIA, contrastes élevés.

## 10. Tests

```bash
npm run test:unit     # connecteurs (fetch simulé avec réponses au format des fournisseurs) + intégration proxy
npm run test:e2e      # navigateur Chromium via Playwright (SCREENSHOTS=1 pour régénérer screenshots/)
npm test              # tout
```

Les tests E2E démarrent le proxy avec `tests/fixtures/mock-upstream.js` (fausses clés + réponses factices au format des API) afin de valider toute la chaîne hors-ligne. Ce fichier n'est jamais utilisé en production.

## 11. Dépannage

| Symptôme | Cause probable / solution |
|---|---|
| « TI PROXY OFFLINE », LIVE rouge | Le proxy ne tourne pas ou n'est pas joignable : `npm start`, vérifier `PORT`/`HOST`. Le dashboard continue avec les données en cache et la démo. |
| Source « Not configured » | Variable manquante dans `.env` ; redémarrer le proxy après modification. |
| Source en erreur `HTTP 401/403` | Clé invalide, expirée ou sans le bon droit (Cloudflare : « Radar: Read »). |
| Source en erreur `HTTP 429` | Quota fournisseur dépassé (AbuseIPDB gratuit : 5 blacklist/jour). Le proxy réessaie avec backoff ; éviter les SYNC manuels répétés. |
| `Timeout after … ms` | Réseau sortant filtré (proxy d'entreprise, pare-feu). Le serveur doit joindre les hôtes listés au § 2. |
| SYNC renvoie « Cooldown » | Protection des quotas ; attendre ou ajuster `MANUAL_REFRESH_COOLDOWN_MS`. |
| Carte sans fond raster | Normal hors-ligne : la carte vectorielle embarquée reste fonctionnelle ; BASEMAP nécessite Internet. |
| Polices différentes | Google Fonts inaccessible : repli automatique sur les polices système. |
| Animations saccadées | La qualité baisse automatiquement (indicateur FPS en bas de la carte) ; on peut aussi activer le mode compact ou mettre les animations en pause (`P`). |
| Ouverture en file:// sans données réelles | Comportement attendu : lancer `npm start` ou configurer `apiBase`. |
| Mur d'écrans 4K | Utiliser le plein écran (`F`) ; la typographie et la grille s'adaptent automatiquement. |

## Licences tierces

Leaflet (BSD-2), Chart.js (MIT), topojson-client (ISC), world-atlas / Natural Earth (ISC / domaine public) — copies dans `assets/vendor/`.
