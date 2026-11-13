// Génère rapport/Rapport_OliveChain.docx
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, HeadingLevel, AlignmentType, ImageRun, Table, TableRow,
  TableCell, WidthType, ShadingType, BorderStyle, PageBreak, TableOfContents, Footer, Header,
  PageNumber, LevelFormat, TabStopType,
} = require("docx");

const ROOT = path.join(__dirname, "..");
const FONT = "Calibri";
const OLIVE = "556B2F";
const PAGE_W = 9026; // A4 utile en DXA (marges 2,5 cm environ)

// ---------- helpers ----------
const t = (text, o = {}) => new TextRun({ text, font: FONT, ...o });
function rich(s) {
  // **gras** et `code`
  const parts = [];
  const re = /(\*\*[^*]+\*\*|`[^`]+`)/g;
  let last = 0, m;
  while ((m = re.exec(s))) {
    if (m.index > last) parts.push(t(s.slice(last, m.index)));
    const x = m[0];
    if (x.startsWith("**")) parts.push(t(x.slice(2, -2), { bold: true }));
    else parts.push(new TextRun({ text: x.slice(1, -1), font: "Consolas", size: 20, color: "7A3E00" }));
    last = m.index + x.length;
  }
  if (last < s.length) parts.push(t(s.slice(last)));
  return parts;
}
const P = (s, o = {}) => new Paragraph({ children: rich(s), spacing: { after: 120, line: 300 }, alignment: AlignmentType.JUSTIFIED, ...o });
const H1 = (s) => new Paragraph({ heading: HeadingLevel.HEADING_1, children: [t(s)], pageBreakBefore: true });
const H2 = (s) => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [t(s)] });
const H3 = (s) => new Paragraph({ heading: HeadingLevel.HEADING_3, children: [t(s)] });
const B = (s, level = 0) => new Paragraph({ children: rich(s), numbering: { reference: "bullets", level }, spacing: { after: 60, line: 280 } });
const N = (s, ref = "num") => new Paragraph({ children: rich(s), numbering: { reference: ref, level: 0 }, spacing: { after: 60, line: 280 } });
const CODE = (lines) => lines.map((l, i) => new Paragraph({
  children: [new TextRun({ text: l || " ", font: "Consolas", size: 18 })],
  shading: { type: ShadingType.CLEAR, fill: "F3F3F0" },
  spacing: { after: 0, before: i === 0 ? 80 : 0, line: 250 },
  indent: { left: 200 },
}));
let figNo = 0, tabNo = 0;
function IMG(rel, widthCm, caption) {
  const file = path.join(ROOT, rel);
  const buf = fs.readFileSync(file);
  const w = buf.readUInt32BE(16), h = buf.readUInt32BE(20);
  const maxW = widthCm * 37.8; // px approx (96 dpi)
  let W = maxW, H = (h / w) * maxW;
  const maxH = 22 * 37.8;
  if (H > maxH) { H = maxH; W = (w / h) * maxH; }
  figNo++;
  return [
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 120, after: 60 }, keepNext: true,
      children: [new ImageRun({ type: "png", data: buf, transformation: { width: Math.round(W), height: Math.round(H) } })] }),
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 200 },
      children: [t(`Figure ${figNo} : ${caption}`, { italics: true, size: 20, color: "555555" })] }),
  ];
}
const border = { style: BorderStyle.SINGLE, size: 4, color: "BFBFBF" };
const borders = { top: border, bottom: border, left: border, right: border };
function TABLE(headers, rows, widths, caption) {
  const total = widths.reduce((a, b) => a + b, 0);
  const cell = (txt, i, head) => new TableCell({
    borders, width: { size: widths[i], type: WidthType.DXA },
    shading: head ? { fill: OLIVE, type: ShadingType.CLEAR } : undefined,
    margins: { top: 60, bottom: 60, left: 100, right: 100 },
    children: [new Paragraph({ children: head ? [t(txt, { bold: true, color: "FFFFFF", size: 20 })] : rich(txt).map(r => { r.root && 0; return r; }), spacing: { after: 0 } })],
  });
  const out = [];
  if (caption) { tabNo++; out.push(new Paragraph({ alignment: AlignmentType.CENTER, keepNext: true, spacing: { before: 120, after: 60 }, children: [t(`Tableau ${tabNo} : ${caption}`, { italics: true, size: 20, color: "555555" })] })); }
  out.push(new Table({
    width: { size: total, type: WidthType.DXA }, columnWidths: widths,
    rows: [new TableRow({ tableHeader: true, children: headers.map((h, i) => cell(h, i, true)) }),
      ...rows.map(r => new TableRow({ children: r.map((c, i) => cell(c, i, false)) }))],
  }));
  out.push(new Paragraph({ children: [], spacing: { after: 120 } }));
  return out;
}
const SP = (n = 1) => Array.from({ length: n }, () => new Paragraph({ children: [] }));

// ---------- page de garde ----------
const cover = [
  new Paragraph({ alignment: AlignmentType.CENTER, children: [t("Université de Tunis El Manar", { size: 26 })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, children: [t("École Nationale d'Ingénieurs de Tunis (ENIT)", { size: 26, bold: true })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 600 }, children: [t("[Département]", { size: 22 })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, children: [t("Rapport de projet", { size: 28 })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 400 }, children: [t("Module : Services et administration des réseaux", { size: 24, italics: true })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, border: { top: { style: BorderStyle.SINGLE, size: 12, color: OLIVE, space: 12 }, bottom: { style: BorderStyle.SINGLE, size: 12, color: OLIVE, space: 12 } },
    spacing: { after: 200 }, children: [t("OliveChain", { size: 64, bold: true, color: OLIVE })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 200 }, children: [t("Traçabilité de l'huile d'olive tunisienne, de l'arbre à la bouteille", { size: 30 })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 800 }, children: [t("Déploiement et administration d'une application cloud native à base de microservices : FastAPI, Docker, Kubernetes, Dapr et Istio", { size: 22, italics: true, color: "444444" })] }),
  new Paragraph({ alignment: AlignmentType.LEFT, tabStops: [{ type: TabStopType.LEFT, position: 4800 }], children: [t("Réalisé par :", { bold: true, size: 24 }), t("\tEncadré par :", { bold: true, size: 24 })] }),
  new Paragraph({ alignment: AlignmentType.LEFT, tabStops: [{ type: TabStopType.LEFT, position: 4800 }], spacing: { after: 800 }, children: [t("Asma [Nom]", { size: 24 }), t("\t[Nom de l'enseignant]", { size: 24 })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, children: [t("Année universitaire 2026 – 2027", { size: 24, bold: true })] }),
];

// ---------- contenu ----------
const C = [];
C.push(new Paragraph({ pageBreakBefore: true, spacing: { after: 200 }, children: [t("Table des matières", { size: 34, bold: true, color: OLIVE })] }));
C.push(new TableOfContents("Table des matières", { hyperlink: true, headingStyleRange: "1-2" }));

// Introduction
C.push(H1("Introduction générale"));
C.push(P("Les applications modernes ne sont plus construites comme un seul bloc déployé sur un serveur, mais comme un ensemble de petits services indépendants, empaquetés dans des conteneurs et orchestrés sur un cluster. Cette approche, dite **cloud native**, apporte la scalabilité, la résilience et la possibilité de mettre à jour une partie du système sans arrêter le reste. Elle introduit aussi de nouveaux défis d'administration : communication entre services, sécurité du trafic, supervision, mise à l'échelle et déploiements sans coupure."));
C.push(P("Dans le cadre du module « Services et administration des réseaux », nous avons conçu, déployé et administré **OliveChain**, une plateforme de traçabilité de l'huile d'olive tunisienne. Chaque bouteille porte un QR code qui permet au consommateur de consulter le parcours complet de l'huile : le verger, le moulin, l'analyse du laboratoire, l'embouteillage et l'expédition. Un service de détection de fraude surveille en continu la cohérence des volumes déclarés et bloque automatiquement les lots suspects. Enfin, une **boutique en ligne** vend les bouteilles : chaque lot embouteillé devient automatiquement un produit, et un produit dont le lot devient suspect est retiré de la vente en temps réel."));
C.push(P("Le projet met en œuvre l'ensemble des technologies étudiées : une architecture **microservices** en **Python FastAPI**, la conteneurisation avec **Docker** et **Docker Compose**, l'orchestration avec **Kubernetes**, la communication par événements et l'invocation de services avec **Dapr**, le maillage de services (service mesh) avec **Istio**, et l'observabilité avec **Prometheus**, **Grafana**, **Kiali** et **Jaeger/Zipkin**. La conception est documentée par des diagrammes **UML** et le modèle **C4**."));
C.push(P("Ce rapport est organisé comme suit. Le chapitre 1 présente le contexte et la problématique. Le chapitre 2 analyse les besoins. Le chapitre 3 décrit la conception de l'architecture. Le chapitre 4 justifie les choix technologiques. Le chapitre 5 détaille la réalisation, y compris la boutique en ligne, et le chapitre 6 le déploiement. Le chapitre 7 traite de l'administration et de l'exploitation de la plateforme. Le chapitre 8 présente les tests et les résultats, et le chapitre 9 les difficultés rencontrées. Nous terminons par une conclusion et des perspectives."));

// Chapitre 1
C.push(H1("1. Contexte et problématique"));
C.push(H2("1.1 La filière oléicole tunisienne"));
C.push(P("La Tunisie figure parmi les premiers producteurs et exportateurs mondiaux d'huile d'olive. La filière fait intervenir de nombreux acteurs : des centaines de milliers d'agriculteurs, des moulins (huileries), des laboratoires d'analyse, des embouteilleurs et des exportateurs. La récolte se concentre sur une période courte, de novembre à janvier, pendant laquelle l'activité est très intense."));
C.push(H2("1.2 Problématique"));
C.push(P("Une grande partie de l'huile tunisienne est exportée en vrac, puis mélangée et revendue sous d'autres origines. Le consommateur final ne connaît donc pas la provenance réelle de l'huile qu'il achète. La filière souffre aussi de fraudes :"));
C.push(B("**huile coupée** : ajout d'huiles de qualité inférieure ou d'autres huiles végétales ;"));
C.push(B("**fausse catégorie** : huile vendue comme « extra vierge » sans en avoir les caractéristiques ;"));
C.push(B("**volumes incohérents** : un moulin qui déclare plus d'huile que ce que les olives reçues peuvent produire, signe d'un ajout d'huile d'origine inconnue."));
C.push(P("Aucun outil simple ne permet aujourd'hui de relier une bouteille à la récolte dont elle provient, ni de détecter automatiquement ces incohérences."));
C.push(H2("1.3 Solution proposée"));
C.push(P("OliveChain enregistre chaque étape du parcours de l'huile sous forme d'**événements** publiés par les acteurs. Chaque lot de bouteilles reçoit un **QR code**. En le scannant, le consommateur voit l'historique complet et un verdict d'authenticité. Un service dédié vérifie la cohérence des volumes : en moyenne, **500 kg d'olives donnent environ 100 L d'huile** (rendement d'environ 0,20 L/kg). Si un moulin déclare 300 L pour 500 kg, le système publie une alerte `FraudSuspected` et bloque les lots issus de ce pressage."));
C.push(P("Pour montrer la valeur de cette traçabilité pour le client final, OliveChain comprend aussi une **boutique en ligne** : le client choisit une huile par variété et par région, voit sur la fiche produit le QR code du lot et son parcours complet, puis commande. La boutique est alimentée automatiquement par les événements de la chaîne, et retire d'elle-même les produits suspects."));
C.push(H2("1.4 Objectifs pédagogiques"));
C.push(...TABLE(["Exigence du module", "Mise en œuvre dans OliveChain"], [
  ["Architecture microservices", "8 services indépendants, chacun propriétaire de ses données (dont une boutique en ligne)"],
  ["Python FastAPI", "Chaque service est une API REST documentée (Swagger)"],
  ["Docker / Docker Compose", "Un Dockerfile par service ; le système complet se lance en une commande"],
  ["Kubernetes", "Namespace, Deployments, Services, ConfigMap, Secret, PVC, HPA, probes"],
  ["Dapr", "Pub/Sub (7 topics), Service Invocation, State Store, politique de résilience"],
  ["Bases de données", "Redis (événements, état Dapr) et PostgreSQL (boutique : transactions ACID)"],
  ["Istio", "Gateway, routage, retries, timeouts, mTLS STRICT, circuit breaker, canary"],
  ["Administration", "Prometheus, Grafana, Kiali, Jaeger, autoscaling, rolling update"],
  ["UML et C4", "Cas d'utilisation, séquences, classes, déploiement ; C4 niveaux 1 à 3"],
], [3400, 5626], "Correspondance entre les exigences du module et le projet"));

// Chapitre 2
C.push(H1("2. Analyse des besoins"));
C.push(H2("2.1 Identification des acteurs"));
C.push(...TABLE(["Acteur", "Rôle"], [
  ["Agriculteur", "Déclare sa récolte : verger, région, variété, quantité d'olives"],
  ["Moulin", "Déclare le pressage d'une récolte et le volume d'huile obtenu"],
  ["Laboratoire", "Analyse l'acidité et l'indice de peroxyde, certifie la catégorie"],
  ["Embouteilleur", "Crée des lots de bouteilles, chacun identifié par un QR code"],
  ["Exportateur", "Expédie un lot vers un pays de destination"],
  ["Consommateur / Client", "Achète de l'huile sur la boutique en ligne, scanne le QR code et consulte l'historique de la bouteille"],
  ["Autorité de contrôle (ONH)", "Reçoit les alertes de fraude"],
  ["Administrateur", "Déploie, supervise et met à l'échelle la plateforme"],
], [3000, 6026], "Acteurs du système"));
C.push(H2("2.2 Besoins fonctionnels"));
["Enregistrer une récolte d'olives.", "Déclarer un pressage, uniquement pour une récolte existante.", "Certifier la qualité d'une huile selon les normes du Conseil Oléicole International (extra vierge, vierge, lampante).",
 "Créer un lot de bouteilles avec QR code, uniquement pour une huile certifiée et non bloquée.", "Expédier un lot, sauf s'il est bloqué.", "Consulter l'historique complet d'une bouteille à partir de son QR code.",
 "Détecter automatiquement les incohérences de volumes et bloquer les lots concernés.", "Notifier les acteurs à chaque étape, et l'autorité en cas de fraude.", "Mettre automatiquement en vente sur la boutique chaque lot embouteillé, avec son prix, son stock et son QR code.", "Permettre au client de constituer un panier et de passer commande, avec mise à jour du stock.", "Retirer automatiquement de la vente les produits dont le lot est suspecté de fraude."].forEach((s, i) => C.push(N(`**BF${i + 1}.** ${s}`)));
C.push(H2("2.3 Besoins non fonctionnels"));
C.push(B("**Scalabilité** : absorber le pic d'activité de la saison de récolte (novembre à janvier) en ajoutant automatiquement des instances."));
C.push(B("**Disponibilité et résilience** : la panne d'un service ne doit pas bloquer les autres ni faire perdre d'événements."));
C.push(B("**Déploiement sans coupure** : mettre à jour un service sans interrompre le système."));
C.push(B("**Sécurité** : chiffrer et authentifier le trafic entre services, protéger les secrets."));
C.push(B("**Observabilité** : mesurer le trafic, la latence, les erreurs et les indicateurs métier."));
C.push(B("**Portabilité** : fonctionner en local (Docker Compose) comme sur un cluster (Kubernetes)."));
C.push(H2("2.4 Diagramme de cas d'utilisation"));
C.push(...IMG("docs/img/uml-1-use-case.png", 14, "Diagramme de cas d'utilisation"));
C.push(P("Le cas « Détecter une fraude » étend les cas « Déclarer un pressage » et « Créer un lot » : il est déclenché par ces actions sans que l'acteur l'appelle directement. Il inclut le blocage des lots, l'envoi d'une alerte à l'autorité et le retrait des produits de la boutique. Le client peut acheter en ligne et vérifier une bouteille, ce qui inclut la consultation de son historique."));

// Chapitre 3
C.push(H1("3. Conception de l'architecture"));
C.push(H2("3.1 Choix d'une architecture microservices"));
C.push(P("Chaque acteur de la filière correspond à un domaine métier distinct. Nous avons donc découpé le système en **un microservice par domaine**. Chaque service possède ses propres données et peut être déployé, mis à jour et mis à l'échelle indépendamment. Ce découpage présente plusieurs avantages :"));
C.push(B("**Indépendance** : une nouvelle version du service Fraud peut être déployée sans toucher au reste."));
C.push(B("**Scalabilité ciblée** : pendant la récolte, seuls les services Harvest et Mill sont fortement sollicités ; seuls eux sont multipliés."));
C.push(B("**Isolation des pannes** : si le laboratoire est indisponible, les agriculteurs peuvent toujours déclarer leurs récoltes."));
C.push(B("**Propriété des données** : un service ne lit jamais directement les données d'un autre ; il l'interroge ou écoute ses événements."));
C.push(...TABLE(["Service", "Responsabilité", "Publie", "S'abonne à"], [
  ["harvest", "Récoltes des agriculteurs", "HarvestRecorded", ""],
  ["mill", "Pressages et volumes d'huile", "OilPressed", "fraud"],
  ["lab", "Analyses et certification", "QualityCertified", ""],
  ["batch", "Lots, QR codes, expéditions", "BatchBottled, ShipmentSent", "fraud"],
  ["fraud", "Détection des incohérences", "FraudSuspected", "harvest, oil, quality, batch"],
  ["trace", "Historique d'une bouteille, pages web", "", ""],
  ["notification", "Alertes aux acteurs", "", "tous les topics"],
  ["shop", "Boutique en ligne : site web, catalogue, panier, commandes (PostgreSQL)", "OrderPlaced", "batch, fraud, shipment"],
], [1500, 3000, 2300, 2226], "Les huit microservices"));
C.push(H2("3.2 Modèle C4"));
C.push(P("Le modèle C4 décrit l'architecture à plusieurs niveaux de zoom. Le **niveau 1 (contexte)** montre le système et ses utilisateurs. Le **niveau 2 (conteneurs)** montre les applications déployables et leurs communications. Le **niveau 3 (composants)** détaille l'intérieur d'un conteneur."));
C.push(H3("Niveau 1 : diagramme de contexte"));
C.push(...IMG("docs/img/c4-1-context.png", 15.5, "C4 niveau 1 : contexte"));
C.push(H3("Niveau 2 : diagramme de conteneurs"));
C.push(...IMG("docs/img/c4-2-containers.png", 11, "C4 niveau 2 : conteneurs"));
C.push(P("Toutes les requêtes externes entrent par l'**Istio Ingress Gateway**. Les flèches « Dapr invoke » représentent des appels synchrones, et les flèches « Dapr pub/sub » des événements asynchrones transitant par Redis."));
C.push(H3("Niveau 3 : composants du service Fraud"));
C.push(...IMG("docs/img/c4-3-components-fraud.png", 15.5, "C4 niveau 3 : composants du Pod Fraud"));
C.push(P("Le Pod Fraud contient trois conteneurs : le code FastAPI (endpoints d'abonnement, moteur de règles, gestion des alertes, API de consultation, métriques), le sidecar **daprd** et le proxy **istio-proxy** (Envoy)."));
C.push(H2("3.3 Diagramme de classes du domaine"));
C.push(...IMG("docs/img/uml-4-class.png", 15.5, "Diagramme de classes (chaque paquet correspond au service propriétaire)"));
C.push(P("Une récolte (Harvest) peut donner plusieurs pressages (Pressing). Un pressage reçoit au plus une analyse (Analysis) et peut être embouteillé en plusieurs lots (Batch). Tous les événements héritent d'une classe abstraite DomainEvent qui porte un identifiant unique, un type et une date. Le paquet Shop correspond à trois tables PostgreSQL : un produit (Product) est créé pour chaque lot, une commande (Order) contient une ou plusieurs lignes (OrderItem)."));
C.push(H2("3.4 Communication synchrone et asynchrone"));
C.push(P("Le choix du mode de communication dépend du besoin :"));
C.push(...TABLE(["Besoin", "Mode", "Justification"], [
  ["Le moulin vérifie que la récolte existe", "Synchrone (Service Invocation)", "La réponse conditionne l'acceptation du pressage"],
  ["Trace reconstruit l'historique", "Synchrone, appels parallèles", "Le consommateur attend la page"],
  ["Contrôle final avant export", "Synchrone (Batch vers Fraud)", "Aucun lot suspect ne doit partir, même si l'événement est en retard"],
  ["Informer Fraud et Notification d'une étape", "Asynchrone (Pub/Sub)", "Le producteur ne connaît pas ses abonnés ; on peut en ajouter sans modifier le code"],
  ["Bloquer les lots suspects", "Asynchrone (FraudSuspected)", "Batch, Mill, Shop et Notification réagissent indépendamment"],
  ["Mettre un lot en vente sur la boutique", "Asynchrone (BatchBottled vers Shop)", "Batch ne connaît pas la boutique ; elle a été ajoutée sans modifier les autres services"],
  ["Valider une commande", "Synchrone (Shop vers Fraud)", "Le client attend la confirmation ; aucune bouteille suspecte ne doit être vendue"],
], [3000, 2600, 3426], "Choix du mode de communication"));
C.push(H2("3.5 Diagrammes de séquence"));
C.push(H3("Parcours normal d'une bouteille"));
C.push(...IMG("docs/img/uml-2-sequence-normal.png", 16, "Séquence du parcours normal"));
C.push(H3("Détection d'un moulin fraudeur"));
C.push(...IMG("docs/img/uml-3-sequence-fraud.png", 16, "Séquence de détection d'une fraude"));
C.push(P("Le moulin ne vérifie pas lui-même la cohérence de sa déclaration : c'est volontaire, car il est l'acteur potentiellement malhonnête. Le contrôle est délégué au service Fraud, qui reçoit l'événement `OilPressed`, calcule le rendement (300 L / 500 kg = 0,60 L/kg, supérieur au seuil de 0,25 L/kg) et publie `FraudSuspected`. Tous les abonnés réagissent : Batch bloque les lots, Mill marque le pressage comme suspect, Shop retire les produits de la vente et Notification alerte l'autorité."));
C.push(H3("Boutique en ligne : mise en vente, achat et retrait automatique"));
C.push(...IMG("docs/img/uml-6-sequence-boutique.png", 16.5, "Séquence de la boutique : import d'un lot, commande, retrait après fraude"));
C.push(P("Ce diagramme montre les trois rôles de la boutique. Elle transforme chaque `BatchBottled` en produit (insertion idempotente). Lors d'une commande, elle vérifie de façon synchrone auprès de Fraud qu'aucune alerte n'existe, puis exécute une transaction SQL qui verrouille les produits (`SELECT ... FOR UPDATE`), décrémente le stock et enregistre la commande. Enfin, lorsqu'une fraude est détectée après la mise en vente, l'événement `FraudSuspected` retire le produit : toute nouvelle commande est refusée (HTTP 409)."));
C.push(H2("3.6 Règles de détection de fraude"));
C.push(...TABLE(["Règle", "Condition", "Exemple"], [
  ["RENDEMENT_IMPOSSIBLE", "Litres déclarés / kg d'olives > 0,25 L/kg (cumul de tous les pressages d'une récolte)", "300 L pour 500 kg"],
  ["ORIGINE_INCONNUE", "Huile, certificat ou lot rattaché à une récolte ou un pressage jamais déclaré", "Pressage d'une récolte inexistante"],
  ["SUR_EMBOUTEILLAGE", "Litres mis en bouteille > litres pressés (tolérance 2 %)", "250 L embouteillés pour 100 L pressés"],
], [2600, 4200, 2226], "Règles du service Fraud"));

// Chapitre 4
C.push(H1("4. Choix technologiques"));
const techs = [
  ["Python et FastAPI", "FastAPI est un framework web Python moderne et performant (asynchrone). Il valide automatiquement les données avec Pydantic et génère une documentation interactive (Swagger) sur `/docs`, ce qui facilite les tests et la démonstration."],
  ["Docker", "Chaque service est empaqueté dans une image contenant son code et ses dépendances. L'image est identique en développement et en production. Les images sont basées sur `python:3.12-slim` et s'exécutent avec un utilisateur non root."],
  ["Docker Compose", "Docker Compose décrit l'ensemble du système dans un seul fichier : les 8 services, leurs sidecars Dapr, Redis, PostgreSQL, Prometheus, Grafana et Zipkin. Une seule commande lance tout en local."],
  ["Kubernetes", "Kubernetes orchestre les conteneurs sur un cluster : il maintient le nombre d'instances voulu, redémarre les Pods défaillants, répartit la charge, met à l'échelle automatiquement (HPA) et effectue les mises à jour progressives. Nous utilisons minikube pour un cluster local."],
  ["Dapr", "Dapr (Distributed Application Runtime) fournit des briques de construction pour les microservices via un sidecar : publication/abonnement, gestion d'état, invocation de services, résilience. Le code ne dépend d'aucune technologie précise : remplacer Redis par Kafka ne demande que de modifier un fichier de configuration."],
  ["Redis", "Redis sert à la fois de bus d'événements (Redis Streams, avec des groupes de consommateurs qui conservent les messages non traités) et de magasin d'état clé/valeur."],
  ["PostgreSQL", "PostgreSQL est une base de données relationnelle. Elle est utilisée uniquement par la boutique, car le commerce exige des **transactions ACID** : décrémenter le stock et enregistrer la commande doivent réussir ou échouer ensemble. Le service y accède avec la librairie asynchrone asyncpg. C'est un exemple de **persistance polyglotte** : chaque service choisit le stockage adapté à son besoin."],
  ["Istio", "Istio est un service mesh : il injecte un proxy Envoy dans chaque Pod et gère le trafic réseau sans modifier le code (routage, retries, timeouts, chiffrement mTLS, répartition canary, télémétrie)."],
  ["Prometheus, Grafana, Kiali, Jaeger", "Prometheus collecte les métriques, Grafana les affiche dans des tableaux de bord, Kiali visualise le graphe du trafic du mesh et Jaeger/Zipkin affiche les traces distribuées d'une requête à travers les services."],
  ["PlantUML", "Les diagrammes UML et C4 sont écrits en texte (fichiers .puml) et versionnés avec le code, puis rendus en images."],
];
techs.forEach(([h, d]) => { C.push(H2(`4.${techs.findIndex(x => x[0] === h) + 1} ${h}`)); C.push(P(d)); });
C.push(H2("4.11 Complémentarité de Dapr et d'Istio"));
C.push(P("Dapr et Istio utilisent tous deux des sidecars, mais ils ne jouent pas le même rôle. **Dapr est une couche applicative** : il offre au développeur un modèle de programmation (événements, état, appel par nom logique). **Istio est une couche réseau** : il sécurise et pilote le trafic, sans que le code le sache. Dans OliveChain, Dapr gère la communication entre services, et Istio gère l'entrée du trafic, le chiffrement mTLS, le canary et la télémétrie. Le mTLS de Dapr est désactivé à l'installation pour éviter un double chiffrement."));

// Chapitre 5
C.push(H1("5. Réalisation"));
C.push(H2("5.1 Organisation du projet"));
C.push(...CODE([
  "olivechain/",
  "├── services/            un dossier par microservice (main.py, Dockerfile, requirements.txt)",
  "│   ├── shop/            boutique : API FastAPI + site web (static/ : HTML, CSS, JavaScript)",
  "│   └── common/          librairie partagée : client Dapr, création de l'application FastAPI",
  "├── docker-compose.yml   système complet en local",
  "├── dapr/compose/        composants Dapr pour Docker Compose",
  "├── k8s/",
  "│   ├── base/            namespace, ConfigMap, Secrets, Redis, PostgreSQL, HPA",
  "│   ├── dapr/            composants Dapr pour Kubernetes",
  "│   ├── services/        Deployment + Service de chaque microservice",
  "│   ├── istio/           Gateway, VirtualService, DestinationRules, PeerAuthentication",
  "│   └── demo/            Trace v2 et étapes du canary (10 %, 50 %, 100 %)",
  "├── monitoring/          configuration Prometheus et tableau de bord Grafana",
  "├── scripts/             script de démonstration et scripts de déploiement",
  "└── docs/                architecture, guide, scénario de soutenance, diagrammes",
]));
C.push(P(""));
C.push(H2("5.2 Les microservices FastAPI"));
C.push(P("Chaque service expose une API REST. Par exemple, le service Harvest expose `POST /harvests` (enregistrer une récolte), `GET /harvests` et `GET /harvests/{id}`. Les données d'entrée sont validées par des modèles Pydantic (quantité strictement positive, champs obligatoires). Chaque service expose aussi `/health` (liveness), `/ready` (readiness : le sidecar Dapr est prêt) et `/metrics` (métriques Prometheus)."));
C.push(...IMG("docs/screenshots/swagger.png", 15, "Documentation Swagger générée automatiquement par FastAPI (service Harvest)"));
C.push(H2("5.3 Intégration de Dapr"));
C.push(P("Le code n'utilise aucune librairie Redis et ne connaît l'adresse d'aucun autre service. Il appelle uniquement son sidecar Dapr sur `localhost:3500`, via une petite librairie commune (`olive_common.py`) :"));
C.push(...CODE([
  "POST /v1.0/publish/pubsub/oil                    -> publier un événement OilPressed",
  "POST /v1.0/state/statestore                      -> sauvegarder un état dans Redis",
  "GET  /v1.0/invoke/harvest/method/harvests/{id}   -> appeler le service harvest",
]));
C.push(P(""));
C.push(P("Les abonnements sont déclarés par chaque service via l'endpoint `GET /dapr/subscribe`, qui renvoie la liste des topics et la route à appeler. Dapr enveloppe chaque événement dans un **CloudEvent** et le livre en `POST` au service. Si le service répond par une erreur, Dapr relivre le message plus tard."));
C.push(P("Dapr livre les messages **au moins une fois** : un même événement peut arriver deux fois. Les abonnés sont donc **idempotents** : Fraud mémorise une clé par couple (règle, pressage) pour ne jamais lever deux fois la même alerte, et Notification ignore un identifiant d'événement déjà traité."));
C.push(...TABLE(["Composant Dapr", "Type", "Rôle"], [
  ["pubsub", "pubsub.redis", "Bus d'événements (Redis Streams), un groupe de consommateurs par service"],
  ["statestore", "state.redis", "État des services ; les clés sont préfixées par l'identifiant de l'application"],
  ["olivechain-resiliency", "Resiliency", "Retries exponentiels et circuit breaker sur les appels, retries infinis sur la livraison des événements"],
  ["olivechain-config", "Configuration", "Traces distribuées vers Zipkin/Jaeger, métriques activées"],
], [2600, 2000, 4426], "Composants Dapr"));
C.push(H2("5.4 Conteneurisation"));
C.push(P("Chaque service possède son Dockerfile. Les dépendances sont installées avant la copie du code, ce qui permet à Docker de réutiliser la couche en cache tant que `requirements.txt` ne change pas. L'application s'exécute avec un utilisateur non privilégié."));
C.push(...CODE([
  "FROM python:3.12-slim",
  "WORKDIR /app",
  "COPY harvest/requirements.txt .",
  "RUN pip install --no-cache-dir -r requirements.txt",
  "COPY common/ ./",
  "COPY harvest/ ./",
  "RUN useradd --uid 1000 --no-create-home appuser",
  "USER appuser",
  "CMD [\"uvicorn\", \"main:app\", \"--host\", \"0.0.0.0\", \"--port\", \"8000\"]",
]));
C.push(P(""));
C.push(P("Dans Docker Compose, chaque service est accompagné d'un conteneur `daprd` qui partage son espace réseau (`network_mode: service:<nom>`), reproduisant le fonctionnement d'un Pod Kubernetes."));
C.push(H2("5.5 Manifests Kubernetes"));
C.push(...TABLE(["Objet", "Fichier", "Rôle"], [
  ["Namespace", "base/00-namespace.yaml", "Isole l'application ; le label istio-injection active l'injection d'Envoy"],
  ["ConfigMap", "base/01-configmap.yaml", "URL publique des QR codes, seuils de fraude, niveau de log"],
  ["Secret", "base/02-secret.yaml", "Mot de passe Redis, lu par les composants Dapr"],
  ["Deployment, Service, PVC", "base/03-redis.yaml", "Redis avec stockage persistant (1 Gi, AOF activé)"],
  ["HorizontalPodAutoscaler", "base/04-hpa.yaml", "Harvest 2 à 5 Pods, Mill et Fraud 2 à 4 Pods, Shop 1 à 3 Pods, cible 60 % CPU"],
  ["Secret, PVC, Deployment, Service", "base/05-postgres.yaml", "PostgreSQL de la boutique (1 Gi, stratégie Recreate, port tcp-postgres pour Istio)"],
  ["Deployment + Service", "services/*.yaml", "Annotations Dapr, probes, ressources, stratégie RollingUpdate"],
], [2400, 2500, 4126], "Objets Kubernetes"));
C.push(P("Chaque Deployment applicatif porte les annotations Dapr (`dapr.io/enabled`, `dapr.io/app-id`, `dapr.io/app-port`), des requêtes et limites de ressources (nécessaires à l'HPA), une **liveness probe** et une **readiness probe**, et une stratégie `RollingUpdate` avec `maxUnavailable: 0` : un nouveau Pod doit être prêt avant qu'un ancien soit arrêté."));
C.push(H2("5.6 Configuration Istio"));
C.push(...TABLE(["Ressource", "Rôle"], [
  ["Gateway", "Point d'entrée HTTP unique du cluster (port 80)"],
  ["VirtualService", "Routes /api/<service>/ vers chaque service, /boutique vers Shop et / vers Trace ; timeouts et retries automatiques ; poids v1/v2 pour le canary"],
  ["DestinationRule", "mTLS ISTIO_MUTUAL, pool de connexions, circuit breaker (outlierDetection), sous-ensembles v1 et v2 de Trace"],
  ["PeerAuthentication", "mTLS STRICT : les Pods n'acceptent que du trafic chiffré et authentifié"],
], [2600, 6426], "Ressources Istio"));
C.push(H2("5.7 Interfaces utilisateur"));
C.push(P("Le service Trace sert deux pages web : un **tableau de bord** listant les lots (avec leur QR code et leur statut), les alertes de fraude et les notifications, et la **page consommateur** affichée au scan du QR code."));
C.push(...IMG("docs/screenshots/dashboard.png", 15.5, "Tableau de bord : lots, QR codes, alertes et notifications"));
C.push(new Table({ width: { size: PAGE_W, type: WidthType.DXA }, columnWidths: [4513, 4513], rows: [new TableRow({ children: ["docs/screenshots/scan-authentique.png", "docs/screenshots/scan-fraude.png"].map(f => {
  const buf = fs.readFileSync(path.join(ROOT, f)); const w = buf.readUInt32BE(16), h = buf.readUInt32BE(20);
  return new TableCell({ width: { size: 4513, type: WidthType.DXA }, borders: { top: { style: BorderStyle.NONE, size: 0, color: "FFFFFF" }, bottom: { style: BorderStyle.NONE, size: 0, color: "FFFFFF" }, left: { style: BorderStyle.NONE, size: 0, color: "FFFFFF" }, right: { style: BorderStyle.NONE, size: 0, color: "FFFFFF" } },
    children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [new ImageRun({ type: "png", data: buf, transformation: { width: 200, height: Math.round(200 * h / w) } })] })] });
}) })] }));
figNo++;
C.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 60, after: 200 }, children: [t(`Figure ${figNo} : page consommateur, lot authentique (à gauche) et lot bloqué pour fraude (à droite)`, { italics: true, size: 20, color: "555555" })] }));

C.push(H2("5.8 La boutique en ligne (service Shop)"));
C.push(P("Le huitième microservice, **Shop**, est une véritable boutique de vente d'huile d'olive. Le même conteneur sert l'API REST (`/boutique/api/...`) et le site web (`/boutique/`), écrit en HTML, CSS et JavaScript sans framework. Les bouteilles sont dessinées en SVG avec une couleur et une étiquette propres à chaque variété, et une hauteur selon la contenance."));
C.push(...IMG("docs/screenshots/boutique-accueil.png", 13, "Page d'accueil de la boutique : catalogue alimenté par les lots, produits retirés grisés"));
C.push(P("Fonctionnement :"));
C.push(B("**Catalogue automatique** : Shop s'abonne au topic `batch`. Pour chaque `BatchBottled`, il demande l'origine à Harvest et l'acidité à Lab (Service Invocation), calcule le prix selon la catégorie (28 DT/L en extra vierge) et la contenance, et insère le produit dans PostgreSQL avec un stock égal au nombre de bouteilles."));
C.push(B("**Fiche produit** : variété, région, verger, producteur, acidité, date de récolte, **QR code du lot** (servi par Batch) et frise du parcours de la bouteille (données de Trace)."));
C.push(B("**Panier et commande** : le panier est conservé dans le navigateur ; la commande (paiement simulé à la livraison) est validée par une transaction SQL et publie `OrderPlaced`, que Notification transmet à la préparation."));
C.push(B("**Retrait automatique** : sur `FraudSuspected`, les produits du pressage passent au statut RETIRE. Le catalogue se rafraîchit toutes les 8 secondes : la bouteille devient grise sous les yeux du client et ne peut plus être achetée."));
C.push(...IMG("docs/screenshots/boutique-produit.png", 15, "Fiche produit : caractéristiques, QR code à scanner et parcours de la bouteille"));
C.push(...IMG("docs/screenshots/boutique-panier.png", 14, "Panier et récapitulatif de commande (livraison offerte dès 100 DT)"));
C.push(...IMG("docs/screenshots/boutique-retire.png", 14, "Produit retiré de la vente après la détection d'une fraude sur son lot"));

// Chapitre 6
C.push(H1("6. Déploiement"));
C.push(H2("6.1 Déploiement local avec Docker Compose"));
C.push(P("En local, le système complet (8 services, 8 sidecars Dapr, Redis, PostgreSQL, Prometheus, Grafana et Zipkin, soit 21 conteneurs) se lance avec une seule commande :"));
C.push(...CODE(["docker compose up -d --build", "python scripts/demo.py normal"]));
C.push(P(""));
C.push(P("Dans ce mode, la résolution des noms entre sidecars Dapr se fait par mDNS sur le réseau Docker. Chaque service est aussi exposé sur un port de la machine (8001 à 8006, 8080 pour Trace et 8090 pour la boutique), ce qui permet de tester chaque API indépendamment."));
C.push(H2("6.2 Déploiement sur Kubernetes"));
C.push(P("Le déploiement sur cluster suit les étapes ci-dessous (environnement : Windows 11, Docker Desktop, minikube 1.39 avec Kubernetes 1.31, Istio 1.23, Dapr 1.19) :"));
[["Démarrer le cluster", "minikube start --driver=docker --kubernetes-version=v1.31.0 --cpus 4 --memory 6144", "minikube addons enable metrics-server"],
 ["Installer Istio et ses addons", "istioctl install --set profile=demo -y", "kubectl apply -f <istio>/samples/addons"],
 ["Installer Dapr dans le cluster", "dapr init -k --enable-mtls=false --wait"],
 ["Construire les images et les charger dans minikube", "docker compose build", "minikube image load olivechain/<service>:1.0", "minikube image load postgres:16-alpine"],
 ["Déployer l'application", "kubectl apply -f k8s/base/ -f k8s/dapr/ -f k8s/services/ -f k8s/istio/"],
 ["Accéder à l'application", "kubectl -n istio-system port-forward svc/istio-ingressgateway 8080:80"],
].forEach(([title, ...cmds], i) => { C.push(P(`**Étape ${i + 1} : ${title}**`, { spacing: { before: 120, after: 40 } })); C.push(...CODE(cmds)); });
C.push(P(""));
C.push(P("Une fois déployé, chaque Pod applicatif contient **trois conteneurs** (statut `3/3 Running`) : l'application, le sidecar Dapr injecté par l'opérateur Dapr et le proxy Envoy injecté par Istio. Les Pods Redis et PostgreSQL en contiennent deux (pas de sidecar Dapr)."));
C.push(...IMG("docs/img/uml-5-deployment.png", 16.5, "Diagramme de déploiement sur Kubernetes"));
C.push(...CODE([
  "NAME                            READY   STATUS    RESTARTS",
  "batch-58c66d6b66-9cpzf          3/3     Running   0",
  "fraud-6b7858fd48-2l2bv          3/3     Running   0",
  "harvest-6f859c489f-js5xv        3/3     Running   0",
  "lab-5845c8b78c-9tp84            3/3     Running   0",
  "mill-6556b99979-pnj9h           3/3     Running   0",
  "notification-7dc5bdb9b5-rfk9n   3/3     Running   0",
  "postgres-6d9f7c5b8-k2m4x        2/2     Running   0",
  "redis-849557c49-xvq8z           2/2     Running   0",
  "shop-7b8c9d6f5-h3q8w            3/3     Running   0",
  "trace-c944b7695-dg9xp           3/3     Running   0",
]));
C.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 60, after: 200 }, children: [t("Extrait de « kubectl -n olivechain get pods » sur le cluster", { italics: true, size: 20, color: "555555" })] }));

// Chapitre 7
C.push(H1("7. Administration et exploitation"));
C.push(H2("7.1 Observabilité"));
C.push(P("Trois types de données sont collectés :"));
C.push(B("**Métriques** : chaque service expose sur `/metrics` les métriques HTTP (requêtes, latence, codes de retour) et des **métriques métier** : kilos d'olives récoltés par région, litres pressés, bouteilles produites, alertes par règle, lots bloqués, événements publiés par topic, et pour la boutique : commandes, chiffre d'affaires, produits en vente et produits retirés. Les sidecars Dapr exposent leurs propres métriques."));
C.push(B("**Traces distribuées** : Dapr propage un identifiant de trace à chaque appel et envoie les spans à Zipkin (Compose) ou Jaeger (Kubernetes)."));
C.push(B("**Logs** : consultables avec `docker compose logs` ou `kubectl logs`."));
C.push(...IMG("docs/screenshots/grafana.png", 15.5, "Tableau de bord Grafana « OliveChain - Vue d'ensemble »"));
C.push(...IMG("docs/screenshots/zipkin.png", 14, "Traces distribuées des appels Dapr dans Zipkin"));
C.push(P("Sur Kubernetes, **Kiali** affiche l'état du mesh : il confirme que le mTLS est actif sur le namespace et que les applications sont en bonne santé, et dessine le graphe du trafic entre services en temps réel."));
C.push(...IMG("docs/screenshots/kiali-overview.png", 15.5, "Vue d'ensemble Kiali : mTLS activé et applications en bonne santé dans le namespace olivechain"));
C.push(H2("7.2 Mise à l'échelle automatique (HPA)"));
C.push(P("Pendant la saison de récolte, le nombre de déclarations explose. L'HorizontalPodAutoscaler surveille l'utilisation CPU moyenne des Pods et ajoute des instances au-delà de 60 % de la ressource demandée. Une fenêtre de stabilisation évite de retirer des Pods trop vite si la charge revient : Kubernetes « monte vite et descend lentement »."));
C.push(H2("7.3 Mises à jour sans interruption (rolling update)"));
C.push(P("Une nouvelle version du service Fraud est déployée Pod par Pod. Grâce à `maxUnavailable: 0` et à la readiness probe, il y a toujours au moins un Pod prêt pour traiter le trafic. En cas de problème, `kubectl rollout undo` revient immédiatement à la version précédente."));
C.push(...CODE(["kubectl -n olivechain set env deploy/fraud APP_VERSION=v1.1 MAX_YIELD=0.24", "kubectl -n olivechain rollout status deploy/fraud", "kubectl -n olivechain rollout undo deploy/fraud"]));
C.push(P(""));
C.push(H2("7.4 Déploiement canary avec Istio"));
C.push(P("Une nouvelle version du service Trace (v2, qui affiche des indicateurs supplémentaires) est déployée à côté de la v1. Istio lui envoie d'abord 10 % du trafic, puis 50 %, puis 100 %, en modifiant seulement les poids du VirtualService. Le retour arrière est instantané."));
C.push(P("Le canary est appliqué à Trace plutôt qu'à Fraud, car Istio répartit le trafic **HTTP** entre versions. Or Fraud reçoit essentiellement des **événements** via Dapr, qu'Istio ne peut pas répartir en pourcentages. Pour Fraud, nous utilisons donc le rolling update de Kubernetes."));
C.push(H2("7.5 Résilience"));
C.push(B("Kubernetes redémarre automatiquement un Pod défaillant (liveness probe) et recrée un Pod supprimé."));
C.push(B("Redis Streams conserve les événements non acquittés dans le groupe de consommateurs de chaque service : si Fraud est arrêté, les événements l'attendent et sont traités à son redémarrage."));
C.push(B("La politique de résilience Dapr applique des retries et un circuit breaker aux appels entre services ; Istio applique des retries et un circuit breaker au trafic HTTP."));
C.push(B("L'expédition d'un lot effectue un contrôle synchrone auprès de Fraud : même si l'événement de fraude est en retard, un lot suspect ne peut pas partir."));
C.push(H2("7.6 Sécurité"));
C.push(B("**mTLS STRICT** (PeerAuthentication) : tout le trafic entre Pods est chiffré et authentifié par des certificats émis par Istio. Un Pod extérieur au mesh ne peut pas appeler les services."));
C.push(B("**Secrets** : le mot de passe Redis est stocké dans un Secret Kubernetes et lu par les composants Dapr, jamais écrit dans le code."));
C.push(B("**Images non root** et requêtes/limites de ressources sur chaque conteneur."));
C.push(B("**Point d'entrée unique** : seule la gateway Istio est exposée ; les services restent internes au cluster."));

// Chapitre 8
C.push(H1("8. Tests et résultats"));
C.push(P("Les scénarios suivants ont été exécutés avec le script `scripts/demo.py`, d'abord sous Docker Compose, puis sur le cluster Kubernetes avec Istio et Dapr."));
C.push(...TABLE(["Scénario", "Résultat attendu", "Résultat obtenu"], [
  ["Parcours normal : 500 kg, 100 L, analyse, 100 bouteilles, expédition", "Lot expédié, page « huile authentique »", "Conforme (Compose et Kubernetes)"],
  ["Moulin fraudeur : 500 kg, 300 L", "Alerte RENDEMENT_IMPOSSIBLE, embouteillage refusé (HTTP 409)", "Conforme : alerte levée en moins d'une seconde"],
  ["Sur-embouteillage : 250 L embouteillés pour 100 L pressés", "Alerte SUR_EMBOUTEILLAGE, lots bloqués", "Conforme : les deux lots passent en BLOCKED"],
  ["Résilience : Fraud arrêté pendant une fraude", "Lot créé, puis bloqué au redémarrage de Fraud", "Conforme : événements rattrapés depuis Redis"],
  ["Autoscaling : charge de 120 s via la gateway", "Augmentation du nombre de Pods Harvest", "Harvest 2 → 7 Pods (CPU 210 %), Fraud 2 → 3 Pods, retour à 2 après la charge"],
  ["Canary Istio 10 % puis 50 %", "Répartition proche des poids configurés", "10 % : 2 requêtes v2 sur 50 ; 50 % : 24 v2 / 26 v1"],
  ["Rolling update de Fraud", "Nouvelle version sans coupure, puis retour arrière", "v1.1 déployée (seuil 0,24), puis rollback réussi"],
  ["mTLS", "Trafic chiffré dans le namespace", "Kiali : « mTLS is enabled for this namespace »"],
  ["Boutique : catalogue (4 variétés, 4 régions)", "4 produits créés automatiquement à partir des lots", "Conforme : prix et stock corrects (ex. Chetoui 75 cl à 23,40 DT, stock 100)"],
  ["Boutique : commande de 5 bouteilles", "Stock décrémenté, commande enregistrée, OrderPlaced notifié", "Conforme : stock 30 → 28 et 120 → 117, notification « Préparation »"],
  ["Boutique : achat au-delà du stock ou d'un produit retiré", "Commande refusée (HTTP 409)", "Conforme : « Stock insuffisant » et « retiré de la vente »"],
  ["Boutique : fraude sur un lot déjà en vente", "Produit retiré automatiquement", "Conforme : statut RETIRE en moins de 2 secondes, bouteille grisée sur le site"],
], [3100, 3000, 2926], "Scénarios de test et résultats"));
C.push(P("On remarque que l'HPA a aussi augmenté le nombre de Pods **Fraud**, alors que ce service ne reçoit aucune requête HTTP : chaque récolte publie un événement que Fraud doit traiter. La charge se propage donc par le bus d'événements, ce qui illustre bien le fonctionnement d'une architecture événementielle."));

// Chapitre 9
C.push(H1("9. Difficultés rencontrées et solutions"));
C.push(...TABLE(["Difficulté", "Cause", "Solution"], [
  ["Après redémarrage de Fraud sous Compose, les événements n'étaient plus traités", "Le sidecar Dapr partage le réseau du conteneur ; redémarré seul, le service obtient un nouveau réseau et le sidecar reste sur l'ancien", "Arrêter et redémarrer le service et son sidecar ensemble (commandes panne / reprise du script)"],
  ["Erreur ERR_DIRECT_INVOKE entre services sur Kubernetes", "Istio intercepte le canal interne entre sidecars Dapr (gRPC, port 50002)", "Exclure le port 50002 d'Envoy par annotations ; en production, réactiver le mTLS de Dapr pour ce canal"],
  ["minikube docker-env inutilisable sous Windows", "minikube utilise le runtime containerd", "Construire les images avec Docker Desktop puis minikube image load"],
  ["Saturation du cluster pendant le test de charge", "Index des identifiants stocké dans une seule clé Redis qui grossissait sans limite ; HPA trop généreux pour 4 CPU", "Index limité aux 500 derniers éléments ; maximums de l'HPA adaptés au cluster"],
  ["Lot créé juste avant l'arrivée de l'alerte", "Cohérence à terme des systèmes asynchrones", "Revérification du blocage à chaque lecture et contrôle synchrone avant l'expédition"],
  ["Compatibilité des versions", "Istio 1.23 ne supporte pas les versions trop récentes de Kubernetes", "Fixer Kubernetes 1.31 au démarrage de minikube"],
], [2800, 3100, 3126], "Difficultés et solutions"));

// Conclusion
C.push(H1("Conclusion et perspectives"));
C.push(P("Ce projet nous a permis de concevoir, déployer et administrer une application cloud native complète. OliveChain répond à un problème réel de la filière oléicole tunisienne : garantir l'origine et la qualité de l'huile et détecter automatiquement les fraudes sur les volumes."));
C.push(P("Sur le plan technique, nous avons mis en œuvre une architecture de huit microservices FastAPI, dont une boutique en ligne adossée à PostgreSQL, conteneurisés avec Docker et orchestrés par Kubernetes. Dapr a simplifié la communication par événements, la gestion d'état et l'invocation de services, en rendant le code indépendant de l'infrastructure. Istio a apporté la sécurité du trafic (mTLS), le contrôle du routage (retries, canary) et l'observabilité, sans modifier le code. Les tests ont validé la détection de fraude, la résilience aux pannes, l'autoscaling, les mises à jour sans coupure et le déploiement canary."));
C.push(P("Plusieurs évolutions sont envisageables :"));
C.push(B("une chaîne **CI/CD** (GitHub Actions) qui teste, construit et publie les images, puis déploie automatiquement avec Argo CD (GitOps) ;"));
C.push(B("le passage sur un **cluster managé** (AKS, GKE, EKS) avec HTTPS sur la gateway (cert-manager) et un Redis managé ;"));
C.push(B("la gestion des secrets avec **Vault** ou Sealed Secrets ;"));
C.push(B("généraliser la **base de données par service** (déjà en place pour la boutique avec PostgreSQL) à tous les services ;"));
C.push(B("un **paiement en ligne** réel (passerelle de paiement tunisienne) et un suivi de livraison pour la boutique ;"));
C.push(B("des règles de fraude plus fines (rendement selon la variété et la région, détection d'anomalies par apprentissage automatique) ;"));
C.push(B("une **application mobile** de scan et un registre partagé entre acteurs (éventuellement une blockchain) pour renforcer la confiance."));

// Annexes
C.push(H1("Annexes"));
C.push(H2("A. Commandes utiles d'administration"));
C.push(...TABLE(["Commande", "Usage"], [
  ["kubectl -n olivechain get pods,svc,hpa", "État des Pods, Services et autoscalers"],
  ["kubectl -n olivechain logs -l app=fraud -c fraud -f", "Logs du service Fraud"],
  ["kubectl -n olivechain logs <pod> -c daprd", "Logs du sidecar Dapr"],
  ["kubectl -n olivechain describe pod <pod>", "Détails et événements d'un Pod"],
  ["kubectl -n olivechain rollout history deploy/fraud", "Historique des versions"],
  ["kubectl -n olivechain get components,configurations", "Objets Dapr"],
  ["kubectl -n olivechain get gateway,virtualservice,destinationrule", "Objets Istio"],
  ["istioctl dashboard kiali | grafana | jaeger", "Ouvrir les outils d'observabilité"],
  ["dapr status -k", "État du plan de contrôle Dapr"],
  ["minikube stop / minikube start", "Arrêter et reprendre le cluster"],
], [5000, 4026], "Commandes d'administration"));
C.push(H2("B. Topics et événements"));
C.push(...TABLE(["Topic", "Événement", "Producteur", "Consommateurs"], [
  ["harvest", "HarvestRecorded", "harvest", "fraud, notification"],
  ["oil", "OilPressed", "mill", "fraud, notification"],
  ["quality", "QualityCertified", "lab", "fraud, notification"],
  ["batch", "BatchBottled", "batch", "fraud, shop, notification"],
  ["shipment", "ShipmentSent", "batch", "shop, notification"],
  ["fraud", "FraudSuspected", "fraud", "batch, mill, shop, notification"],
  ["order", "OrderPlaced", "shop", "notification"],
], [1600, 2400, 1800, 3226], "Topics Dapr Pub/Sub"));
C.push(H2("C. Glossaire"));
[["CloudEvent", "Format standard d'enveloppe d'événement utilisé par Dapr."], ["HPA", "HorizontalPodAutoscaler : ajuste automatiquement le nombre de Pods."], ["mTLS", "TLS mutuel : le client et le serveur s'authentifient par certificat."], ["Pod", "Plus petite unité déployable de Kubernetes, regroupant un ou plusieurs conteneurs."], ["Service mesh", "Couche d'infrastructure qui gère la communication entre services (ici Istio)."], ["Sidecar", "Conteneur auxiliaire placé à côté de l'application dans le même Pod (daprd, istio-proxy)."], ["Canary", "Déploiement progressif d'une nouvelle version sur une fraction du trafic."], ["Idempotence", "Propriété d'une opération qui produit le même résultat si elle est répétée."]]
  .forEach(([k, v]) => C.push(B(`**${k}** : ${v}`)));

// ---------- document ----------
const doc = new Document({
  features: { updateFields: true },
  creator: "Asma", title: "Rapport OliveChain", description: "Rapport de projet OliveChain",
  styles: {
    default: { document: { run: { font: FONT, size: 22 } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 34, bold: true, color: OLIVE }, paragraph: { spacing: { before: 240, after: 200 }, keepNext: true, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 28, bold: true, color: "333333" }, paragraph: { spacing: { before: 280, after: 120 }, keepNext: true, outlineLevel: 1 } },
      { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 24, bold: true, italics: true, color: "555555" }, paragraph: { spacing: { before: 200, after: 80 }, keepNext: true, outlineLevel: 2 } },
    ],
  },
  numbering: { config: [
    { reference: "bullets", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 720, hanging: 360 } } } },
      { level: 1, format: LevelFormat.BULLET, text: "–", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 1440, hanging: 360 } } } }] },
    { reference: "num", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 720, hanging: 360 } } } }] },
  ] },
  sections: [
    { properties: { page: { margin: { top: 1418, bottom: 1418, left: 1440, right: 1440 } } }, children: cover },
    { properties: { page: { margin: { top: 1418, bottom: 1418, left: 1440, right: 1440 } } },
      headers: { default: new Header({ children: [new Paragraph({ alignment: AlignmentType.RIGHT, children: [t("OliveChain – Services et administration des réseaux", { size: 18, color: "888888" })] })] }) },
      footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ children: [PageNumber.CURRENT], font: FONT, size: 18 })] })] }) },
      children: C },
  ],
});
Packer.toBuffer(doc).then(b => { fs.writeFileSync(path.join(__dirname, "Rapport_OliveChain.docx"), b); console.log("ok"); });
