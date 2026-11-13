# Relance OliveChain sur minikube (après un arrêt du PC) et ouvre tout ce qu'il faut pour la démo.
# Usage :  powershell -ExecutionPolicy Bypass -File scripts\start-demo.ps1
# Prérequis : Docker Desktop lancé (icône verte).
Set-Location (Split-Path $PSScriptRoot -Parent)
$env:Path += ";D:\istio-1.23.2\bin;C:\dapr"
$env:MINIKUBE_HOME = "D:\minikube"

Write-Host "== 1. Démarrage de minikube ==" -ForegroundColor Green
minikube start

Write-Host "== 2. Attente des Pods OliveChain (2 à 5 minutes) ==" -ForegroundColor Green
kubectl -n olivechain wait --for=condition=available deploy --all --timeout=600s
kubectl -n olivechain get pods

Write-Host "== 3. Ouverture de l'accès (port-forward) et de Kiali dans des fenêtres séparées ==" -ForegroundColor Green
$pf = "kubectl -n istio-system port-forward --address 0.0.0.0 svc/istio-ingressgateway 8080:80"
Start-Process powershell -ArgumentList "-NoExit", "-Command", $pf
Start-Process powershell -ArgumentList "-NoExit", "-Command", "`$env:Path += ';D:\istio-1.23.2\bin'; istioctl dashboard kiali"
Start-Sleep -Seconds 5
Start-Process "http://localhost:8080"
Start-Process "http://localhost:8080/boutique/"

Write-Host @"

Prêt ! Dans ce terminal, pour les démos :
  `$env:GATEWAY="http://localhost:8080"
  python scripts/demo.py normal
Pour éteindre à la fin :  minikube stop
"@ -ForegroundColor Cyan
