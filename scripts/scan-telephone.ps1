# Rend les QR codes scannables avec un téléphone.
#
# Problème : par défaut le QR code contient http://localhost:8080/scan/...
# "localhost" sur le téléphone = le téléphone lui-même => "serveur introuvable".
# Solution : mettre dans le QR code l'adresse IP du PC sur le Wi-Fi.
#
# Utilisation (dans VS Code, dossier du projet) :
#   powershell -ExecutionPolicy Bypass -File scripts\scan-telephone.ps1               # Docker Compose
#   powershell -ExecutionPolicy Bypass -File scripts\scan-telephone.ps1 -Kubernetes   # minikube
#   ... -Ip 192.168.1.20      pour forcer une IP (si la détection se trompe)
param([string]$Ip, [switch]$Kubernetes)

# 1. IP du PC : la carte réseau active qui a une passerelle (le Wi-Fi en général)
if (-not $Ip) {
    $Ip = (Get-NetIPConfiguration |
           Where-Object { $_.IPv4DefaultGateway -and $_.NetAdapter.Status -eq "Up" } |
           Select-Object -First 1).IPv4Address.IPAddress
}
if (-not $Ip) { Write-Host "IP introuvable. Tapez ipconfig et relancez avec -Ip 192.168.x.x" -ForegroundColor Red; exit 1 }
$url = "http://${Ip}:8080"
Write-Host "IP du PC : $Ip   ->  QR codes : $url/scan/..." -ForegroundColor Green

# 2. Pare-feu Windows : autoriser le téléphone à joindre les ports 8080 (Trace) et 8090 (boutique)
if (-not (Get-NetFirewallRule -DisplayName "OliveChain" -ErrorAction SilentlyContinue)) {
    Write-Host "Ouverture du pare-feu (Windows va demander l'autorisation administrateur : cliquer Oui)..."
    Start-Process powershell -Verb RunAs -Wait -ArgumentList "-Command",
        "New-NetFirewallRule -DisplayName OliveChain -Direction Inbound -Protocol TCP -LocalPort 8080,8090 -Action Allow -Profile Any"
}

# 3. Appliquer la nouvelle adresse
if ($Kubernetes) {
    # Le patch passe par un fichier : PowerShell 5 enlève les guillemets du JSON passé en argument
    $patch = Join-Path $env:TEMP "olivechain-patch.json"
    Set-Content -Path $patch -Value ('{"data":{"TRACE_PUBLIC_URL":"' + $url + '"}}') -Encoding ascii
    kubectl -n olivechain patch configmap olivechain-config --type merge --patch-file $patch
    kubectl -n olivechain rollout restart deploy/batch deploy/trace deploy/shop
    kubectl -n olivechain rollout status deploy/batch --timeout=180s
    Write-Host ""
    Write-Host "IMPORTANT : le port-forward doit écouter sur toutes les cartes réseau :" -ForegroundColor Yellow
    Write-Host "  kubectl -n istio-system port-forward --address 0.0.0.0 svc/istio-ingressgateway 8080:80"
} else {
    Set-Content -Path .env -Value "TRACE_PUBLIC_URL=$url" -Encoding ascii
    docker compose up -d     # recrée batch, trace et shop avec la nouvelle adresse
}

Write-Host ""
Write-Host "C'est prêt. Le téléphone doit être sur le MÊME Wi-Fi que le PC." -ForegroundColor Green
Write-Host "Test depuis le téléphone (navigateur) : $url"
Write-Host "Si ça ne charge pas : Wi-Fi de l'école qui isole les appareils => utiliser le partage de connexion du téléphone"
Write-Host "et y connecter le PC, puis relancer ce script (l'IP change)."
