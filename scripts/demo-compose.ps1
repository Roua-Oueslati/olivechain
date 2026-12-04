# ============================================================================
#  OliveChain : LE script de la soutenance, version DOCKER COMPOSE (menu)
#  (même menu que demo-prof.ps1, mais sans minikube / kubectl / Istio)
#
#  Dans VS Code, ouvrir un terminal dans le dossier du projet, puis taper :
#      powershell -ExecutionPolicy Bypass -File scripts\demo-compose.ps1
#
#  Taper 0 pour tout préparer, Docker compris (une fois, 5 à 10 min avant), puis les chiffres
#  1, 2, 3... dans l'ordre devant le prof. Le texte JAUNE est à dire au prof.
# ============================================================================
Set-Location (Split-Path $PSScriptRoot -Parent)
Remove-Item Env:GATEWAY -ErrorAction SilentlyContinue   # mode Docker Compose : chaque service sur son port
$env:PAUSE = "1.2"
$env:PYTHONIOENCODING = "utf-8"

$SERVICES = "harvest", "mill", "lab", "batch", "fraud", "trace", "notification", "shop", "customer"
$PORTS = @{ harvest = 8001; mill = 8002; lab = 8003; batch = 8004; fraud = 8005; notification = 8006; customer = 8007; trace = 8080; shop = 8090 }

function Titre($t)  { Write-Host ""; Write-Host ("=" * 70) -ForegroundColor DarkGreen; Write-Host "  $t" -ForegroundColor Green; Write-Host ("=" * 70) -ForegroundColor DarkGreen }
function Montre($t) { Write-Host ""; Write-Host "  MONTRE : $t" -ForegroundColor Cyan }
function Dis($t)    { Write-Host ""; Write-Host "  A DIRE AU PROF :" -ForegroundColor Yellow; Write-Host "  « $t »" -ForegroundColor Yellow }
function Cmd($t)    { Write-Host ""; Write-Host "  PS> $t" -ForegroundColor DarkGray }
function Attends($t = "Appuie sur Entrée pour continuer") { Write-Host ""; Read-Host "  >> $t" | Out-Null }
function Fenetre($titre, $cmd) {
    Start-Process powershell -ArgumentList "-NoExit", "-Command", "`$host.UI.RawUI.WindowTitle='$titre'; Set-Location '$((Get-Location).Path)'; $cmd"
}
function Demo($nom) { python scripts/demo.py $nom }
function Ouvre($cible) { Start-Process $cible }

function Choisir-Service($defaut = "customer") {
    Write-Host "  Services : $($SERVICES -join ', ')" -ForegroundColor Gray
    $s = (Read-Host "  Quel service ? (Entrée = $defaut)").Trim().ToLower()
    if (-not $s) { $s = $defaut }
    if ($SERVICES -notcontains $s) { Write-Host "  Service inconnu." -ForegroundColor Red; return $null }
    return $s
}

function Attendre-Services($maxSec = 240) {
    Write-Host "  Attente que les 9 microservices et leurs sidecars Dapr soient prêts" -NoNewline
    $fin = (Get-Date).AddSeconds($maxSec); $prets = 0
    while ((Get-Date) -lt $fin) {
        $prets = 0
        foreach ($s in $SERVICES) {
            try { $r = Invoke-WebRequest "http://localhost:$($PORTS[$s])/ready" -UseBasicParsing -TimeoutSec 2; if ($r.StatusCode -eq 200) { $prets++ } } catch {}
        }
        if ($prets -eq $SERVICES.Count) { Write-Host " OK (9/9)" -ForegroundColor Green; return $true }
        Write-Host "." -NoNewline; Start-Sleep -Seconds 4
    }
    Write-Host " seulement $prets/9 prêts. Regarde le choix 11 > a (liste des conteneurs)." -ForegroundColor Red
    return $false
}

function Etat-Services {
    foreach ($s in $SERVICES) {
        try { Invoke-RestMethod "http://localhost:$($PORTS[$s])/ready" -TimeoutSec 3 | Out-Null; Write-Host ("  {0,-13} prêt (port {1})" -f $s, $PORTS[$s]) -ForegroundColor Green }
        catch { Write-Host ("  {0,-13} PAS PRÊT" -f $s) -ForegroundColor Red }
    }
}

# ---------------------------------------------------------------------------
function Preparer {
    Titre "0. PRÉPARATION (à faire AVANT l'arrivée du prof, 5 à 10 minutes)"
    Write-Host "`n[0/5] Démarrage de Docker Desktop..." -ForegroundColor Green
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

    Write-Host "`n[1/5] Arrêt de minikube s'il tourne (il prendrait la mémoire et le port 8080)..." -ForegroundColor Green
    if (Get-Command minikube -ErrorAction SilentlyContinue) { $env:MINIKUBE_HOME = "D:\minikube"; minikube stop 2>$null | Out-Null }
    Get-Process kubectl -ErrorAction SilentlyContinue | Stop-Process -ErrorAction SilentlyContinue

    Write-Host "`n[2/5] Construction des images et démarrage des 23 conteneurs (1re fois : 3 à 5 minutes)..." -ForegroundColor Green
    docker compose up -d --build
    if ($LASTEXITCODE -ne 0) { Write-Host "  Erreur au démarrage : copie les dernières lignes ci-dessus." -ForegroundColor Red; Attends; return }

    Write-Host "`n[3/5] Vérification des microservices..." -ForegroundColor Green
    Attendre-Services | Out-Null

    Write-Host "`n[4/5] Remplissage de la boutique (si elle est vide)..." -ForegroundColor Green
    $n = 0
    try { $n = @(Invoke-RestMethod "http://localhost:8090/boutique/api/products" -TimeoutSec 10).Count } catch {}
    if ($n -lt 4) { $env:PAUSE = "0.2"; Demo catalogue; $env:PAUSE = "1.2" } else { Write-Host "  OK, $n produits déjà en vente." }

    Write-Host "`n[5/5] Ouverture du navigateur..." -ForegroundColor Green
    Ouvre "http://localhost:8080"
    Ouvre "http://localhost:8090/boutique/"
    Ouvre "http://localhost:8007/crm"

    Write-Host ""
    Write-Host "  TOUT EST PRÊT." -ForegroundColor Green
    Write-Host "  http://localhost:8080             tableau de bord (lots, QR codes, alertes, résumé CRM)" -ForegroundColor Gray
    Write-Host "  http://localhost:8090/boutique/   boutique en ligne (menu Fidélité)" -ForegroundColor Gray
    Write-Host "  http://localhost:8007/crm         CRM clients" -ForegroundColor Gray
    Write-Host "  http://localhost:3000             Grafana (tableau OliveChain déjà installé)" -ForegroundColor Gray
    Write-Host "  - Pour scanner avec le téléphone : choix T dans le menu." -ForegroundColor Gray
    Attends
}

# ---------------------------------------------------------------------------
function D1 {
    Titre "1. PRÉSENTATION DU PROJET"
    Montre "le schéma docs\diagrammes-simples\01-contexte.png (ouvre-le dans VS Code)"
    Dis "Mon projet est le déploiement d'un CRM cloud native basé sur une architecture microservices, pour la filière de l'huile d'olive tunisienne. Le CRM connaît chaque client : sa fiche, son historique d'achats, ses points de fidélité et son segment, et il prévient les clients en cas de problème sur un produit."
    Dis "Sa force, c'est la confiance. Chaque bouteille a un QR code : le client le scanne et voit tout le parcours, de l'olivier à la bouteille. Et un service Fraud détecte les volumes impossibles : 500 kg d'olives donnent environ 100 litres d'huile, pas 300. Le lot est bloqué, la boutique le retire, et le CRM retrouve les clients qui l'ont acheté."
    Dis "Techniquement : 9 microservices Python FastAPI, chacun dans son conteneur Docker, qui communiquent avec Dapr, avec Redis et PostgreSQL, supervisés avec Prometheus, Grafana et Zipkin. Aujourd'hui je le fais tourner avec Docker Compose ; les mêmes images se déploient sur Kubernetes avec Istio, les fichiers sont dans le dossier k8s."
    Attends
}

function D2 {
    Titre "2. L'ARCHITECTURE ET LE CODE"
    Montre "dans VS Code, le dossier services\ (un dossier = un microservice) et le schéma docs\diagrammes-simples\02-architecture.png"
    Dis "Un microservice par domaine : Harvest, Mill, Lab, Batch pour la production, Fraud et Notification pour le contrôle, et pour la relation client : Customer, le CRM, Shop, la boutique, et Trace, la traçabilité. Chacun a ses propres données et se déploie indépendamment."
    Montre "le fichier services\common\olive_common.py"
    Dis "Le code ne connaît ni Redis ni l'adresse des autres services. Il parle seulement à son sidecar Dapr sur localhost:3500 : publier un événement, sauvegarder un état, appeler un service par son nom. Pour passer de Redis à Kafka, on change un fichier YAML, pas le code."
    Montre "le fichier docker-compose.yml (service customer et son sidecar customer-dapr)"
    Cmd "docker compose ps"
    docker compose ps --format "table {{.Service}}\t{{.State}}\t{{.Status}}\t{{.Ports}}"
    Dis "23 conteneurs : 9 microservices, 9 sidecars Dapr, Redis, PostgreSQL, Prometheus, Grafana et Zipkin. Chaque sidecar partage le réseau de son service, exactement comme deux conteneurs dans un même Pod Kubernetes."
    Attends
}

function D3 {
    Titre "3. LE PARCOURS NORMAL D'UNE BOUTEILLE"
    Dis "L'agriculteur déclare 500 kg, le moulin 100 litres, le laboratoire certifie extra vierge, l'embouteilleur crée 100 bouteilles avec QR code, l'exportateur expédie au Canada. Chaque étape publie un événement Dapr."
    Demo normal
    Montre "le tableau de bord http://localhost:8080 (actualiser) : le lot SHIPPED avec son QR code. Clique dessus ou scanne-le avec le téléphone."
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
    Montre "le tableau de bord : alertes rouges. Clique un lot bloqué : « Lot bloqué : suspicion de fraude »."
    Attends
}

function D5 {
    Titre "5. LA BOUTIQUE EN LIGNE"
    Montre "http://localhost:8090/boutique/ : clique une huile, montre le QR code, ajoute au panier, passe la commande."
    Dis "La boutique a sa propre base PostgreSQL. Chaque lot mis en bouteille devient automatiquement un produit, car la boutique est abonnée à l'événement BatchBottled. Une commande est une transaction SQL : le stock baisse et la commande est enregistrée ensemble, ou rien du tout."
    Attends "Entrée pour une commande en ligne de commande (le stock baisse)"
    Demo acheter
    Attends "Entrée pour LE MOMENT FORT : le retrait automatique"
    Write-Host "  Pendant la pause du script : ouvre dans la boutique la fiche de la NOUVELLE huile (Chemlali, Sfax)," -ForegroundColor Cyan
    Write-Host "  puis reviens ici et appuie sur Entrée. Attends 8 secondes sans toucher la page." -ForegroundColor Cyan
    Demo retrait
    Dis "L'embouteilleur a triché sur le même pressage : Fraud publie FraudSuspected, et la boutique, abonnée à cet événement, retire le produit toute seule. C'est l'intérêt de l'architecture événementielle."
    Attends
}

function DCRM {
    Titre "C. LE CRM CLIENTS (service Customer)"
    Dis "Le projet est un CRM cloud native : le 9e microservice, Customer, gère la relation client. Il est abonné à l'événement OrderPlaced : à chaque commande, il crée ou met à jour la fiche du client, son historique d'achats, ses points de fidélité et son segment (nouveau, régulier, fidèle, VIP). Il ne lit jamais la base de la boutique : une base par microservice."
    Demo crm
    Ouvre "http://localhost:8007/crm"
    Montre "http://localhost:8007/crm : indicateurs, segments, villes, liste des clients. Clique « Yasmine Gharbi » : sa fiche, son historique, ses points."
    Attends "Entrée pour le rappel produit (client à prévenir après une fraude)"
    Demo rappel
    Dis "Sami a acheté deux bouteilles, puis le lot est bloqué pour fraude. Le CRM est aussi abonné à FraudSuspected : il retrouve tout seul les clients qui ont acheté ce pressage et les met dans la liste « à contacter ». Le service client les appelle pour un remboursement."
    Montre "le CRM : encadré rouge « Rappel produit ». Et la boutique, menu Fidélité : saisir sami.haddad@example.com."
    Attends
}

function D6 {
    Titre "6. RÉSILIENCE : AUCUN ÉVÉNEMENT PERDU"
    Dis "Je simule une panne : j'arrête le service Fraud et son sidecar Dapr."
    Demo "panne"
    Start-Sleep -Seconds 3
    Dis "Un moulin fraudeur pendant la panne : personne ne surveille, le lot est créé."
    Demo fraud
    Attends "Entrée pour redémarrer Fraud"
    python scripts/demo.py reprise fraud
    Dis "Les événements étaient restés dans Redis Streams. Au redémarrage, Dapr les a relivrés à Fraud : le lot est passé en BLOCKED. Aucun événement perdu."
    Attends
}

function D7 {
    Titre "7. MONTÉE EN CHARGE : LA SAISON DE RÉCOLTE"
    Fenetre "CONSOMMATION" "docker stats --format 'table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}'"
    Dis "De novembre à janvier, toutes les coopératives déclarent leurs récoltes. Je simule cette charge pendant 1 minute et je regarde la consommation de chaque conteneur."
    Montre "la fenêtre CONSOMMATION : le CPU de harvest monte, mais aussi celui de fraud et notification."
    python scripts/demo.py load 60
    Dis "Fraud travaille alors qu'il ne reçoit aucune requête HTTP : chaque récolte publie un événement qu'il doit traiter. La charge se propage par le bus d'événements."
    Montre "le fichier k8s\base\04-hpa.yaml"
    Dis "Avec Docker Compose on surveille, mais on ne multiplie pas automatiquement les services. C'est le rôle de Kubernetes : l'HPA ajoute des Pods Harvest, de 2 à 5, quand le CPU dépasse 60 %, puis attend une minute avant d'en retirer. En test sur le cluster, Harvest est passé de 2 à 7 Pods (résultat dans le rapport, chapitre 10)."
    Attends
}

function D8 {
    Titre "8. MISE À JOUR D'UN SEUL MICROSERVICE"
    Dis "Avec les microservices, on met à jour un service sans toucher aux autres. Je reconstruis et redéploie uniquement Fraud et son sidecar ; les 8 autres continuent de tourner."
    Cmd "docker compose up -d --build --no-deps --force-recreate fraud fraud-dapr"
    docker compose up -d --build --no-deps --force-recreate fraud fraud-dapr
    Attendre-Services 90 | Out-Null
    Cmd "docker compose ps"
    docker compose ps --format "table {{.Service}}\t{{.Status}}"
    Write-Host ""
    Cmd "curl http://localhost:8005/rules"
    curl.exe -s http://localhost:8005/rules
    Write-Host ""
    Dis "Regardez la colonne Status : seuls fraud et fraud-dapr viennent de redémarrer, les autres tournent depuis longtemps. Les règles sont lues dans la configuration : on peut changer un seuil sans toucher au code."
    Montre "le fichier k8s\services\fraud.yaml (strategy RollingUpdate, maxUnavailable: 0)"
    Dis "Sur Kubernetes, c'est un rolling update : les nouveaux Pods remplacent les anciens un par un, un ancien n'est arrêté que quand le nouveau est prêt, et on peut revenir en arrière en une commande. Nous l'avons testé sur le cluster : version 1.1 déployée puis rollback réussi."
    Attends
}

function D9 {
    Titre "9. DÉPLOIEMENT CANARY (Kubernetes + Istio)"
    Montre "le schéma docs\diagrammes-simples\15-canary.png puis les fichiers k8s\demo\canary-10.yaml et canary-50.yaml"
    Ouvre "docs\diagrammes-simples\15-canary.png"
    Dis "Le canary demande Istio, donc Kubernetes. On installe la version 2 de Trace à côté de la version 1, et Istio ne lui envoie que 10 % du trafic, puis 50 %, puis 100 %, en changeant seulement des poids dans le VirtualService. Si la v2 pose problème, on revient à 100 % v1 immédiatement."
    Dis "Résultat de nos tests sur le cluster : à 10 %, 2 réponses v2 sur 50 ; à 50 %, 24 v2 et 26 v1. Avec Docker Compose il n'y a pas de répartition de trafic par poids : c'est justement ce qu'apporte le service mesh."
    Attends
}

function D10 {
    Titre "10. SUPERVISION ET SÉCURITÉ"
    Ouvre "http://localhost:3000"
    Montre "GRAFANA (http://localhost:3000) : tableau de bord « OliveChain - Vue d'ensemble », panneaux Boutique et CRM en bas."
    Dis "Les métriques métier : olives par région, litres pressés, bouteilles, alertes de fraude ; pour la boutique les commandes et le chiffre d'affaires ; pour le CRM les clients par segment, les points de fidélité et les clients à contacter. Plus les requêtes par seconde, la latence et les erreurs de chaque service."
    Attends "Entrée pour Prometheus et Zipkin (traces distribuées)"
    Ouvre "http://localhost:9090/targets"
    Ouvre "http://localhost:9411"
    Montre "Prometheus /targets : tous les services UP. Zipkin : clique « Run query » et ouvre une trace."
    Dis "Une seule requête traverse plusieurs services : Zipkin montre le temps passé dans chacun, grâce aux traces de Dapr."
    Attends "Entrée pour la sécurité (mTLS)"
    Ouvre "docs\screenshots\kiali-overview.png"
    Montre "la capture Kiali (mTLS activé) et le fichier k8s\istio\peer-authentication.yaml"
    Dis "Sur Kubernetes, Istio chiffre tout le trafic entre les services en mTLS STRICT : chaque Pod a un certificat, et un Pod hors du mesh ne peut appeler aucun service, nous l'avons vérifié. Ici, en local, la sécurité vient de l'isolement du réseau Docker, des images non root et des mots de passe hors du code."
    Attends
}

function D11 {
    while ($true) {
        Titre "11. COMMANDES D'ADMINISTRATION (choisis une action)"
        Write-Host "   a  Liste des conteneurs              docker compose ps"
        Write-Host "   b  Journaux d'un service             docker compose logs"
        Write-Host "   c  Redémarrer un service             docker compose restart <service> <service>-dapr"
        Write-Host "   d  Arrêter un service                docker compose stop"
        Write-Host "   e  Démarrer un service               docker compose start"
        Write-Host "   f  Santé de tous les services        /ready de chaque service"
        Write-Host "   g  Métriques d'un service            /metrics (lu par Prometheus)"
        Write-Host "   h  Documentation API (Swagger)       http://localhost:800X/docs"
        Write-Host "   i  Consommation CPU / mémoire        docker stats"
        Write-Host "   j  Composants Dapr                   dossier dapr\compose"
        Write-Host "   r  Retour au menu principal"
        $c = (Read-Host "`n   Ton choix").Trim().ToLower()
        switch ($c) {
            "a" { Cmd "docker compose ps"; docker compose ps --format "table {{.Service}}\t{{.State}}\t{{.Status}}" }
            "b" { $s = Choisir-Service; if ($s) { Cmd "docker compose logs --tail 30 $s"; docker compose logs --tail 30 $s } }
            "c" { $s = Choisir-Service; if ($s) { Cmd "docker compose restart $s $s-dapr"; docker compose restart $s "$s-dapr"; Dis "Le service et son sidecar redémarrent ensemble, comme les conteneurs d'un même Pod." } }
            "d" { $s = Choisir-Service; if ($s) { Cmd "docker compose stop $s-dapr $s"; docker compose stop "$s-dapr" $s } }
            "e" { $s = Choisir-Service; if ($s) { Cmd "docker compose start $s $s-dapr"; docker compose start $s "$s-dapr" } }
            "f" { Etat-Services }
            "g" { $s = Choisir-Service; if ($s) { try { (Invoke-WebRequest "http://localhost:$($PORTS[$s])/metrics" -UseBasicParsing -TimeoutSec 3).Content -split "`n" | Where-Object { $_ -match "^olivechain_" } | Select-Object -First 25 } catch { Write-Host "  Service injoignable" -ForegroundColor Red } } }
            "h" { $s = Choisir-Service; if ($s) { Ouvre "http://localhost:$($PORTS[$s])/docs" } }
            "i" { docker stats --no-stream --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}" }
            "j" { Get-ChildItem dapr\compose | Format-Table Name, Length; Dis "Les composants Dapr : pubsub (bus d'événements Redis Streams), statestore (état), resiliency (retries et circuit breaker), config (traces vers Zipkin)." }
            "r" { return }
            default { Write-Host "  Choix inconnu." -ForegroundColor Red }
        }
        Attends
    }
}

function D12 {
    Titre "12. CONCLUSION"
    Montre "le rapport PDF (Rapport_OliveChain_Complet_v3.pdf)."
    Dis "Pour résumer : j'ai déployé un CRM cloud native basé sur une architecture microservices. 9 microservices conteneurisés, reliés par Dapr pour les événements, l'état et les appels entre services, avec Redis et PostgreSQL. Le CRM construit les fiches clients, la fidélité et les segments à partir des commandes, et prévient les clients en cas de fraude. Côté administration : chaque service se surveille, se redémarre et se met à jour seul, et résiste aux pannes sans perdre d'événements. Les mêmes images se déploient sur Kubernetes avec Istio pour l'autoscaling, le mTLS et le canary. Évolutions possibles : campagnes e-mail ou SMS par segment, protection des données personnelles, CI/CD et cluster dans le cloud. Merci, je suis prête pour vos questions."
    Attends
}

function Reset {
    Titre "REMISE À ZÉRO : effacer toutes les données de test"
    Write-Host "  Efface tous les lots, alertes, notifications, produits, commandes et clients (Redis + PostgreSQL)." -ForegroundColor Gray
    Write-Host "  Les programmes ne sont pas touchés." -ForegroundColor Gray
    $ok = Read-Host "`n  Tape oui pour confirmer"
    if ($ok -ne "oui") { Write-Host "  Annulé."; Attends; return }

    Write-Host "`n[1/3] Arrêt des conteneurs et suppression des volumes Redis et PostgreSQL..." -ForegroundColor Green
    docker compose down -v
    Write-Host "`n[2/3] Redémarrage des 23 conteneurs..." -ForegroundColor Green
    docker compose up -d
    Attendre-Services | Out-Null
    Write-Host "`n[3/3] Nouvelle boutique propre (12 huiles, rien de bloqué)..." -ForegroundColor Green
    $env:PAUSE = "0.2"; Demo catalogue; $env:PAUSE = "1.2"
    Write-Host "`n  C'est propre : actualise le tableau de bord, la boutique et le CRM dans le navigateur." -ForegroundColor Green
    Attends
}

function Telephone { powershell -ExecutionPolicy Bypass -File scripts\scan-telephone.ps1; Attends }

function Arreter {
    Titre "ARRÊT"
    Get-Process powershell -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -match "CONSOMMATION" } | Stop-Process -ErrorAction SilentlyContinue
    docker compose stop
    Write-Host "  Tout est arrêté et conservé. La prochaine fois : relancer ce script et taper 0." -ForegroundColor Green
    Attends
}

# ---------------------------------------------------------------------------
while ($true) {
    Clear-Host
    Write-Host ""
    Write-Host "   OLIVECHAIN : DÉMO POUR LE PROF (DOCKER COMPOSE)" -ForegroundColor Green
    Write-Host "   CRM cloud native basé sur une architecture microservices"
    Write-Host "   -----------------------------------------------"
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
    Write-Host "   7  Montée en charge (+ autoscaling HPA expliqué)"
    Write-Host "   8  Mise à jour d'un seul microservice"
    Write-Host "   9  Canary Istio (expliqué)"
    Write-Host "   10 Supervision (Grafana, Prometheus, Zipkin) et sécurité"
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
        "3" { D3 }
        "4" { D4 }
        "5" { D5 }
        "C" { DCRM }
        "6" { D6 }
        "7" { D7 }
        "8" { D8 }
        "9" { D9 }
        "10" { D10 }
        "11" { D11 }
        "12" { D12 }
        "A" { Arreter }
        "Q" { exit }
    }
}
