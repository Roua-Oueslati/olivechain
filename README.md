# 🫒 OliveChain

**Déploiement d'un CRM cloud native basé sur une architecture microservices.**

![FastAPI](https://img.shields.io/badge/FastAPI-9%20microservices-009688?logo=fastapi&logoColor=white)
![Dapr](https://img.shields.io/badge/Dapr-Pub%2FSub%20%7C%20State%20%7C%20Resiliency-0D2192?logo=dapr&logoColor=white)
![Kubernetes](https://img.shields.io/badge/Kubernetes-HPA%20%7C%20probes%20%7C%20PVC-326CE5?logo=kubernetes&logoColor=white)
![Istio](https://img.shields.io/badge/Istio-mTLS%20%7C%20canary-466BB0?logo=istio&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-boutique%20%26%20CRM-4169E1?logo=postgresql&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-State%20Store%20%7C%20Streams-DC382D?logo=redis&logoColor=white)
![Docker](https://img.shields.io/badge/Docker%20Compose-2496ED?logo=docker&logoColor=white)
![Observabilité](https://img.shields.io/badge/Prometheus%20%7C%20Grafana%20%7C%20Kiali%20%7C%20Zipkin-observabilit%C3%A9-orange)

Le CRM (gestion de la relation client) de la filière oléicole tunisienne : fiches clients, historique d'achats, fidélité, segmentation, rappels produits, boutique en ligne, et traçabilité de chaque bouteille de l'arbre à la table.
Projet du module *Services et administration des réseaux* : déployer et administrer une application cloud native à base de microservices.

Le **CRM** est porté par le 9e microservice, **customer** : à chaque commande de la boutique (événement `OrderPlaced`), il crée ou met à jour la fiche du client, crédite ses points de fidélité (1 DT = 1 point) et recalcule son segment (prospect, nouveau, régulier, fidèle, VIP). Si un lot déjà vendu est ensuite bloqué pour fraude, il retrouve les clients concernés et les met dans la liste « à contacter ». Tableau de bord : `/crm`.

![CRM clients](docs/screenshots/crm-dashboard.png)

Chaque bouteille porte un QR code. En le scannant, le consommateur voit le parcours complet : verger, moulin, analyse du laboratoire, embouteillage, expédition. Un service de détection de fraude surveille les volumes déclarés et **bloque automatiquement** les lots suspects (huile coupée, faux rendement, origine inconnue).

Une **vraie boutique en ligne** (8e microservice, base PostgreSQL) vend les bouteilles : chaque lot embouteillé devient automatiquement un produit, le client commande, le stock baisse, et si une fraude est détectée le produit est **retiré de la vente en direct**.

![Boutique en ligne OliveChain](docs/screenshots/boutique-accueil.png)

| Fiche produit avec QR code | Page consommateur (lot authentique) | Page consommateur (lot bloqué) |
|---|---|---|
| ![](docs/screenshots/boutique-produit.png) | ![](docs/screenshots/scan-authentique.png) | ![](docs/screenshots/scan-fraude.png) |

---

## Sommaire

- [Ce que le projet couvre](#1-ce-que-le-projet-couvre)
- [Les microservices](#2-les-microservices)
- [Lancer en local avec Docker Compose](#3-lancer-en-local-avec-docker-compose)
- [Déployer sur Kubernetes (minikube + Istio + Dapr)](#4-déployer-sur-kubernetes-minikube--istio--dapr)
- [Arborescence](#5-arborescence)
- [Documentation et diagrammes](#documentation-et-diagrammes)
- [Sécurité et bonnes pratiques](#sécurité-et-bonnes-pratiques)

---

## 1. Ce que le projet couvre

| Exigence du cours | Où la trouver |
|---|---|
| CRM cloud native | `services/customer/` : fiches clients, historique, fidélité, segments, interactions, rappels produits, pages `/crm` |
| Architecture microservices | 9 services indépendants dans `services/`, chacun avec ses propres données |
| Python FastAPI | `services/*/main.py` (documentation Swagger sur `/docs`) |
| Docker | Un `Dockerfile` par service, image non-root |
| Docker Compose | `docker-compose.yml` : tout le système en une commande |
| Dapr Pub/Sub | 8 topics : `harvest`, `oil`, `quality`, `batch`, `shipment`, `fraud`, `order`, `customer` (Redis Streams) |
| Dapr Service Invocation | Mill → Harvest, Lab → Mill, Batch → Lab/Mill/Fraud, Trace → tous, Shop → Harvest/Lab/Batch/Trace/Fraud/Customer, Trace → Customer |
| Base de données relationnelle | PostgreSQL pour la boutique (une base par microservice, transactions ACID, `SELECT ... FOR UPDATE`) |
| Dapr State Store | Redis, une clé préfixée par service (`dapr/`, `k8s/dapr/`) |
| Dapr Resiliency | Retries et circuit breaker (`resiliency.yaml`) |
| Kubernetes | `k8s/` : Namespace, Deployments, Services, ConfigMap, Secret, PVC, HPA, probes |
| Istio | `k8s/istio/` : Gateway, routage, retries, timeouts, mTLS STRICT, circuit breaker ; canary dans `k8s/demo/` |
| Observabilité | Prometheus + Grafana (tableau de bord fourni), Zipkin/Jaeger, Kiali |
| UML | Cas d'utilisation, séquences (normal, fraude, boutique), classes, déploiement : `docs/img/` |
| C4 | Contexte, Conteneurs, Composants (Fraud) : `docs/img/` |

Les explications d'architecture sont dans [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) et le déroulé de la soutenance dans [docs/SOUTENANCE.md](docs/SOUTENANCE.md).
Le guide pas à pas du jour de la soutenance (chaque commande et quoi dire) : [docs/JOUR-J-SOUTENANCE.md](docs/JOUR-J-SOUTENANCE.md).

## 2. Les microservices

| Service | Rôle | Publie | S'abonne à |
|---|---|---|---|
| **harvest** | L'agriculteur déclare sa récolte (kg, région, variété) | `HarvestRecorded` | |
| **mill** | Le moulin déclare le volume d'huile pressé | `OilPressed` | `fraud` |
| **lab** | Le laboratoire certifie : extra vierge, vierge ou lampante | `QualityCertified` | |
| **batch** | Lots de bouteilles, QR codes, expédition | `BatchBottled`, `ShipmentSent` | `fraud` |
| **fraud** | Vérifie la cohérence des volumes, bloque les lots | `FraudSuspected` | `harvest`, `oil`, `quality`, `batch` |
| **trace** | Reconstruit l'historique d'une bouteille, pages web | | |
| **notification** | Prévient les acteurs (et l'ONH en cas de fraude), le service client et le marketing | | tous |
| **shop** | Boutique en ligne : site web, catalogue, panier, commandes, stock (PostgreSQL), espace fidélité | `OrderPlaced` | `batch`, `fraud`, `shipment` |
| **customer** | **CRM** : fiches clients, historique d'achats, fidélité, segments, interactions, rappels produits, pages `/crm` | `CustomerCreated`, `CustomerSegmentChanged`, `CustomerRecallRequired` | `order`, `fraud` |

**Règles de fraude** (`services/fraud/main.py`) :
- `RENDEMENT_IMPOSSIBLE` : plus de 0,25 L d'huile par kg d'olives (500 kg donnent environ 100 L).
- `ORIGINE_INCONNUE` : huile ou lot issu d'une récolte ou d'un pressage jamais déclaré.
- `SUR_EMBOUTEILLAGE` : plus de litres mis en bouteille que de litres pressés.

## 3. Lancer en local avec Docker Compose

Prérequis : Docker Desktop (ou Docker + Compose v2), Python 3.10+ pour le script de démo.

```bash
docker compose up -d --build        # 1re fois : 3 à 5 minutes
python scripts/demo.py normal       # parcours complet d'une bouteille
python scripts/demo.py fraud        # moulin fraudeur : 500 kg -> 300 L
python scripts/demo.py overbottle   # embouteilleur qui ajoute de l'huile
python scripts/demo.py panne fraud    # résilience : arrêter Fraud, puis lancer "fraud"…
python scripts/demo.py reprise fraud  # …et redémarrer Fraud : les événements en attente sont traités
python scripts/demo.py catalogue    # remplit la boutique : Chemlali (Sfax), Chetoui (Béja), Zarrazi (Gabès), Oueslati (Kairouan)
python scripts/demo.py acheter      # une commande en ligne : le stock baisse dans PostgreSQL
python scripts/demo.py retrait      # un produit en vente devient frauduleux : la boutique le retire toute seule
python scripts/demo.py crm          # CRM : 3 clients commandent -> fiches, points de fidélité, segments
python scripts/demo.py rappel       # CRM : un client a acheté un lot ensuite bloqué -> « client à contacter »
```

| Adresse | Contenu |
|---|---|
| http://localhost:8080 | Tableau de bord (lots + QR codes, alertes, notifications) |
| http://localhost:8080/scan/{lot} | Page affichée au scan du QR code |
| **http://localhost:8090/boutique/** | **Boutique en ligne** (catalogue, fiche produit + QR code, panier, commande) |
| http://localhost:8090/docs | Swagger de la boutique |
| **http://localhost:8007/crm** | **CRM clients** (indicateurs, segments, liste et fiches clients, rappels produits) ; aussi via http://localhost:8080/crm |
| http://localhost:8007/docs | Swagger du CRM (clients, interactions, rappels, statistiques) |
| http://localhost:8090/boutique/#/fidelite | Espace fidélité du client dans la boutique |
| http://localhost:8001/docs ... 8006/docs | Swagger de chaque service (harvest 8001, mill 8002, lab 8003, batch 8004, fraud 8005, notification 8006) |
| http://localhost:3000 | Grafana, tableau de bord « OliveChain - Vue d'ensemble » |
| http://localhost:9090 | Prometheus |
| http://localhost:9411 | Zipkin (traces distribuées des appels Dapr) |

Arrêter : `docker compose down` (ajouter `-v` pour effacer les données Redis et PostgreSQL).

Pour scanner les QR codes avec un téléphone (sous Windows) : `powershell -ExecutionPolicy Bypass -File scripts\scan-telephone.ps1` (ajouter `-Kubernetes` pour minikube). Le script met l'IP Wi-Fi du PC dans les QR codes et ouvre le pare-feu. À la main : `TRACE_PUBLIC_URL=http://192.168.x.x:8080` dans `.env`, puis `docker compose up -d`. Détails : [docs/MISE-A-JOUR-BOUTIQUE.md](docs/MISE-A-JOUR-BOUTIQUE.md).

## 4. Déployer sur Kubernetes (minikube + Istio + Dapr)

Prérequis : minikube, kubectl, [istioctl](https://istio.io/latest/docs/setup/getting-started/#download) 1.23+, [dapr CLI](https://docs.dapr.io/getting-started/install-dapr-cli/) 1.14+. Prévoir 4 CPU et 8 Go de RAM pour minikube.

```bash
./scripts/k8s-deploy.sh
```

Le script fait, dans l'ordre :
1. `minikube start` et active `metrics-server` (requis par l'HPA) ;
2. installe Istio (profil demo) et ses addons Prometheus, Grafana, Kiali, Jaeger ;
3. installe Dapr avec `dapr init -k --enable-mtls=false` (c'est Istio qui chiffre) ;
4. construit les images dans le Docker de minikube ;
5. applique `k8s/base`, `k8s/dapr`, `k8s/services`, `k8s/istio`.

Ensuite :
```bash
kubectl -n istio-system port-forward --address 0.0.0.0 svc/istio-ingressgateway 8080:80
GATEWAY=http://localhost:8080 python scripts/demo.py normal
istioctl dashboard kiali      # graphe du trafic entre services
istioctl dashboard grafana    # importer monitoring/grafana/dashboards/olivechain.json
```

Via la gateway, les API sont sous `/api/<service>/` (ex. `POST /api/harvest/harvests`, `GET /api/customer/customers`), la boutique sous `/boutique/`, le CRM sous `/crm` et le tableau de bord sous `/`.

## 5. Arborescence

```
olivechain/
├── services/            code des microservices (un dossier = un service + Dockerfile)
│   ├── shop/            boutique : API + site web (static/ : HTML, CSS, JS)
│   ├── customer/        CRM : fiches clients, fidélité, segments, rappels, pages /crm
│   └── common/          client Dapr et création de l'app FastAPI, partagés
├── docker-compose.yml   système complet en local (services + sidecars Dapr + observabilité)
├── dapr/compose/        composants Dapr pour Docker Compose
├── k8s/
│   ├── base/            namespace, ConfigMap, Secrets, Redis, PostgreSQL, HPA
│   ├── dapr/            composants Dapr pour Kubernetes
│   ├── services/        Deployment + Service de chaque microservice
│   ├── istio/           Gateway, VirtualService, DestinationRules, mTLS
│   └── demo/            trace v2 et étapes du canary (10 %, 50 %, 100 %)
├── monitoring/          Prometheus et Grafana (tableau de bord provisionné)
├── scripts/             demo.py, k8s-deploy.sh, k8s-delete.sh, scan-telephone.ps1…
├── docs/                ARCHITECTURE.md, SOUTENANCE.md, diagrammes (.puml + PNG/SVG), captures
└── hpa.json             définition HPA de démonstration
```

Les diagrammes sont écrits en PlantUML (`docs/architecture/diagrams/*.puml`) et rendus dans `docs/architecture/img/` et `docs/img/`. Pour les modifier : extension PlantUML de VS Code, ou https://www.plantuml.com/plantuml.

## Documentation et diagrammes

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — architecture détaillée (composants, flux, événements).
- [docs/SOUTENANCE.md](docs/SOUTENANCE.md) — déroulé de la soutenance.
- [docs/JOUR-J-SOUTENANCE.md](docs/JOUR-J-SOUTENANCE.md) — commandes pas à pas du jour J.
- [docs/GUIDE-KUBERNETES-WINDOWS.md](docs/GUIDE-KUBERNETES-WINDOWS.md) — guide Kubernetes sous Windows.
- [docs/MISE-A-JOUR-BOUTIQUE.md](docs/MISE-A-JOUR-BOUTIQUE.md) — boutique et QR codes sur téléphone.
- [docs/CHANGEMENTS-V3-CRM.md](docs/CHANGEMENTS-V3-CRM.md) — ajout du CRM (v3).
- Diagrammes C4 / UML dans `docs/architecture/img/`, `docs/img/` et schémas simplifiés dans `docs/diagrammes-simples/`.

## Sécurité et bonnes pratiques

- **Aucun secret dans le dépôt** : `.env` est ignoré par Git ; le fichier `.env.example` ne contient que des valeurs de démonstration (`TRACE_PUBLIC_URL`). Les secrets Kubernetes sont créés au déploiement (`k8s/base/02-secret.yaml`).
- **mTLS STRICT** entre services via Istio ; Dapr Sentry est désactivé sur Kubernetes (`--enable-mtls=false`).
- **Conteneurs non-root**, sondes de santé (`liveness` / `readiness`), limites de ressources, HPA.
- **Résilience** : retries, timeouts et disjoncteurs Dapr/Istio (`resiliency.yaml`), reprise des événements Redis Streams.
- **Observabilité** : métriques Prometheus/Grafana, traces Zipkin, topologie Kiali.

---

Projet cloud native réalisé par **Roua Oueslati** — module *Services et administration des réseaux*.
