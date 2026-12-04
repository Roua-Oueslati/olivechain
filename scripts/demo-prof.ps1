# ============================================================================
#  OliveChain : LE script de la soutenance (menu)
#
#  Dans VS Code, ouvrir un terminal dans le dossier du projet, puis taper :
#      powershell -ExecutionPolicy Bypass -File scripts\demo-prof.ps1
#
#  Taper 0 pour tout préparer, Docker compris (une fois, 10 min avant), puis les chiffres
#  1, 2, 3... dans l'ordre devant le prof. Le texte JAUNE est à dire au prof.
# ============================================================================
Set-Location (Split-Path $PSScriptRoot -Parent)
$env:Path += ";D:\istio-1.23.2\bin;C:\dapr"
$env:MINIKUBE_HOME = "D:\minikube"
$env:GATEWAY = "http://localhost:8080"
$env:PAUSE = "1.2"
$ISTIO = "D:\istio-1.23.2"

function Titre($t)  { Write-Host ""; Write-Host ("=" * 70) -ForegroundColor DarkGreen; Write-Host "  $t" -ForegroundColor Green; Write-Host ("=" * 70) -ForegroundColor DarkGreen }
function Montre($t) { Write-Host ""; Write-Host "  MONTRE : $t" -ForegroundColor Cyan }
function Dis($t)    { Write-Host ""; Write-Host "  A DIRE AU PROF :" -ForegroundColor Yellow; Write-Host "  « $t »" -ForegroundColor Yellow }
function Attends($t = "Appuie sur Entrée pour continuer") { Write-Host ""; Read-Host "  >> $t" | Out-Null }
function Fenetre($titre, $cmd) {
    Start-Process powershell -ArgumentList "-NoExit", "-Command", "`$host.UI.RawUI.WindowTitle='$titre'; `$env:Path += ';D:\istio-1.23.2\bin;C:\dapr'; `$env:MINIKUBE_HOME='D:\minikube'; $cmd"
}
function Demo($nom) { python scripts/demo.py $nom }

# ---------------------------------------------------------------------------
function Preparer {
    Titre "0. PRÉPARATION (à faire AVANT l'arrivée du prof, 5 à 15 minutes)"
    Write-Host "`n[0/7] Démarrage de Docker Desktop..." -ForegroundColor Green
    docker info *> $null
    if ($LASTEXITCODE -ne 0) {
        $dd = "$env:ProgramFiles\Docker\Docker\Docker Desktop.exe"
        if (Test-Path $dd) { Start-Process $dd } else { Write-Host "  Lance Docker Desktop à la main (menu Démarrer)." -ForegroundColor Yellow }
        Write-Host "  Attente de Docker (1 à 2 minutes)..."
        for ($i = 0; $i -lt 60; $i++) {
            Start-Sleep -Seconds 5
            docker info *> $null
            if ($LASTEXITCODE -eq 0) { break }
            Write-Host "." -NoNewline
        }
        Write-Host ""
        if ($LASTEXITCODE -ne 0) { Write-Host "  Docker ne répond pas. Ouvre Docker Desktop, attends l'icône verte, puis retape 0." -ForegroundColor Red; Attends; return }
    }
    Write-Host "  OK, Docker est lancé."

    Write-Host "`n[1/7] Démarrage de minikube..." -ForegroundColor Green
    $st = minikube status --format "{{.Host}}" 2>$null
    if ($st -ne "Running") { minikube start }
    kubectl config use-context minikube | Out-Null

    Write-Host "`n[2/7] Vérification de la boutique (Shop + PostgreSQL) et du CRM (Customer) dans le cluster..." -ForegroundColor Green
    $shop = kubectl -n olivechain get deploy customer --ignore-not-found 2>$null
    if (-not $shop) {
        Write-Host "  Première fois : construction et chargement des images (5 à 10 minutes)..."
        docker compose build
        foreach ($s in "harvest", "mill", "lab", "batch", "fraud", "trace", "notification", "shop", "customer") {
            Write-Host "  chargement olivechain/${s}:1.0"
            minikube image load "olivechain/${s}:1.0"
        }
        docker pull postgres:16-alpine
        minikube image load postgres:16-alpine
        kubectl apply -f k8s/base/
        kubectl apply -f k8s/dapr/
        kubectl apply -f k8s/services/
        kubectl apply -f k8s/istio/
        kubectl -n olivechain rollout restart deploy
    } else { Write-Host "  OK, la boutique et le CRM sont déjà déployés." }

    Write-Host "`n[3/7] Outils de supervision (Prometheus, Grafana, Kiali, Jaeger)..." -ForegroundColor Green
    foreach ($a in "prometheus", "grafana", "kiali", "jaeger") {
        $d = kubectl -n istio-system get deploy $a --ignore-not-found 2>$null
        if (-not $d) { Write-Host "  installation de $a"; kubectl apply -f "$ISTIO\samples\addons\$a.yaml" | Out-Null }
    }

    Write-Host "`n[4/7] Attente que tous les Pods soient prêts (jusqu'à 10 minutes)..." -ForegroundColor Green
    kubectl -n olivechain wait --for=condition=available deploy --all --timeout=600s
    kubectl -n istio-system wait --for=condition=available deploy --all --timeout=300s | Out-Null
    kubectl -n olivechain get pods

    # Docker Compose (lancé un autre jour) redémarre tout seul avec Docker Desktop : il occupe
    # le port 8080 (à la place du cluster) et beaucoup de mémoire. On l'arrête (données conservées).
    Write-Host "`n  Arrêt de la version Docker Compose (elle prendrait le port 8080 et la mémoire)..."
    docker compose down 2>$null | Out-Null
    $owner = Get-NetTCPConnection -LocalPort 8080 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($owner -and (Get-Process -Id $owner.OwningProcess -ErrorAction SilentlyContinue).ProcessName -ne "kubectl") {
        Write-Host "  ATTENTION : un autre programme utilise le port 8080 ($((Get-Process -Id $owner.OwningProcess).ProcessName)). Ferme-le puis retape 0." -ForegroundColor Red
    }

    Write-Host "`n[5/7] Ouverture des fenêtres : accès au cluster, Kiali, Grafana, surveillance des Pods..." -ForegroundColor Green
    if (-not (Get-NetTCPConnection -LocalPort 8080 -State Listen -ErrorAction SilentlyContinue)) {
        Fenetre "ACCES CLUSTER - NE PAS FERMER" "kubectl -n istio-system port-forward --address 0.0.0.0 svc/istio-ingressgateway 8080:80"
        Start-Sleep -Seconds 6
    }
    Fenetre "KIALI" "istioctl dashboard kiali"
    Fenetre "GRAFANA" "istioctl dashboard grafana"
    Fenetre "PODS" "kubectl -n olivechain get pods -w"
    Start-Sleep -Seconds 5

    Write-Host "`n[6/7] Remplissage de la boutique (si elle est vide)..." -ForegroundColor Green
    $n = 0
    try { $n = @(Invoke-RestMethod "http://localhost:8080/api/shop/products" -TimeoutSec 10).Count } catch {}
    if ($n -lt 4) { $env:PAUSE = "0.2"; Demo catalogue; $env:PAUSE = "1.2" } else { Write-Host "  OK, $n produits déjà en vente." }

    Write-Host "`n[7/7] Ouverture du navigateur..." -ForegroundColor Green
    Start-Process "http://localhost:8080"
    Start-Process "http://localhost:8080/boutique/"

    Write-Host ""
    Write-Host "  TOUT EST PRÊT." -ForegroundColor Green
    Write-Host "  - Dans Grafana (1re fois seulement) : Dashboards > New > Import > Upload JSON file" -ForegroundColor Gray
    Write-Host "    > monitoring\grafana\dashboards\olivechain.json > Prometheus > Import" -ForegroundColor Gray
    Write-Host "  - Pour scanner avec le téléphone : choix T dans le menu." -ForegroundColor Gray
    Attends
}

# ---------------------------------------------------------------------------
function D1 {
    Titre "1. PRÉSENTATION DU PROJET"
    Montre "le diagramme docs\img\c4-2-containers.png (ouvre-le dans VS Code)"
    Dis "OliveChain est une plateforme de traçabilité de l'huile d'olive tunisienne. Chaque acteur de la filière déclare son étape : agriculteur, moulin, laboratoire, embouteilleur, exportateur. Chaque bouteille a un QR code : le consommateur le scanne et voit tout le parcours, de l'olivier à la bouteille."
    Dis "Le vrai problème, c'est la fraude. 500 kg d'olives donnent environ 100 litres d'huile. Si un moulin déclare 300 litres, c'est impossible : notre service Fraud le détecte et bloque les lots. Et une boutique en ligne vend les bouteilles et retire toute seule un produit suspect."
    Dis "Techniquement : 8 microservices Python FastAPI, dans Docker, orchestrés par Kubernetes, qui communiquent avec Dapr, dans un service mesh Istio, supervisés avec Prometheus, Grafana, Kiali et Jaeger."
    Attends
}

function D2 {
    Titre "2. L'ARCHITECTURE ET LE CODE"
    Montre "dans VS Code, le dossier services\ (un dossier = un microservice)"
    Dis "Un microservice par acteur : Harvest, Mill, Lab, Batch, Fraud, Trace, Notification, et Shop pour la boutique. Chacun a ses propres données et se déploie indépendamment."
    Montre "le fichier services\common\olive_common.py"
    Dis "Le code ne connaît ni Redis ni l'adresse des autres services. Il parle seulement à son sidecar Dapr sur localhost:3500 : publier un événement, sauvegarder un état, appeler un service par son nom. Pour passer de Redis à Kafka, on change un fichier YAML, pas le code."
    Montre "le fichier k8s\services\harvest.yaml"
    Dis "Chaque Deployment a les annotations Dapr qui injectent le sidecar, des sondes liveness et readiness, des limites CPU et mémoire pour l'autoscaling, et une mise à jour progressive sans coupure."
    Write-Host ""
    kubectl -n olivechain get pods
    Dis "3 sur 3 : dans chaque Pod il y a mon application, le sidecar Dapr et le proxy Envoy d'Istio."
    Attends
}

function D3 {
    Titre "3. LE PARCOURS NORMAL D'UNE BOUTEILLE"
    Dis "L'agriculteur déclare 500 kg, le moulin 100 litres, le laboratoire certifie extra vierge, l'embouteilleur crée 100 bouteilles avec QR code, l'exportateur expédie au Canada. Chaque étape publie un événement Dapr."
    Demo normal
    Montre "le tableau de bord http://localhost:8080 (actualiser) : le lot SHIPPED avec son QR code. Scanne-le avec le téléphone."
    Dis "Le service Trace n'a pas de base de données : il reconstruit l'historique en interrogeant les autres services en parallèle, par Service Invocation Dapr."
    Attends
}

function D4 {
    Titre "4. LA DÉTECTION DE FRAUDE"
    Dis "Ici le moulin déclare 300 litres pour 500 kg : 0,60 litre par kg, plus du double du maximum. Fraud reçoit l'événement, calcule, et publie FraudSuspected."
    Demo fraud
    Dis "Batch a bloqué le pressage : l'embouteilleur reçoit un refus, erreur 409. Notification alerte l'ONH."
    Attends "Entrée pour le 2e cas de fraude (sur-embouteillage)"
    Demo overbottle
    Dis "L'embouteilleur a mis 250 litres en bouteilles alors que le moulin n'en a pressé que 100 : de l'huile a été ajoutée. Les deux lots sont bloqués."
    Montre "le tableau de bord : alertes rouges. Scanne un lot bloqué : « Lot bloqué : suspicion de fraude »."
    Attends
}

function D5 {
    Titre "5. LA BOUTIQUE EN LIGNE"
    Montre "http://localhost:8080/boutique/ : clique une huile, montre le QR code, scanne-le, ajoute au panier, passe la commande."
    Dis "La boutique est le 8e microservice, avec sa propre base PostgreSQL. Chaque lot mis en bouteille devient automatiquement un produit, car la boutique est abonnée à l'événement BatchBottled. Une commande est une transaction SQL : le stock baisse et la commande est enregistrée ensemble, ou rien du tout."
    Attends "Entrée pour une commande en ligne de commande (le stock baisse)"
    Demo acheter
    Attends "Entrée pour LE MOMENT FORT : le retrait automatique"
    Write-Host "  Pendant la pause du script : ouvre dans la boutique la fiche de la NOUVELLE huile (Chemlali, Sfax)," -ForegroundColor Cyan
    Write-Host "  puis reviens ici et appuie sur Entrée. Attends 8 secondes sans toucher la page." -ForegroundColor Cyan
    Demo retrait
    Dis "L'embouteilleur a triché sur le même pressage : Fraud publie FraudSuspected, et la boutique, abonnée à cet événement, retire le produit toute seule. Je n'ai modifié aucune ligne des 7 autres services pour ajouter la boutique : c'est l'intérêt de l'architecture événementielle."
    Attends
}

function DCRM {
    Titre "5 bis. LE CRM CLIENTS (service Customer)"
    Dis "Le projet est un CRM cloud native : le 9e microservice, Customer, gère la relation client. Il est abonné à l'événement OrderPlaced : à chaque commande, il crée ou met à jour la fiche du client, son historique d'achats, ses points de fidélité et son segment (nouveau, régulier, fidèle, VIP). Il ne lit jamais la base de la boutique : une base par microservice."
    Demo crm
    Montre "http://localhost:8080/crm : indicateurs, segments, villes, liste des clients. Clique un client : sa fiche, son historique, ses interactions."
    Attends "Entrée pour le rappel produit (client à prévenir après une fraude)"
    Demo rappel
    Dis "Sami a acheté deux bouteilles, puis le lot est bloqué pour fraude. Le CRM est aussi abonné à FraudSuspected : il retrouve tout seul les clients qui ont acheté ce pressage et les met dans la liste « à contacter ». Le service client les appelle pour un remboursement."
    Montre "http://localhost:8080/crm : encadré rouge « Rappel produit ». Et la boutique, menu Fidélité : saisir sami.haddad@example.com."
    Attends
}

function D6 {
    Titre "6. RÉSILIENCE : AUCUN ÉVÉNEMENT PERDU"
    Dis "Je simule une panne : Kubernetes met le service Fraud à zéro Pod."
    Demo "panne"
    Start-Sleep -Seconds 5
    Dis "Un moulin fraudeur pendant la panne : personne ne surveille, le lot est créé."
    Demo fraud
    Attends "Entrée pour redémarrer Fraud"
    python scripts/demo.py reprise fraud
    Dis "Les événements étaient restés dans Redis Streams. Au redémarrage, Dapr les a relivrés à Fraud : le lot est passé en BLOCKED. Aucun événement perdu."
    Attends
}

function D7 {
    Titre "7. AUTOSCALING (HPA) : LA SAISON DE RÉCOLTE"
    Fenetre "HPA" "kubectl -n olivechain get hpa -w"
    Dis "De novembre à janvier, toutes les coopératives déclarent leurs récoltes. Je simule cette charge pendant 2 minutes. L'autoscaler surveille le CPU : au-delà de 60 %, il ajoute des Pods Harvest, jusqu'à 5."
    Montre "la fenêtre HPA et la fenêtre PODS : de nouveaux Pods harvest apparaissent."
    python scripts/demo.py load 120
    Dis "Fraud peut monter aussi alors qu'il ne reçoit aucune requête HTTP : chaque récolte publie un événement que Fraud doit traiter. Après la charge, Kubernetes attend une minute avant de retirer des Pods."
    Attends
}

function D8 {
    Titre "8. MISE À JOUR SANS COUPURE (ROLLING UPDATE)"
    Dis "Je déploie une nouvelle version de Fraud, avec un seuil plus strict. Kubernetes remplace les Pods un par un : un nouveau Pod doit être prêt avant qu'un ancien soit arrêté. Le service n'est jamais coupé."
    kubectl -n olivechain set env deploy/fraud APP_VERSION=v1.1 MAX_YIELD=0.24
    kubectl -n olivechain rollout status deploy/fraud
    Write-Host ""
    curl.exe -s http://localhost:8080/api/fraud/rules
    Write-Host ""
    Dis "La nouvelle version v1.1 répond, avec le seuil 0.24."
    Attends "Entrée pour le retour arrière"
    kubectl -n olivechain rollout history deploy/fraud
    kubectl -n olivechain rollout undo deploy/fraud
    kubectl -n olivechain rollout status deploy/fraud
    Dis "Si une version pose problème : retour arrière en une seule commande."
    Attends
}

function Compter {
    $r = 1..50 | ForEach-Object { try { (Invoke-WebRequest http://localhost:8080/ -UseBasicParsing -TimeoutSec 10).Content -match "Trace v2" } catch { $false } }
    $v2 = @($r | Where-Object { $_ }).Count
    Write-Host ("  Sur 50 requêtes : {0} vers la v1, {1} vers la v2" -f (50 - $v2), $v2) -ForegroundColor White
}

function D9 {
    Titre "9. DÉPLOIEMENT CANARY AVEC ISTIO"
    Dis "Je déploie une version 2 de Trace à côté de la version 1. Istio ne lui envoie que 10 % du trafic : je change seulement des poids dans le VirtualService."
    kubectl apply -f k8s/demo/trace-v2.yaml
    kubectl apply -f k8s/demo/canary-10.yaml
    kubectl -n olivechain rollout status deploy/trace-v2
    Start-Sleep -Seconds 5
    Compter
    Attends "Entrée pour passer à 50 %"
    kubectl apply -f k8s/demo/canary-50.yaml
    Start-Sleep -Seconds 3
    Compter
    Montre "http://localhost:8080 et actualise plusieurs fois : le badge doré « Trace v2 » apparaît une fois sur deux."
    Attends "Entrée pour revenir à 100 % v1"
    kubectl apply -f k8s/istio/virtual-service.yaml
    Dis "Quand on est confiant on passe à 100 %, sinon retour immédiat à la v1. C'est Istio qui répartit le trafic, sans toucher au code."
    Attends
}

function D10 {
    Titre "10. SUPERVISION ET SÉCURITÉ"
    Montre "la fenêtre KIALI : menu Graph, namespace olivechain, Display > Security et Traffic Animation."
    Dis "Kiali dessine le trafic réel entre les services. Les cadenas montrent que tout est chiffré en mTLS par Istio."
    Montre "la fenêtre GRAFANA : tableau de bord OliveChain."
    Dis "Les métriques métier : olives par région, litres pressés, bouteilles, alertes de fraude, et pour la boutique : commandes, chiffre d'affaires, produits retirés. Plus les requêtes par seconde, la latence et les erreurs de chaque service."
    Attends "Entrée pour ouvrir Jaeger (traces distribuées)"
    Fenetre "JAEGER" "istioctl dashboard jaeger"
    Dis "Une seule requête traverse plusieurs services : Jaeger montre le temps passé dans chacun."
    Attends "Entrée pour la preuve du mTLS (environ 20 secondes)"
    Dis "Un Pod en dehors du mesh, sans certificat Istio, essaie d'appeler Harvest."
    kubectl run intrus --rm -i --restart=Never --image=curlimages/curl -n default -- curl -sS -m 5 http://harvest.olivechain/health
    Dis "Connexion refusée : seuls les services du mesh, authentifiés par certificat, peuvent se parler."
    Attends
}

function D11 {
    Titre "11. COMMANDES D'ADMINISTRATION"
    kubectl -n olivechain get deploy,svc,hpa
    Write-Host ""
    kubectl -n olivechain get components,configurations,resiliencies
    Write-Host ""
    kubectl -n olivechain get gateway,virtualservice,destinationrule,peerauthentication
    Dis "Les objets Kubernetes et les autoscalers, les composants Dapr (bus d'événements, stockage, résilience) et les objets Istio (gateway, routes, mTLS)."
    Attends
}

function D12 {
    Titre "12. CONCLUSION"
    Montre "le rapport PDF et le dépôt GitHub."
    Dis "Pour résumer : 8 microservices déployés et administrés sur Kubernetes. Dapr pour les événements et l'appel entre services, Istio pour la sécurité, le routage et le canary, et Prometheus, Grafana, Kiali et Jaeger pour la supervision. Nous avons démontré la détection de fraude, la résilience, l'autoscaling, les mises à jour sans coupure et le canary. Évolutions possibles : CI/CD avec GitHub Actions, un cluster dans le cloud avec HTTPS, et un vrai paiement pour la boutique. Merci, je suis prête pour vos questions."
    Attends
}

function Reset {
    Titre "REMISE À ZÉRO : effacer toutes les données de test"
    Write-Host "  Efface tous les lots, alertes, notifications, produits et commandes (Redis + PostgreSQL)." -ForegroundColor Gray
    Write-Host "  Les programmes et le cluster ne sont pas touchés." -ForegroundColor Gray
    $ok = Read-Host "`n  Tape oui pour confirmer"
    if ($ok -ne "oui") { Write-Host "  Annulé."; Attends; return }

    Write-Host "`n[1/4] Vidage de Redis (lots, alertes, événements)..." -ForegroundColor Green
    kubectl -n olivechain exec deploy/redis -c redis -- redis-cli -a Olive-Ch41n-2026 --no-auth-warning FLUSHALL

    Write-Host "`n[2/4] Vidage de PostgreSQL (produits et commandes de la boutique)..." -ForegroundColor Green
    kubectl -n olivechain exec deploy/postgres -c postgres -- psql -U olive -d shop -c "TRUNCATE order_items, orders, products RESTART IDENTITY CASCADE;"

    Write-Host "`n[3/4] Redémarrage des microservices (2 à 4 minutes)..." -ForegroundColor Green
    $apps = "harvest", "mill", "lab", "batch", "fraud", "trace", "notification", "shop", "customer"
    foreach ($a in $apps) { kubectl -n olivechain rollout restart "deploy/$a" | Out-Null }
    foreach ($a in $apps) { kubectl -n olivechain rollout status "deploy/$a" --timeout=300s }
    Start-Sleep -Seconds 15

    Write-Host "`n[4/4] Nouvelle boutique propre (12 huiles, rien de bloqué)..." -ForegroundColor Green
    $env:PAUSE = "0.2"; Demo catalogue; $env:PAUSE = "1.2"
    Write-Host "`n  C'est propre : actualise le tableau de bord et la boutique dans le navigateur." -ForegroundColor Green
    Attends
}

function Telephone { powershell -ExecutionPolicy Bypass -File scripts\scan-telephone.ps1 -Kubernetes; Attends }

function Arreter {
    Titre "ARRÊT"
    Get-Process powershell -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -match "ACCES CLUSTER|KIALI|GRAFANA|PODS|HPA|JAEGER" } | Stop-Process -ErrorAction SilentlyContinue
    minikube stop
    Write-Host "  Tout est arrêté et conservé. La prochaine fois : relancer ce script et taper 0." -ForegroundColor Green
    Attends
}

# ---------------------------------------------------------------------------
while ($true) {
    Clear-Host
    Write-Host ""
    Write-Host "   OLIVECHAIN : DÉMO POUR LE PROF" -ForegroundColor Green
    Write-Host "   ------------------------------"
    Write-Host "   0  Préparer tout (AVANT le prof)"
    Write-Host "   T  Rendre les QR codes scannables au téléphone"
    Write-Host "   R  Remettre à zéro (effacer les lots bloqués et les essais)"
    Write-Host ""
    Write-Host "   1  Présentation du projet"
    Write-Host "   2  Architecture et code"
    Write-Host "   3  Parcours normal d'une bouteille (+ scan)"
    Write-Host "   4  Détection de fraude"
    Write-Host "   5  Boutique en ligne (+ retrait automatique)"
    Write-Host "   C  CRM clients (fiches, fidélité, rappel produit)"
    Write-Host "   6  Résilience (panne de Fraud)"
    Write-Host "   7  Autoscaling HPA"
    Write-Host "   8  Mise à jour sans coupure"
    Write-Host "   9  Canary Istio"
    Write-Host "   10 Supervision (Kiali, Grafana, Jaeger) et mTLS"
    Write-Host "   11 Commandes d'administration"
    Write-Host "   12 Conclusion"
    Write-Host ""
    Write-Host "   A  Arrêter tout (après la démo)      Q  Quitter le menu"
    Write-Host ""
    $c = (Read-Host "   Ton choix").Trim().ToUpper()
    switch ($c) {
        "0" { Preparer }
        "T" { Telephone }
        "R" { Reset }
        "1" { D1 }
        "2" { D2 }
        "C" { DCRM }
        "3" { D3 }
        "4" { D4 }
        "5" { D5 }
        "6" { D6 }
        "7" { D7 }
        "8" { D8 }
        "9" { D9 }
        "10" { D10 }
        "11" { D11 }
        "12" { D12 }
        "A" { Arreter }
        "Q" { return }
    }
}
