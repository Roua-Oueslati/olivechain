# Architecture d'OliveChain

## 1. Pourquoi des microservices ?

Chaque acteur de la filière (agriculteur, moulin, laboratoire, embouteilleur) a son propre service, avec **ses propres données** et son propre cycle de déploiement. Conséquences :

- **Indépendance** : on peut mettre à jour le service Fraud sans toucher au reste.
- **Scalabilité ciblée** : pendant la récolte (novembre à janvier), seuls Harvest et Mill reçoivent beaucoup de trafic, donc seuls eux sont mis à l'échelle par l'HPA.
- **Isolation des pannes** : si Lab tombe, les agriculteurs peuvent toujours déclarer leurs récoltes.
- **Données privées par service** : Dapr préfixe chaque clé Redis par l'app-id (`batch||batch:OC-1234`). Un service ne lit jamais les données d'un autre directement : il lui demande (Service Invocation) ou écoute ses événements (Pub/Sub).

## 2. Diagrammes C4

### Niveau 1 : Contexte
Qui utilise le système et pour quoi faire.
![C4 contexte](img/c4-1-context.png)

### Niveau 2 : Conteneurs
Les 7 microservices, Redis, la gateway Istio et l'observabilité.
![C4 conteneurs](img/c4-2-containers.png)

### Niveau 3 : Composants du service Fraud
L'intérieur d'un Pod : le code FastAPI, le sidecar Dapr et le proxy Istio.
![C4 composants](img/c4-3-components-fraud.png)

## 3. Diagrammes UML

### Cas d'utilisation
![Cas d'utilisation](img/uml-1-use-case.png)

### Séquence : parcours normal
![Séquence normale](img/uml-2-sequence-normal.png)

### Séquence : moulin fraudeur
![Séquence fraude](img/uml-3-sequence-fraud.png)

### Séquence : boutique en ligne (import d'un lot, achat, retrait automatique)
![Séquence boutique](img/uml-6-sequence-boutique.png)

### Classes du domaine
Chaque paquet correspond au service propriétaire des données.
![Classes](img/uml-4-class.png)

### Déploiement Kubernetes
![Déploiement](img/uml-5-deployment.png)

## 4. Communication : synchrone ou asynchrone ?

| Besoin | Mode | Pourquoi |
|---|---|---|
| Le moulin vérifie que la récolte existe | **Synchrone** (Dapr Service Invocation) | Le moulin a besoin de la réponse tout de suite pour accepter ou refuser |
| Trace reconstruit l'historique | **Synchrone**, appels en parallèle | Le consommateur attend la page |
| Contrôle final avant l'export | **Synchrone** (Batch → Fraud) | On ne laisse pas partir un lot si une alerte existe, même si l'événement n'est pas encore arrivé |
| Prévenir Fraud et Notification d'une nouvelle étape | **Asynchrone** (Dapr Pub/Sub) | Le producteur n'a pas à connaître ses abonnés ; on peut en ajouter sans modifier le code |
| Bloquer les lots suspects | **Asynchrone** (`FraudSuspected`) | Batch, Mill, Shop et Notification réagissent chacun de leur côté |
| Un lot embouteillé devient un produit de la boutique | **Asynchrone** (`BatchBottled` → Shop) | Batch ne sait même pas que la boutique existe |
| Vérifier qu'aucune alerte n'existe avant de valider une commande | **Synchrone** (Shop → Fraud) | Le client attend la confirmation ; on ne vend pas une bouteille suspecte |

### Le sidecar Dapr

Le code Python n'utilise **aucune** librairie Redis ni d'adresse d'un autre service. Il appelle seulement son sidecar sur `localhost:3500` (voir `services/common/olive_common.py`) :

```
POST /v1.0/publish/pubsub/oil                    -> publier un événement
POST /v1.0/state/statestore                      -> sauvegarder un état
GET  /v1.0/invoke/harvest/method/harvests/{id}   -> appeler un autre service
```

Changer Redis pour Kafka ou RabbitMQ ne demande que de modifier le fichier `pubsub.yaml`, pas le code.

### Garanties de livraison

Redis Streams conserve les messages par *consumer group* (un par service). Si Fraud est arrêté, les événements s'accumulent et sont livrés à son redémarrage (démo de résilience). Dapr livre *au moins une fois* : les abonnés sont donc **idempotents** (Fraud ne lève pas deux fois la même alerte, Notification ignore un `event_id` déjà vu).

### Persistance polyglotte : Redis et PostgreSQL

| Service(s) | Stockage | Pourquoi |
|---|---|---|
| Harvest, Mill, Lab, Batch, Fraud, Notification | State Store Dapr (Redis), via le sidecar | Données clé/valeur simples, écrites une fois ; le code ne dépend pas de Redis |
| **Shop** | **PostgreSQL 16** (base propre au service) | Commerce = transactions : décrémenter le stock et créer la commande doivent réussir ou échouer ensemble (ACID). `SELECT ... FOR UPDATE` empêche deux clients d'acheter la dernière bouteille en même temps |

C'est le principe **« une base de données par microservice »** : aucun autre service ne lit PostgreSQL, ils passent par l'API de Shop ou par les événements.

### La boutique en ligne (service Shop)

- **Site web** servi par le même conteneur (`services/shop/static/` : HTML, CSS, JavaScript sans framework) sur `/boutique/`, API REST sur `/boutique/api/`.
- **Catalogue automatique** : Shop s'abonne à `batch`. Chaque `BatchBottled` crée un produit (variété et région demandées à Harvest, acidité à Lab, prix calculé selon la catégorie et le volume). `INSERT ... ON CONFLICT DO NOTHING` rend l'abonné idempotent.
- **QR code** : la fiche produit affiche le QR code du lot (servi par Batch via Dapr) qui ouvre la page de traçabilité de Trace.
- **Retrait automatique** : sur `FraudSuspected`, tous les produits du pressage passent en `RETIRE` ; le site les grise et refuse la commande (409). Sur `ShipmentSent`, un lot parti à l'export n'est plus vendu.
- **Commande** : contrôle synchrone auprès de Fraud, puis transaction SQL, puis publication de `OrderPlaced` (Notification prévient la préparation). Paiement simulé (à la livraison).
- **Métriques** : `olivechain_orders_total`, `olivechain_revenue_dt_total`, `olivechain_products_on_sale`, `olivechain_products_retired` (panneaux « Boutique » dans Grafana).

### Le CRM clients (service Customer)

Le service **customer** fait d'OliveChain un **CRM cloud native**. Il ne lit jamais la base PostgreSQL de la boutique : tout arrive par événements.

- `OrderPlaced` (topic `order`) : crée ou met à jour la fiche du client (identifiant stable dérivé de l'e-mail), ajoute la commande à son historique avec le lot et le pressage de chaque bouteille, crédite 1 point de fidélité par dinar et recalcule le segment (prospect, nouveau, régulier, fidèle, VIP).
- `FraudSuspected` (topic `fraud`) : retrouve les clients qui ont acheté une bouteille du pressage suspect et les met dans la liste « à contacter » (rappel produit).
- Publie sur le topic `customer` : `CustomerCreated`, `CustomerSegmentChanged`, `CustomerRecallRequired` (lus par Notification).
- Appelé par Shop (espace fidélité du client) et par Trace (résumé CRM du tableau de bord).
- Données : State Store Dapr (Redis), clés `customer:<id>`. Pages : `/crm` et `/crm/clients/{id}`.

![Le microservice Customer](diagrammes-simples/22-customer-crm.png)
![Séquence commande -> CRM](diagrammes-simples/21-sequence-crm.png)

## 5. Kubernetes

| Objet | Fichier | Rôle |
|---|---|---|
| Namespace | `k8s/base/00-namespace.yaml` | Isole l'application, active l'injection Istio |
| ConfigMap | `01-configmap.yaml` | URL publique, seuils de fraude, niveau de log |
| Secret | `02-secret.yaml` | Mot de passe Redis (lu par les composants Dapr) |
| Deployment + PVC + Service | `03-redis.yaml` | Redis avec données persistantes |
| HPA | `04-hpa.yaml` | Harvest 2→5, Mill 2→4, Fraud 2→4 Pods à 60 % CPU |
| Deployment + Service | `k8s/services/*.yaml` | Annotations Dapr, probes, ressources, RollingUpdate `maxUnavailable: 0` |

Chaque Pod applicatif contient **3 conteneurs** : l'application, `daprd` (injecté par Dapr) et `istio-proxy` (injecté par Istio).

Les probes : `/health` (liveness, le processus répond) et `/ready` (readiness, le sidecar Dapr est prêt). Un Pod n'est ajouté au Service que lorsqu'il est prêt, ce qui rend les rolling updates sans coupure.

## 6. Istio : ce qu'il apporte en plus de Dapr

| Fonction | Fichier | Explication |
|---|---|---|
| Gateway | `k8s/istio/gateway.yaml` | Point d'entrée unique du cluster |
| Routage | `virtual-service.yaml` | `/api/<service>/` vers chaque service, `/` vers Trace |
| Retries, timeouts | `virtual-service.yaml` | Gérés par Envoy, sans une ligne de code |
| Circuit breaker | `destination-rules.yaml` | `outlierDetection` écarte un Pod qui renvoie des 5xx |
| mTLS STRICT | `peer-authentication.yaml` | Tout le trafic entre Pods est chiffré et authentifié |
| Canary | `k8s/demo/canary-*.yaml` | 10 %, puis 50 %, puis 100 % du trafic vers Trace v2 |
| Observabilité | addons | Kiali (graphe), Jaeger (traces), Prometheus/Grafana |

**Dapr et Istio ensemble.** Dapr s'occupe du modèle de programmation (pub/sub, état, invocation, retries applicatifs). Istio s'occupe du réseau (chiffrement mTLS, routage du trafic entrant, canary, télémétrie). Pour éviter un double chiffrement, le mTLS de Dapr est désactivé (`dapr init -k --enable-mtls=false`) et c'est Istio qui chiffre.

Une exception : le canal interne entre sidecars Dapr (gRPC, port 50002, utilisé par la Service Invocation) est exclu d'Envoy avec les annotations `traffic.sidecar.istio.io/exclude*Ports: "50002"`, car l'interception par Istio casse ces appels (erreur `ERR_DIRECT_INVOKE`). C'est une incompatibilité connue entre les deux outils. En production, on réactiverait le mTLS de Dapr (`dapr init -k` sans `--enable-mtls=false`) pour chiffrer aussi ce canal.

**Pourquoi le canary est sur Trace et pas sur Fraud ?** Istio répartit le trafic **HTTP** entre versions. Fraud reçoit surtout des **événements** via Dapr Pub/Sub, qu'Istio ne peut pas répartir en pourcentages. Trace reçoit le trafic HTTP des consommateurs : c'est le bon candidat pour un canary. Pour Fraud, on fait une **rolling update** Kubernetes (voir SOUTENANCE.md).

## 7. Observabilité

- **Métriques applicatives** (`/metrics` sur chaque service) : requêtes HTTP, latence, et métriques métier `olivechain_olives_harvested_kg_total`, `olivechain_oil_pressed_liters_total`, `olivechain_fraud_alerts_total`, `olivechain_batches_blocked_total`, `olivechain_events_published_total{topic}`...
- **Métriques des sidecars Dapr** (port 9090).
- **Grafana** : tableau de bord `monitoring/grafana/dashboards/olivechain.json`.
- **Traces distribuées** : Dapr envoie les spans à Zipkin (Compose) ou Jaeger (Kubernetes).
- **Logs** : `docker compose logs -f fraud` ou `kubectl -n olivechain logs -l app=fraud -c fraud -f`.

![Grafana](screenshots/grafana.png)
