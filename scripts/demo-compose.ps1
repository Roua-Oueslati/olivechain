# ============================================================================
#  OliveChain : demo Docker Compose (menu)
#  powershell -ExecutionPolicy Bypass -File scripts\demo-compose.ps1
#  Le texte BLEU indique quoi montrer.
# ============================================================================
Set-Location (Split-Path $PSScriptRoot -Parent)
Remove-Item Env:GATEWAY -ErrorAction SilentlyContinue
$env:PAUSE = "1.2"
$env:PYTHONIOENCODING = "utf-8"

$SERVICES = "harvest", "mill", "lab", "batch", "fraud", "trace", "notification", "shop", "customer"
$PORTS = @{ harvest = 8001; mill = 8002; lab = 8003; batch = 8004; fraud = 8005; notification = 8006; customer = 8007; trace = 8080; shop = 8090 }

function Titre($t)  { Write-Host ""; Write-Host ("=" * 70) -ForegroundColor DarkGreen; Write-Host "  $t" -ForegroundColor Green; Write-Host ("=" * 70) -ForegroundColor DarkGreen }
function Montre($t) { Write-Host ""; Write-Host "  MONTRE : $t" -ForegroundColor Cyan }
function Cmd($t)    { Write-Host ""; Write-Host "  PS> $t" -ForegroundColor DarkGray }
function Attends($t = "Appuie sur Entree pour continuer") { Write-Host ""; Read-Host "  >> $t" | Out-Null }
function Fenetre($titre, $cmd) {
    Start-Process powershell -ArgumentList "-NoExit", "-Command", "`$host.UI.RawUI.WindowTitle='$titre'; Set-Location '$((Get-Location).Path)'; $cmd"
}
function Demo($nom) { python scripts/demo.py $nom }
function Ouvre($cible) { Start-Process $cible }

function Choisir-Service($defaut = "customer") {
    Write-Host "  Services : $($SERVICES -join ', ')" -ForegroundColor Gray
    $s = "$(Read-Host "  Quel service ? (Entree = $defaut)")".Trim().ToLower()
    if (-not $s) { $s = $defaut }
    if ($SERVICES -notcontains $s) { Write-Host "  Service inconnu." -ForegroundColor Red; return $null }
    return $s
}

function Attendre-Services($maxSec = 240) {
    Write-Host "  Attente des 9 microservices et de leurs sidecars Dapr" -NoNewline
    $fin = (Get-Date).AddSeconds($maxSec); $prets = 0
    while ((Get-Date) -lt $fin) {
        $prets = 0
        foreach ($s in $SERVICES) {
            try { $r = Invoke-WebRequest "http://localhost:$($PORTS[$s])/ready" -UseBasicParsing -TimeoutSec 2; if ($r.StatusCode -eq 200) { $prets++ } } catch {}
        }
        if ($prets -eq $SERVICES.Count) { Write-Host " OK (9/9)" -ForegroundColor Green; return $true }
        Write-Host "." -NoNewline; Start-Sleep -Seconds 4
    }
    Write-Host " seulement $prets/9 prets. Regarde le choix 10 > a." -ForegroundColor Red
    return $false
}

function Etat-Services {
    foreach ($s in $SERVICES) {
        try { Invoke-RestMethod "http://localhost:$($PORTS[$s])/ready" -TimeoutSec 3 | Out-Null; Write-Host ("  {0,-13} pret (port {1})" -f $s, $PORTS[$s]) -ForegroundColor Green }
        catch { Write-Host ("  {0,-13} PAS PRET" -f $s) -ForegroundColor Red }
    }
}

function Preparer {
    Titre "0. PREPARATION (avant l'arrivee du prof, 5 a 10 minutes)"
    Write-Host "`n[0/5] Demarrage de Docker Desktop..." -ForegroundColor Green
    docker info *> $null
    if ($LASTEXITCODE -ne 0) {
        $dd = "$env:ProgramFiles\Docker\Docker\Docker Desktop.exe"
        if (Test-Path $dd) { Start-Process $dd } else { Write-Host "  Lance Docker Desktop a la main." -ForegroundColor Yellow }
        Write-Host "  Attente de Docker (1 a 2 minutes)..."
        for ($i = 0; $i -lt 60; $i++) {
            Start-Sleep -Seconds 5
            docker info *> $null
            if ($LASTEXITCODE -eq 0) { break }
            Write-Host "." -NoNewline
        }
        Write-Host ""
        if ($LASTEXITCODE -ne 0) { Write-Host "  Docker ne repond pas. Ouvre Docker Desktop puis retape 0." -ForegroundColor Red; Attends; return }
    }
    Write-Host "  OK, Docker est lance."
    Write-Host "`n[1/5] Arret de minikube s'il tourne..." -ForegroundColor Green
    if (Get-Command minikube -ErrorAction SilentlyContinue) { $env:MINIKUBE_HOME = "D:\minikube"; minikube stop 2>$null | Out-Null }
    Get-Process kubectl -ErrorAction SilentlyContinue | Stop-Process -ErrorAction SilentlyContinue
    Write-Host "`n[2/5] Construction et demarrage des 23 conteneurs (1re fois : 3 a 5 minutes)..." -ForegroundColor Green
    docker compose up -d --build
    if ($LASTEXITCODE -ne 0) { Write-Host "  Erreur au demarrage : copie les dernieres lignes." -ForegroundColor Red; Attends; return }
    Write-Host "`n[3/5] Verification des microservices..." -ForegroundColor Green
    Attendre-Services | Out-Null
    Write-Host "`n[4/5] Remplissage de la boutique (si elle est vide)..." -ForegroundColor Green
    $n = 0
    try { $n = @(Invoke-RestMethod "http://localhost:8090/boutique/api/products" -TimeoutSec 10).Count } catch {}
    if ($n -lt 4) { $env:PAUSE = "0.2"; Demo catalogue; $env:PAUSE = "1.2" } else { Write-Host "  OK, $n produits deja en vente." }
    Write-Host "`n[5/5] Ouverture du navigateur..." -ForegroundColor Green
    Ouvre "http://localhost:8080"
    Ouvre "http://localhost:8090/boutique/"
    Ouvre "http://localhost:8007/crm"
    Write-Host "`n  TOUT EST PRET." -ForegroundColor Green
    Write-Host "  http://localhost:8080   tableau de bord" -ForegroundColor Gray
    Write-Host "  http://localhost:8090/boutique/   boutique" -ForegroundColor Gray
    Write-Host "  http://localhost:8007/crm   CRM clients" -ForegroundColor Gray
    Write-Host "  http://localhost:3000   Grafana" -ForegroundColor Gray
    Attends
}

function D1 {
    Titre "1. PRESENTATION DU PROJET"
    Montre "le schema docs\diagrammes-simples\01-contexte.png"
    Attends
}

function D2 {
    Titre "2. ARCHITECTURE : LES CONTENEURS"
    Montre "dans VS Code : le dossier services\ (un dossier = un microservice), services\common\olive_common.py et docker-compose.yml"
    Cmd "docker compose ps"
    docker compose ps
    Write-Host "`n  Sante des 9 microservices :" -ForegroundColor Green
    Etat-Services
    Attends
}

function D3 {
    Titre "3. PARCOURS NORMAL D'UNE BOUTEILLE"
    Demo normal
    Ouvre "http://localhost:8080"
    Montre "le tableau de bord (actualiser) : le nouveau lot SHIPPED avec son QR code. Clique sur le lot pour voir tout le parcours."
    Attends
}

function D4 {
    Titre "4. DETECTION DE FRAUDE"
    Demo fraud
    Attends "Entree pour le 2e cas de fraude (sur-embouteillage)"
    Demo overbottle
    Montre "le tableau de bord : alertes rouges. Clique un lot bloque."
    Attends
}

function D5 {
    Titre "5. BOUTIQUE EN LIGNE"
    Montre "http://localhost:8090/boutique/ : clique une huile, montre le QR code, ajoute au panier, passe la commande."
    Attends "Entree pour une commande automatique (le stock baisse)"
    Demo acheter
    Attends "Entree pour le retrait automatique"
    Write-Host "  Ouvre dans la boutique la fiche de la NOUVELLE huile (Chemlali, Sfax), puis Entree. Attends 8 secondes." -ForegroundColor Cyan
    Demo retrait
    Attends
}

function DCRM {
    Titre "C. CRM CLIENTS (service Customer)"
    Demo crm
    Ouvre "http://localhost:8007/crm"
    Montre "le CRM : indicateurs, segments, liste des clients. Clique Yasmine Gharbi : fiche, historique, points."
    Attends "Entree pour le rappel produit"
    Demo rappel
    Montre "le CRM : encadre rouge Rappel produit. Boutique, menu Fidelite : sami.haddad@example.com"
    Attends
}

function D6 {
    Titre "6. RESILIENCE : AUCUN EVENEMENT PERDU"
    Demo panne
    Start-Sleep -Seconds 3
    Demo fraud
    Attends "Entree pour redemarrer Fraud"
    python scripts/demo.py reprise fraud
    Attends
}

function D7 {
    Titre "7. MONTEE EN CHARGE"
    Fenetre "CONSOMMATION" "docker stats --format 'table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}'"
    Montre "la fenetre CONSOMMATION : le CPU de harvest, fraud et notification monte."
    python scripts/demo.py load 60
    Montre "le fichier k8s\base\04-hpa.yaml"
    Attends
}

function D8 {
    Titre "8. MISE A JOUR D'UN SEUL MICROSERVICE"
    Cmd "docker compose up -d --build --no-deps --force-recreate fraud fraud-dapr"
    docker compose up -d --build --no-deps --force-recreate fraud fraud-dapr
    Attendre-Services 90 | Out-Null
    docker compose ps --format "table {{.Service}}\t{{.Status}}"
    Cmd "curl http://localhost:8005/rules"
    curl.exe -s http://localhost:8005/rules
    Write-Host ""
    Montre "le fichier k8s\services\fraud.yaml (RollingUpdate)"
    Attends
}

function N9 {
    Titre "9. SUPERVISION ET SECURITE"
    Ouvre "http://localhost:3000"
    Montre "GRAFANA : tableau OliveChain, panneaux Boutique et CRM en bas."
    Attends "Entree pour Prometheus et Zipkin"
    Ouvre "http://localhost:9090/targets"
    Ouvre "http://localhost:9411"
    Montre "Prometheus /targets : tout UP. Zipkin : Run query puis ouvre une trace."
    Attends "Entree pour la securite (mTLS)"
    Ouvre "docs\screenshots\kiali-overview.png"
    Montre "la capture Kiali et k8s\istio\peer-authentication.yaml"
    Attends
}

function N10 {
    while ($true) {
        Titre "10. COMMANDES D'ADMINISTRATION"
        Write-Host "   a  Liste des conteneurs          docker compose ps"
        Write-Host "   b  Journaux d'un service         docker compose logs"
        Write-Host "   c  Redemarrer un service         docker compose restart"
        Write-Host "   d  Arreter un service            docker compose stop"
        Write-Host "   e  Demarrer un service           docker compose start"
        Write-Host "   f  Sante de tous les services    /ready"
        Write-Host "   g  Metriques d'un service        /metrics"
        Write-Host "   h  Documentation API (Swagger)   /docs"
        Write-Host "   i  Consommation CPU / memoire    docker stats"
        Write-Host "   j  Composants Dapr               dossier dapr\compose"
        Write-Host "   r  Retour au menu principal"
        $c = "$(Read-Host "`n   Ton choix")".Trim().ToLower()
        switch ($c) {
            "a" { docker compose ps --format "table {{.Service}}\t{{.State}}\t{{.Status}}" }
            "b" { $s = Choisir-Service; if ($s) { docker compose logs --tail 30 $s } }
            "c" { $s = Choisir-Service; if ($s) { docker compose restart $s "$s-dapr" } }
            "d" { $s = Choisir-Service; if ($s) { docker compose stop "$s-dapr" $s } }
            "e" { $s = Choisir-Service; if ($s) { docker compose start $s "$s-dapr" } }
            "f" { Etat-Services }
            "g" { $s = Choisir-Service; if ($s) { try { (Invoke-WebRequest "http://localhost:$($PORTS[$s])/metrics" -UseBasicParsing -TimeoutSec 3).Content -split "`n" | Where-Object { $_ -match "^olivechain_" } | Select-Object -First 25 } catch { Write-Host "  Service injoignable" -ForegroundColor Red } } }
            "h" { $s = Choisir-Service; if ($s) { Ouvre "http://localhost:$($PORTS[$s])/docs" } }
            "i" { docker stats --no-stream --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}" }
            "j" { Get-ChildItem dapr\compose | Format-Table Name, Length }
            "r" { return }
            default { Write-Host "  Choix inconnu." -ForegroundColor Red }
        }
        Attends
    }
}

function N11 {
    Titre "11. CONCLUSION"
    Montre "le rapport PDF Rapport_OliveChain_Complet_v3.pdf"
    Attends
}

function Reset {
    Titre "REMISE A ZERO"
    $ok = Read-Host "  Efface lots, commandes et clients. Tape oui pour confirmer"
    if ($ok -ne "oui") { Write-Host "  Annule."; Attends; return }
    docker compose down -v
    docker compose up -d
    Attendre-Services | Out-Null
    $env:PAUSE = "0.2"; Demo catalogue; $env:PAUSE = "1.2"
    Write-Host "`n  C'est propre : actualise le navigateur." -ForegroundColor Green
    Attends
}

function Telephone { powershell -ExecutionPolicy Bypass -File scripts\scan-telephone.ps1; Attends }

function Arreter {
    Titre "ARRET"
    Get-Process powershell -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -match "CONSOMMATION" } | Stop-Process -ErrorAction SilentlyContinue
    docker compose stop
    Write-Host "  Tout est arrete. La prochaine fois : relancer ce script et taper 0." -ForegroundColor Green
    Attends
}

while ($true) {
    Clear-Host
    Write-Host ""
    Write-Host "   OLIVECHAIN : DEMO (DOCKER COMPOSE)" -ForegroundColor Green
    Write-Host "   CRM cloud native base sur une architecture microservices"
    Write-Host "   -----------------------------------------------"
    Write-Host "   0  Preparer tout (avant le prof)"
    Write-Host "   T  QR codes scannables au telephone"
    Write-Host "   R  Remettre a zero"
    Write-Host ""
    Write-Host "   1  Presentation du projet"
    Write-Host "   2  Architecture : les conteneurs"
    Write-Host "   3  Parcours normal d'une bouteille"
    Write-Host "   4  Detection de fraude"
    Write-Host "   5  Boutique en ligne (+ retrait automatique)"
    Write-Host "   C  CRM clients (fiches, fidelite, rappel)"
    Write-Host "   6  Resilience (panne de Fraud)"
    Write-Host "   7  Montee en charge"
    Write-Host "   8  Mise a jour d'un seul microservice"
    Write-Host "   9  Supervision (Grafana, Prometheus, Zipkin)"
    Write-Host "   10 Commandes d'administration"
    Write-Host "   11 Conclusion"
    Write-Host ""
    Write-Host "   A  Arreter tout      Q  Quitter"
    Write-Host ""
    $c = "$(Read-Host '   Ton choix')".Trim().ToUpper()
    if (-not $c) { continue }
    try {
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
            "9" { N9 }
            "10" { N10 }
            "11" { N11 }
            "A" { Arreter }
            "Q" { exit }
            default { Write-Host "  Choix inconnu : $c" -ForegroundColor Red; Attends }
        }
    } catch {
        Write-Host "`n  ERREUR (choix $c) : $($_.Exception.Message)" -ForegroundColor Red
        Attends
    }
}