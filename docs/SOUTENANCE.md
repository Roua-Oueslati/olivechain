# Scénario de soutenance (environ 18 minutes de démo)

Avant d'entrer : cluster démarré, `port-forward` lancé, navigateur ouvert sur http://localhost:8080 et http://localhost:8080/boutique/, Kiali et Grafana dans d'autres onglets, un terminal avec `kubectl -n olivechain get pods -w`.

> Toutes les démos marchent aussi avec Docker Compose (commandes indiquées « Compose »). Si le cluster pose problème le jour J, basculer sur Compose.

En Kubernetes, préfixer les commandes de démo par `GATEWAY=http://localhost:8080`.

---

## Démo 1 : scanner une bouteille (2 min)

```bash
python scripts/demo.py normal
```
Montrer le tableau de bord, puis **scanner le QR code avec le téléphone**. Avant la soutenance, lancer une fois `scripts\scan-telephone.ps1 -Kubernetes` (ou sans `-Kubernetes` pour Compose) et vérifier depuis le téléphone que `http://<IP-du-PC>:8080` s'ouvre.

À dire : *« Chaque étape est un microservice qui publie un événement. Trace n'a pas de base de données : il interroge Batch, Mill, Lab, Harvest et Fraud en Service Invocation Dapr, en parallèle. »*

## Démo 2 : le moulin fraudeur est bloqué (2 min)

```bash
python scripts/demo.py fraud
```
500 kg d'olives, le moulin déclare 300 L (au lieu d'environ 100 L). Fraud publie `FraudSuspected`, Batch bloque, l'embouteillage est refusé (409), Notification alerte l'ONH.

```bash
python scripts/demo.py overbottle     # 250 L mis en bouteille pour 100 L pressés
```
Montrer la page du lot bloqué sur le téléphone, puis l'alerte dans le tableau de bord et dans Grafana.

## Démo 3 : résilience, aucun événement perdu (2 min)

```bash
python scripts/demo.py panne fraud      # arrête Fraud ET son sidecar Dapr
python scripts/demo.py fraud            # le lot est créé (BOTTLED) : personne ne surveille !
python scripts/demo.py reprise fraud    # redémarre Fraud : le lot passe en BLOCKED
```
Les mêmes commandes marchent en Kubernetes avec `GATEWAY=http://localhost:8080` devant (elles font `kubectl scale deploy/fraud --replicas=0` puis `--replicas=2`).

À dire : *« Les événements sont restés dans Redis Streams, dans le consumer group de Fraud. Au redémarrage, Dapr les a relivrés. Et l'expédition fait aussi un contrôle synchrone auprès de Fraud : un lot suspect ne peut pas partir. »*

> **Attention en Docker Compose** : le sidecar `fraud-dapr` partage le réseau du conteneur `fraud`. Si on arrête et redémarre seulement `fraud` à la main, le sidecar reste branché sur l'ancien réseau et ne reçoit plus rien. Utiliser les commandes `panne` / `reprise` ci-dessus, ou faire à la main :
> `docker compose stop fraud-dapr fraud`, puis `docker compose start fraud` et `docker compose restart fraud-dapr`.
> En Kubernetes ce problème n'existe pas : l'application et son sidecar sont dans le même Pod et redémarrent ensemble.

Variante : `kubectl -n olivechain delete pod -l app=lab` puis `get pods -w` : Kubernetes recrée le Pod tout seul.

## Démo 4 : saison de récolte, autoscaling HPA (3 min)

Terminal 1 : `kubectl -n olivechain get hpa -w`
Terminal 2 :
```bash
GATEWAY=http://localhost:8080 python scripts/demo.py load 180
```
L'utilisation CPU de `harvest` dépasse 60 %, l'HPA passe de 2 à plusieurs Pods. Après la charge, retour à 2 au bout d'environ 1 minute (`stabilizationWindowSeconds`).

Astuce si la charge ne suffit pas : lancer deux fois le script, ou baisser temporairement la cible : `kubectl -n olivechain patch hpa harvest -p '{"spec":{"metrics":[{"type":"Resource","resource":{"name":"cpu","target":{"type":"Utilization","averageUtilization":20}}}]}}'`

## Démo 5 : rolling update sans coupure de Fraud (2 min)

```bash
kubectl -n olivechain set env deploy/fraud APP_VERSION=v1.1 MAX_YIELD=0.24
kubectl -n olivechain rollout status deploy/fraud
curl http://localhost:8080/api/fraud/rules        # version v1.1, seuil 0.24
kubectl -n olivechain rollout history deploy/fraud
kubectl -n olivechain rollout undo deploy/fraud   # retour arrière
```
À dire : *« `maxUnavailable: 0` et la readiness probe garantissent qu'un nouveau Pod est prêt avant qu'un ancien soit arrêté. »* Pour une vraie nouvelle image : `kubectl set image deploy/fraud fraud=olivechain/fraud:1.1`.

## Démo 6 : canary Istio sur Trace (2 min)

```bash
kubectl apply -f k8s/demo/trace-v2.yaml
kubectl apply -f k8s/demo/canary-10.yaml
for i in $(seq 1 50); do curl -s http://localhost:8080/ | grep -o "Trace v[12]"; done | sort | uniq -c
#   ~45 Trace v1
#    ~5 Trace v2
kubectl apply -f k8s/demo/canary-50.yaml     # puis canary-100.yaml
kubectl apply -f k8s/istio/virtual-service.yaml   # retour arrière : 100 % v1
```
La v2 affiche un badge doré et un encadré « Nouveau : indicateurs » sur la page de scan. Montrer la répartition dans Kiali (Graph, affichage « Traffic Distribution »).

## Démo 7 : la boutique en ligne (3 min) : le moment « waouh »

Avant la soutenance : `python scripts/demo.py catalogue` (4 huiles de 4 régions). Ouvrir **http://localhost:8080/boutique/** (Kubernetes) ou **http://localhost:8090/boutique/** (Compose).

1. Montrer la boutique : les bouteilles, les filtres par région, une fiche produit avec son **QR code** ; scanner le QR avec le téléphone → page de traçabilité de la bouteille.
2. Ajouter au panier, passer commande (paiement à la livraison). Ou en ligne de commande : `python scripts/demo.py acheter` : le stock baisse dans PostgreSQL.
3. Le clou du spectacle :
```bash
python scripts/demo.py retrait
```
Un lot honnête est mis en vente, le script fait une pause : **ouvrir sa fiche produit** dans la boutique. Appuyer sur Entrée : l'embouteilleur crée un 2e lot sur le même pressage (250 L pour 100 L pressés). Fraud publie `FraudSuspected`, et **sans recharger la page** (rafraîchissement toutes les 8 s) la bouteille devient grise : « Retiré de la vente ». Essayer de l'acheter : refusé.

À dire : *« La boutique est un 8e microservice avec sa propre base PostgreSQL. Elle n'est appelée par personne : elle s'abonne simplement aux événements batch et fraud. On l'a ajoutée sans modifier une seule ligne des 7 autres services : c'est tout l'intérêt du pub/sub. »*

Montrer aussi les panneaux « Boutique » en bas du tableau de bord Grafana (commandes, chiffre d'affaires, produits retirés) et `kubectl -n olivechain get pods` (pods `shop` et `postgres`).

## Démo 7 bis : le CRM clients (3 min) : « déploiement d'un CRM cloud native »

Après le catalogue : `python scripts/demo.py crm` puis ouvrir **http://localhost:8080/crm** (Kubernetes et Compose) ou http://localhost:8007/crm (Compose).

1. Trois clients fictifs passent 1, 2 et 4 commandes. Montrer le CRM : indicateurs (clients, chiffre d'affaires, panier moyen, taux de réachat), segments, villes, liste des clients. Cliquer sur « Yasmine Gharbi » : fiche, historique d'achats avec lien de traçabilité de chaque bouteille, points de fidélité, segment « Client fidèle ».
2. `python scripts/demo.py rappel` : Sami achète 2 bouteilles d'un lot, puis l'embouteilleur triche sur le même pressage. Le CRM affiche l'encadré rouge **« Rappel produit : clients à prévenir »** avec le téléphone de Sami, et Notification envoie une alerte CRITICAL au service client.
3. Dans la boutique, menu **Fidélité** : saisir `yasmine.gharbi@example.com` → points, segment et commandes.

À dire : *« Le CRM est le 9e microservice, Customer. Il est abonné à OrderPlaced : chaque commande met à jour la fiche du client, son historique, ses points et son segment. Il est aussi abonné à FraudSuspected : il retrouve tout seul les clients qui ont acheté un lot frauduleux. Il ne lit jamais la base de la boutique : une base par microservice. Il est déployé exactement comme les autres : un Deployment, un Service, un HPA, un sidecar Dapr et un proxy Istio. »*

## Démo 8 : observabilité et sécurité (2 min)

```bash
istioctl dashboard kiali      # graphe : ingress -> trace -> batch, mill, lab... avec cadenas mTLS
istioctl dashboard jaeger     # trace d'une requête /scan à travers les services
istioctl dashboard grafana    # importer monitoring/grafana/dashboards/olivechain.json
```
**Preuve du mTLS STRICT** : un Pod hors du mesh ne peut pas appeler un service.
```bash
kubectl run intrus --rm -it --restart=Never --image=curlimages/curl -n default -- \
  curl -sS -m 5 http://harvest.olivechain/health
# échec (connection reset) : il n'a pas de certificat Istio
```

---

## Questions probables du jury

**Pourquoi Dapr si on a déjà Istio ?** Ils ne font pas la même chose. Dapr est une couche applicative (pub/sub, état, invocation par nom logique) qui rend le code indépendant de Redis. Istio est une couche réseau (mTLS, routage, canary, télémétrie) qui ne nécessite aucune modification du code.

**Que se passe-t-il si Redis tombe ?** Les publications échouent (le service renvoie 502), la politique de retry Dapr réessaie. Redis a un volume persistant (PVC, `appendonly yes`). En production : Redis en cluster ou un broker managé, changement d'un seul fichier `pubsub.yaml`.

**Comment évitez-vous les doublons ?** Dapr livre « au moins une fois ». Fraud mémorise une clé par (règle, pressage) et Notification par `event_id` : traiter deux fois le même événement ne change rien (idempotence).

**Pourquoi l'événement peut-il arriver après la création du lot ?** C'est la cohérence à terme (eventual consistency) des systèmes asynchrones. On la compense : Batch revérifie le blocage à chaque lecture et fait un contrôle synchrone auprès de Fraud avant l'expédition.

**Pourquoi PostgreSQL pour la boutique et pas Redis ?** Une commande doit décrémenter le stock et enregistrer la commande en une seule transaction : si l'un échoue, rien n'est écrit (ACID). `SELECT ... FOR UPDATE` verrouille les lignes produit, donc deux clients ne peuvent pas acheter la dernière bouteille en même temps. C'est la persistance polyglotte : chaque service choisit le stockage adapté.

**Comment la boutique sait-elle qu'un nouveau lot existe ?** Elle s'abonne au topic `batch` via Dapr. Batch ne connaît pas la boutique. Au premier démarrage, elle importe aussi les lots existants (Service Invocation vers Batch).

**Pourquoi un seul Redis pour tous les services ?** Pour la simplicité du projet. Les données restent séparées logiquement (préfixe par app-id). En production, chaque service pourrait avoir sa propre base.

**Comment passer en production ?** Registry d'images (Docker Hub, GHCR), pipeline CI/CD (GitHub Actions : tests, build, push, `kubectl apply` ou Argo CD), secrets dans Vault ou Sealed Secrets, HTTPS sur la gateway avec cert-manager, Redis managé.

**Pourquoi pas une blockchain ?** Le besoin est la traçabilité et la détection d'incohérences, pas la décentralisation entre acteurs qui ne se font pas confiance. Une base centrale avec un journal d'événements suffit ; une blockchain pourrait être une évolution.

**En quoi votre projet est-il un CRM ?** Un CRM gère la relation client : fiche client, historique d'achats, segmentation, fidélité, interactions et suivi. Le microservice Customer fait tout cela, alimenté automatiquement par les commandes de la boutique. La traçabilité et la détection de fraude sont l'atout qui renforce la confiance du client, et permettent un vrai rappel produit ciblé.

**Pourquoi un microservice CRM séparé de la boutique ?** La boutique vend, le CRM connaît et fidélise : ce sont deux domaines métier. Le CRM écoute plusieurs sources (commandes et fraudes), peut être mis à l'échelle et mis à jour seul. Son ajout a seulement demandé d'enrichir l'événement OrderPlaced (e-mail, téléphone, lot de chaque bouteille).

**Comment le CRM reconnaît-il un client qui revient ?** Son identifiant est calculé à partir de son e-mail (empreinte SHA-1) : la même adresse donne toujours la même fiche. Une commande reçue deux fois n'est comptée qu'une fois (idempotence par numéro de commande).
