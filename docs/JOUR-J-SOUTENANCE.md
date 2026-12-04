# OliveChain : guide complet du jour de la soutenance

Ce guide dit **quoi faire, quelle commande taper et quoi dire** au professeur, dans l'ordre.

> **Le plus simple : le menu automatique.** Dans VS Code, tape `powershell -ExecutionPolicy Bypass -File scripts\demo-prof.ps1`, puis **0** pour tout préparer, puis **1, 2, 3... 12** devant le prof. Le menu lance chaque démo et affiche en jaune la phrase à dire. Ce guide détaille les mêmes étapes, à garder imprimé à côté. Durée de la démo : environ 25 minutes, plus les questions.

> Les phrases en *italique entre guillemets* sont à dire au prof. Les blocs de code sont les commandes à taper dans le terminal de VS Code (PowerShell).

---

## 1. La veille (30 minutes, chez toi)

1. **Charger le PC** et prendre le chargeur. Prendre aussi ton téléphone chargé (pour scanner les QR codes et pour le partage de connexion).
2. Lancer Docker Desktop, ouvrir `D:\olivechain\olivechain` dans VS Code, puis faire une **répétition complète** avec ce guide (partie 3).
3. Vérifier que les images sont bien dans minikube (les 8 images `olivechain/...` et `postgres`) :
   ```powershell
   minikube image ls | Select-String "olivechain|postgres"
   ```
4. Vérifier que les outils d'Istio sont installés (`grafana`, `prometheus`, `kiali`, `jaeger` en Running) :

   ```powershell
   kubectl -n istio-system get pods
   ```
   S'il en manque un (par exemple Grafana) : `kubectl apply -f D:\istio-1.23.2\samples\addons\grafana.yaml` (même chose avec `prometheus.yaml`, `kiali.yaml`, `jaeger.yaml`), puis importer le tableau de bord dans Grafana (voir 2.2).
5. Préparer les fichiers à montrer, ouverts dans des onglets de VS Code :
   - `docs/img/c4-2-containers.png` (architecture)
   - `docs/img/uml-3-sequence-fraud.png` (séquence fraude)
   - `services/fraud/main.py`, `services/common/olive_common.py`
   - `k8s/services/harvest.yaml`, `k8s/istio/virtual-service.yaml`
   - le rapport `rapport/Rapport_OliveChain.pdf`
6. Éteindre proprement : `minikube stop` (tout est conservé pour le lendemain).

---

## 2. Le jour J, 20 minutes avant de passer

### 2.1 Démarrer tout

1. Lancer **Docker Desktop** et attendre l'icône verte (environ 1 minute).
2. Ouvrir `D:\olivechain\olivechain` dans VS Code, puis un terminal (Terminal → New Terminal).
3. Lancer le script qui démarre tout :
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\start-demo.ps1
   ```
   Il démarre minikube, attend que les Pods soient prêts (2 à 5 minutes), puis ouvre :
   - une fenêtre **port-forward** (à ne jamais fermer : c'est l'accès au cluster) ;
   - une fenêtre **Kiali** (le navigateur s'ouvre sur Kiali) ;
   - le **tableau de bord** http://localhost:8080 et la **boutique** http://localhost:8080/boutique/.

### 2.2 Préparer les terminaux dans VS Code

Ouvre **3 terminaux** avec le bouton **+** (renomme-les si tu veux : clic droit → Rename).

**Terminal A : surveillance des Pods** (le laisser visible tout le long)
```powershell
kubectl -n olivechain get pods -w
```

**Terminal B : les démos.** Les 2 premières lignes sont **obligatoires** dans chaque nouveau terminal de démo :
```powershell
$env:GATEWAY="http://localhost:8080"
$env:Path += ";D:\istio-1.23.2\bin;C:\dapr"
```

**Terminal C : les tableaux de bord** (laisse-le tourner) :
```powershell
$env:Path += ";D:\istio-1.23.2\bin"
istioctl dashboard grafana
```
Dans Grafana : menu **Dashboards → New → Import → Upload JSON file** → choisir `monitoring/grafana/dashboards/olivechain.json` → choisir la source **Prometheus** → **Import**. (À faire une seule fois : il reste enregistré.)

### 2.3 Remplir les données et préparer le téléphone (Terminal B)

```powershell
python scripts/demo.py catalogue
powershell -ExecutionPolicy Bypass -File scripts\scan-telephone.ps1 -Kubernetes
```

- `catalogue` crée 4 huiles (Chemlali de Sfax, Chetoui de Béja, Zarrazi de Gabès, Oueslati de Kairouan) : la boutique est remplie.
- `scan-telephone` met l'IP du PC dans les QR codes et ouvre le pare-feu (cliquer **Oui**).
- **Test** : sur le téléphone (même Wi-Fi que le PC), ouvrir l'adresse affichée, par exemple `http://192.168.1.20:8080`. Si ça ne charge pas : activer le **partage de connexion** du téléphone, y connecter le PC, relancer `scan-telephone.ps1 -Kubernetes`, et **relancer le port-forward** (fermer la fenêtre port-forward puis taper dans un terminal : `kubectl -n istio-system port-forward --address 0.0.0.0 svc/istio-ingressgateway 8080:80`).

### 2.4 Onglets du navigateur à avoir ouverts, dans cet ordre

1. http://localhost:8080 : tableau de bord Trace
2. http://localhost:8080/boutique/ : la boutique
3. Kiali (ouvert par le script) : menu **Graph**, namespace **olivechain**
4. Grafana (ouvert par le terminal C) : tableau de bord OliveChain
5. Le rapport PDF

### 2.5 Vérification finale (10 secondes)

```powershell
kubectl -n olivechain get pods
```
Tous les Pods doivent être **Running**, avec **3/3** (application + Dapr + Istio). `redis` et `postgres` sont en **2/2**. Si un Pod n'est pas prêt, voir la partie 5 (dépannage).

---

## 3. Le déroulé de la démo (environ 25 minutes)

### Étape 1 : présentation du projet (2 min)

**Montrer** : le README sur GitHub (https://github.com/Asma2003-spec/olivechain) ou le diagramme `docs/img/c4-2-containers.png`.

**À dire** :
*« OliveChain est une plateforme de traçabilité de l'huile d'olive tunisienne. Chaque acteur de la filière (agriculteur, moulin, laboratoire, embouteilleur, exportateur) déclare son étape. Chaque bouteille reçoit un QR code : le consommateur le scanne et voit tout le parcours, de l'olivier à la bouteille. »*

*« Le problème réel, c'est la fraude : huile coupée, faux rendements. En moyenne, 500 kg d'olives donnent environ 100 litres d'huile. Si un moulin déclare 300 litres, c'est impossible : notre service Fraud le détecte et bloque automatiquement les lots. Et une boutique en ligne vend les bouteilles et retire d'elle-même un produit suspect. »*

*« Techniquement : 8 microservices Python FastAPI, conteneurisés avec Docker, orchestrés par Kubernetes, qui communiquent avec Dapr, dans un service mesh Istio, supervisés avec Prometheus, Grafana, Kiali et Jaeger. »*

### Étape 2 : l'architecture et le code (3 min)

**Montrer** le diagramme C4 des conteneurs, puis dans VS Code l'arborescence du projet.

**À dire** :
*« Un microservice par acteur : Harvest, Mill, Lab, Batch, Fraud, Trace, Notification, et Shop pour la boutique. Chacun a ses propres données et peut être déployé et mis à l'échelle indépendamment. »*

**Ouvrir** `services/common/olive_common.py` :
*« Le code ne connaît ni Redis ni l'adresse des autres services. Il parle seulement à son sidecar Dapr sur localhost:3500 : publier un événement, sauvegarder un état, appeler un autre service par son nom. Pour passer de Redis à Kafka, on change un fichier YAML, pas le code. »*

**Ouvrir** `services/fraud/main.py` (la fonction des règles) :
*« Fraud s'abonne aux événements des autres. Trois règles : rendement impossible au-delà de 0,25 L par kg, origine inconnue, et sur-embouteillage (plus de litres en bouteille que pressés). »*

**Ouvrir** `k8s/services/harvest.yaml` :
*« Chaque Deployment a les annotations Dapr pour injecter le sidecar, des probes liveness et readiness, des limites de ressources pour l'autoscaling, et une stratégie RollingUpdate avec maxUnavailable 0 pour les mises à jour sans coupure. »*

**Dans le Terminal A**, montrer les Pods en 3/3 :
*« 3/3 : dans chaque Pod il y a mon application, le sidecar Dapr et le proxy Envoy d'Istio. »*

### Étape 3 : le parcours normal d'une bouteille (2 min)

**Terminal B** :
```powershell
python scripts/demo.py normal
```
La première ligne doit afficher `Cible : Kubernetes via la gateway http://localhost:8080`.

**À dire pendant que ça défile** :
*« L'agriculteur déclare 500 kg, le moulin 100 litres, le laboratoire certifie extra vierge, l'embouteilleur crée 100 bouteilles avec un QR code, l'exportateur expédie au Canada. Chaque étape publie un événement sur le bus Dapr. »*

**Montrer** le tableau de bord http://localhost:8080 (actualiser) : le nouveau lot en **SHIPPED**, avec son QR code.

**Scanner le QR code avec le téléphone** et montrer l'écran au prof : « Huile tunisienne authentique » et toute la frise.

*« Le service Trace n'a pas de base de données : il reconstruit l'historique en interrogeant Batch, Mill, Lab, Harvest et Fraud, en parallèle, par Service Invocation Dapr. »*

### Étape 4 : la détection de fraude (2 min)

```powershell
python scripts/demo.py fraud
```
**À dire** : *« Ici le moulin déclare 300 litres pour 500 kg : rendement de 0,60 L/kg, plus du double du maximum. Le moulin ne se contrôle pas lui-même, c'est lui le fraudeur potentiel. Fraud reçoit l'événement, calcule, publie FraudSuspected. Batch bloque le pressage : l'embouteilleur reçoit un refus, HTTP 409. Notification alerte l'ONH. »*

Deuxième cas :
```powershell
python scripts/demo.py overbottle
```
*« Ici l'embouteilleur met 250 litres en bouteilles alors que le moulin n'en a pressé que 100 : de l'huile a été ajoutée. Les deux lots sont bloqués. »*

**Montrer** le tableau de bord (alertes rouges, notifications), puis scanner un lot bloqué avec le téléphone : « Lot bloqué : suspicion de fraude ».

### Étape 5 : la boutique en ligne (4 min) : le moment fort

**Montrer** http://localhost:8080/boutique/ :

- les bouteilles des 4 régions, les filtres (cliquer sur « Béja ») ;
- cliquer sur une huile : la **fiche produit**, le **QR code** du lot et le parcours de la bouteille ;
- **scanner ce QR code avec le téléphone** : la page de traçabilité s'ouvre ;
- **Ajouter au panier**, ouvrir le panier, **Passer la commande**, remplir le formulaire (nom, email, téléphone, adresse, ville), valider : page « Merci ! ».

*« La boutique est le 8e microservice, avec sa propre base PostgreSQL : produits, stock, commandes. Chaque lot mis en bouteille devient automatiquement un produit, parce que la boutique est abonnée à l'événement BatchBottled. Une commande est une transaction SQL : le stock baisse et la commande est enregistrée ensemble, ou rien du tout. »*

En ligne de commande :
```powershell
python scripts/demo.py acheter
```
*« On voit le stock avant et après la commande, lu dans PostgreSQL. »*

**Le clou** :
```powershell
python scripts/demo.py retrait
```

1. Le script met une huile en vente puis fait une **pause**.
2. Dans la boutique, **ouvrir la fiche de cette huile** (la plus récente, Chemlali de Sfax).
3. Revenir au terminal et appuyer sur **Entrée**.
4. Attendre 8 secondes **sans toucher la page** : la bouteille devient **grise**, « Retiré de la vente ». Essayer de l'ajouter au panier : impossible.

*« L'embouteilleur a triché sur le même pressage : Fraud publie FraudSuspected, et la boutique, abonnée à cet événement, retire le produit toute seule. Je n'ai modifié aucune ligne des 7 autres services pour ajouter la boutique : c'est tout l'intérêt de l'architecture événementielle. »*

### Étape 6 : résilience, aucun événement perdu (2 min)

```powershell
python scripts/demo.py panne fraud
```
*« Je simule une panne : Kubernetes met Fraud à 0 Pod. »* (Dans le Terminal A, les Pods fraud disparaissent.)

```powershell
python scripts/demo.py fraud
```
*« Un moulin fraudeur pendant la panne : personne ne surveille, le lot est créé. »*

```powershell
python scripts/demo.py reprise fraud
```
*« Fraud redémarre. Les événements étaient restés dans Redis Streams, dans le groupe de consommateurs de Fraud. Dapr les relivre : le lot passe en BLOCKED. Aucun événement perdu. »*

Variante rapide (si le prof veut voir l'auto-réparation) :
```powershell
kubectl -n olivechain delete pod -l app=lab
```
*« Je supprime un Pod : Kubernetes en recrée un tout seul. »* (Visible dans le Terminal A.)

### Étape 7 : autoscaling HPA, la saison de récolte (3 min)

> Cette démo prend quelques minutes : la lancer, puis parler pendant que les Pods montent.

Ouvrir un **4e terminal** (bouton **+**) :
```powershell
kubectl -n olivechain get hpa -w
```
Dans le **Terminal B** :
```powershell
python scripts/demo.py load 120
```
*« De novembre à janvier, toutes les coopératives déclarent leurs récoltes. Je simule cette charge. L'HorizontalPodAutoscaler surveille le CPU : au-delà de 60 %, il ajoute des Pods Harvest, jusqu'à 5. »*

Pendant ce temps, montrer dans le Terminal A les nouveaux Pods `harvest` qui apparaissent.

*« Fraud monte aussi alors qu'il ne reçoit aucune requête HTTP : chaque récolte publie un événement que Fraud doit traiter. La charge se propage par le bus d'événements. Après la charge, Kubernetes attend une minute avant de retirer des Pods : il monte vite et descend lentement. »*

Arrêter la surveillance avec **Ctrl+C**. Si la charge ne suffit pas à faire monter le CPU, baisser la cible juste pour la démo (à la fin, remettre la valeur normale avec `kubectl apply -f k8s/base/04-hpa.yaml`) :
```powershell
Set-Content hpa.json '{"spec":{"metrics":[{"type":"Resource","resource":{"name":"cpu","target":{"type":"Utilization","averageUtilization":20}}}]}}'
kubectl -n olivechain patch hpa harvest --type merge --patch-file hpa.json
```

### Étape 8 : mise à jour sans coupure (rolling update) (2 min)

```powershell
kubectl -n olivechain set env deploy/fraud APP_VERSION=v1.1 MAX_YIELD=0.24
kubectl -n olivechain rollout status deploy/fraud
curl.exe http://localhost:8080/api/fraud/rules
```
*« Je déploie une nouvelle version de Fraud avec un seuil plus strict. Kubernetes remplace les Pods un par un : un nouveau Pod doit être prêt (readiness probe) avant qu'un ancien soit arrêté. Le service n'est jamais coupé. La réponse montre la version v1.1 et le seuil 0.24. »*

```powershell
kubectl -n olivechain rollout history deploy/fraud
kubectl -n olivechain rollout undo deploy/fraud
```
*« Et si la nouvelle version pose problème, retour arrière en une commande. »*

### Étape 9 : déploiement canary avec Istio (3 min)

```powershell
kubectl apply -f k8s/demo/trace-v2.yaml
kubectl apply -f k8s/demo/canary-10.yaml
```
*« Je déploie une version 2 de Trace à côté de la version 1. Istio lui envoie seulement 10 % du trafic. Je ne change que des poids dans le VirtualService. »*

Compter sur 50 requêtes (attendre 20 secondes que le Pod v2 soit prêt) :
```powershell
1..50 | ForEach-Object { (Invoke-WebRequest http://localhost:8080/ -UseBasicParsing).Content -match "Trace v2" } | Group-Object | Select-Object Name, Count
```
`True` = servi par la v2 (environ 5), `False` = la v1 (environ 45).

```powershell
kubectl apply -f k8s/demo/canary-50.yaml
```
Relancer la ligne de comptage : environ 25 / 25. Ouvrir http://localhost:8080 et actualiser plusieurs fois : le **badge doré « Trace v2 »** apparaît une fois sur deux.

```powershell
kubectl apply -f k8s/demo/canary-100.yaml
kubectl apply -f k8s/istio/virtual-service.yaml
```
*« 100 % sur la v2 quand on est confiant, ou retour immédiat à la v1 avec le fichier d'origine. C'est Istio qui répartit le trafic, sans toucher au code. On fait le canary sur Trace, pas sur Fraud, car Istio répartit du trafic HTTP, et Fraud reçoit surtout des événements Dapr. »*

### Étape 10 : observabilité et sécurité (3 min)

**Kiali** (onglet du navigateur) : menu **Graph**, namespace **olivechain**, cocher **Display → Security** et **Traffic Animation**.
*« Kiali dessine le graphe réel du trafic entre services. Les cadenas indiquent que tout le trafic est chiffré en mTLS par Istio. »* Montrer aussi **Overview** : « mTLS is enabled for this namespace ».

**Grafana** (onglet) : tableau de bord OliveChain.
*« Les métriques métier : kilos d'olives par région, litres pressés, bouteilles, alertes de fraude par règle, et en bas la boutique : commandes, chiffre d'affaires, produits retirés. Plus les requêtes par seconde, la latence p95 et les erreurs 5xx de chaque service. »*

**Jaeger** (dans un terminal libre) :
```powershell
istioctl dashboard jaeger
```
Choisir un service (par exemple `trace`) puis **Find Traces** : *« Une seule requête de scan traverse plusieurs services : on voit le temps passé dans chacun. »*

**Preuve du mTLS STRICT** (attendre environ 20 secondes la première fois) :
```powershell
kubectl run intrus --rm -it --restart=Never --image=curlimages/curl -n default -- curl -sS -m 5 http://harvest.olivechain/health
```
*« Un Pod en dehors du mesh, sans certificat Istio, essaie d'appeler Harvest : la connexion est refusée. Seuls les services du mesh, authentifiés par certificat, peuvent se parler. »*

### Étape 11 : quelques commandes d'administration (1 min)

```powershell
kubectl -n olivechain get all
kubectl -n olivechain get hpa
kubectl -n olivechain get components,configurations,resiliencies
kubectl -n olivechain get gateway,virtualservice,destinationrule,peerauthentication
kubectl -n olivechain logs -l app=fraud -c fraud --tail 20
```
*« Les objets Kubernetes, les autoscalers, les composants Dapr (pubsub, statestore, résilience), les objets Istio, et les logs de Fraud où l'on voit les alertes. »*

### Étape 12 : conclusion (1 min)

**Montrer** le rapport PDF et le dépôt GitHub.

*« Pour résumer : une architecture de 8 microservices déployée et administrée sur Kubernetes. Dapr pour la communication par événements et l'invocation de services, Istio pour la sécurité mTLS, le routage et le canary, Prometheus, Grafana, Kiali et Jaeger pour la supervision. Nous avons démontré la détection de fraude, la résilience, l'autoscaling, les mises à jour sans coupure et le déploiement canary. Comme évolutions : une chaîne CI/CD avec GitHub Actions, un cluster managé dans le cloud avec HTTPS, et un vrai paiement en ligne pour la boutique. Merci, je suis prête pour vos questions. »*

---

## 4. Questions probables du prof, avec les réponses

**Pourquoi Dapr si on a déjà Istio ?**
Ils ne font pas la même chose. Dapr est une couche applicative : pub/sub, état, appel d'un service par son nom ; le code devient indépendant de Redis. Istio est une couche réseau : mTLS, routage, retries, canary, télémétrie, sans modifier le code. Le mTLS de Dapr est désactivé pour ne pas chiffrer deux fois.

**Pourquoi des microservices et pas une seule application ?**
Chaque acteur est un domaine différent. On peut mettre à jour Fraud sans arrêter le reste, multiplier seulement Harvest pendant la récolte, et une panne du laboratoire n'empêche pas les agriculteurs de déclarer.

**Synchrone ou asynchrone : comment avez-vous choisi ?**
Synchrone (Service Invocation) quand on a besoin de la réponse tout de suite : le moulin vérifie que la récolte existe, la page de scan, le contrôle avant expédition ou avant une commande. Asynchrone (Pub/Sub) pour informer : le producteur ne connaît pas ses abonnés, on peut en ajouter (la boutique) sans toucher au code.

**Que se passe-t-il si un événement arrive deux fois ?**
Dapr livre « au moins une fois ». Les abonnés sont idempotents : Fraud ne lève pas deux fois la même alerte, Notification ignore un identifiant déjà vu, la boutique fait un `INSERT ... ON CONFLICT DO NOTHING`.

**Et si l'événement de fraude arrive en retard ?**
C'est la cohérence à terme. On la compense : Batch revérifie le blocage à chaque lecture, et l'expédition comme la commande en ligne font un contrôle synchrone auprès de Fraud.

**Que se passe-t-il si Redis tombe ?**
Les publications échouent et la politique de résilience Dapr réessaie. Redis a un volume persistant (PVC) avec AOF. En production : Redis en cluster ou un broker managé, en changeant seulement `pubsub.yaml`.

**Pourquoi PostgreSQL pour la boutique et pas Redis ?**
Une commande doit baisser le stock et enregistrer la commande dans une seule transaction (ACID). `SELECT ... FOR UPDATE` empêche deux clients d'acheter la dernière bouteille en même temps. C'est la persistance polyglotte : chaque service choisit son stockage.

**Comment Kubernetes sait qu'un Pod est prêt ou malade ?**
La liveness probe (`/health`) : si elle échoue, Kubernetes redémarre le conteneur. La readiness probe (`/ready`, qui vérifie aussi le sidecar Dapr) : tant qu'elle échoue, le Pod ne reçoit pas de trafic.

**Comment fonctionne l'HPA ?**
metrics-server mesure le CPU des Pods. Au-delà de 60 % de la ressource demandée (`requests`), l'HPA ajoute des Pods, entre un minimum et un maximum. Une fenêtre de stabilisation évite de retirer des Pods trop vite.

**Comment sont gérés les secrets ?**
Le mot de passe Redis et celui de PostgreSQL sont dans des Secrets Kubernetes, lus par les composants Dapr et injectés en variables d'environnement. En production : Vault ou Sealed Secrets.

**Pourquoi pas une blockchain ?**
Le besoin est la traçabilité et la détection d'incohérences, pas la décentralisation entre acteurs qui ne se font pas confiance. Un journal d'événements central suffit ; une blockchain serait une évolution possible.

**Comment passer en production ?**
Registry d'images (Docker Hub ou GHCR), CI/CD avec GitHub Actions (tests, build, push) et Argo CD pour déployer, cluster managé (AKS, GKE, EKS), HTTPS sur la gateway avec cert-manager, Redis et PostgreSQL managés.

---

## 5. Si quelque chose ne marche pas

| Problème | Solution |
|---|---|
| `demo.py` affiche `Cible : Docker Compose` ou des 404 | Dans ce terminal : `$env:GATEWAY="http://localhost:8080"` |
| http://localhost:8080 ne répond plus | La fenêtre port-forward s'est fermée : `kubectl -n istio-system port-forward --address 0.0.0.0 svc/istio-ingressgateway 8080:80` |
| `istioctl` n'est pas reconnu | `$env:Path += ";D:\istio-1.23.2\bin;C:\dapr"` |
| Un Pod reste en `0/3` ou `CrashLoopBackOff` | `kubectl -n olivechain rollout restart deploy/<nom>` puis attendre 1 minute |
| Le PC rame pendant la charge HPA | Arrêter la charge (Ctrl+C), puis `kubectl -n olivechain scale deploy harvest --replicas=2` |
| La boutique est vide | `python scripts/demo.py catalogue` |
| Le téléphone ne trouve pas le serveur | Même Wi-Fi que le PC, sinon partage de connexion du téléphone, puis `scripts\scan-telephone.ps1 -Kubernetes` |
| Kubernetes ne démarre pas du tout | **Plan B : Docker Compose** (ci-dessous) |

### Plan B : tout montrer avec Docker Compose

Toutes les démos fonctionnelles marchent aussi sans Kubernetes :
```powershell
minikube stop
Remove-Item Env:GATEWAY -ErrorAction SilentlyContinue
docker compose up -d
python scripts/demo.py catalogue
python scripts/demo.py normal
python scripts/demo.py fraud
python scripts/demo.py retrait
python scripts/demo.py panne fraud
python scripts/demo.py fraud
python scripts/demo.py reprise fraud
```
Adresses : tableau de bord http://localhost:8080, boutique http://localhost:8090/boutique/, Grafana http://localhost:3000, Prometheus http://localhost:9090, Zipkin http://localhost:9411, Swagger http://localhost:8001/docs (8001 à 8006).

*« En local, chaque service a son sidecar Dapr dans un conteneur qui partage son réseau, exactement comme dans un Pod Kubernetes. »* Montrer ensuite les manifests Kubernetes et Istio dans VS Code, et les captures du rapport (Kiali, HPA, canary) pour la partie cluster.

---

## 6. Après la soutenance

```powershell
minikube stop
docker compose down
```
Tout est conservé. Pour tout effacer un jour : `minikube delete`.

---

## Aide-mémoire : les commandes de démo dans l'ordre

```powershell
# préparation
powershell -ExecutionPolicy Bypass -File scripts\start-demo.ps1
$env:GATEWAY="http://localhost:8080"
$env:Path += ";D:\istio-1.23.2\bin;C:\dapr"
python scripts/demo.py catalogue
powershell -ExecutionPolicy Bypass -File scripts\scan-telephone.ps1 -Kubernetes

# démo
python scripts/demo.py normal
python scripts/demo.py fraud
python scripts/demo.py overbottle
python scripts/demo.py acheter
python scripts/demo.py retrait
python scripts/demo.py panne fraud
python scripts/demo.py fraud
python scripts/demo.py reprise fraud
kubectl -n olivechain get hpa -w          # dans un autre terminal
python scripts/demo.py load 120
kubectl -n olivechain set env deploy/fraud APP_VERSION=v1.1 MAX_YIELD=0.24
kubectl -n olivechain rollout status deploy/fraud
kubectl -n olivechain rollout undo deploy/fraud
kubectl apply -f k8s/demo/trace-v2.yaml
kubectl apply -f k8s/demo/canary-10.yaml
kubectl apply -f k8s/demo/canary-50.yaml
kubectl apply -f k8s/istio/virtual-service.yaml
istioctl dashboard jaeger
kubectl run intrus --rm -it --restart=Never --image=curlimages/curl -n default -- curl -sS -m 5 http://harvest.olivechain/health

# fin
minikube stop
```
