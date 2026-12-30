# Déploiement complet d'OliveChain sur minikube, version Windows PowerShell.
# Usage (depuis le dossier du projet) :  powershell -ExecutionPolicy Bypass -File scripts\k8s-deploy.ps1
# Prérequis : Docker Desktop lancé, minikube, kubectl, istioctl et dapr dans le PATH.
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)

function Step($msg) { Write-Host "`n== $msg ==" -ForegroundColor Green }

Step "1. Cluster minikube"
minikube status *> $null
if ($LASTEXITCODE -ne 0) { minikube start --driver=docker --kubernetes-version=v1.31.0 --cpus 6 --memory 10240 }
minikube addons enable metrics-server

Step "2. Istio (profil demo) + addons Prometheus, Grafana, Kiali, Jaeger"
istioctl install --set profile=demo -y
$istioDir = Split-Path (Split-Path (Get-Command istioctl).Source -Parent) -Parent
foreach ($a in "prometheus", "grafana", "kiali", "jaeger") {
    kubectl apply -f "$istioDir\samples\addons\$a.yaml"
}

Step "3. Dapr (mTLS Dapr désactivé : Istio s'en charge)"
dapr status -k *> $null
if ($LASTEXITCODE -ne 0) { dapr init -k --enable-mtls=false --wait }

Step "4. Images : construites avec Docker Desktop puis chargées dans minikube"
docker compose build
foreach ($s in "harvest", "mill", "lab", "batch", "fraud", "trace", "notification", "shop", "customer") {
    Write-Host "Chargement de olivechain/${s}:1.0 dans minikube..."
    minikube image load "olivechain/${s}:1.0"
}
docker pull postgres:16-alpine
minikube image load postgres:16-alpine   # base de données de la boutique

Step "5. Application"
kubectl apply -f k8s/base/
kubectl apply -f k8s/dapr/
kubectl apply -f k8s/services/
kubectl apply -f k8s/istio/
Write-Host "Attente des Pods (jusqu'à 5 minutes)..."
kubectl -n olivechain wait --for=condition=available deploy --all --timeout=300s
kubectl -n olivechain get pods

Write-Host @"

OliveChain est déployé. Dans un AUTRE terminal :
  kubectl -n istio-system port-forward --address 0.0.0.0 svc/istio-ingressgateway 8080:80
Puis ouvrir http://localhost:8080 (traçabilité) et http://localhost:8080/boutique/ (boutique), et, dans un troisième terminal :
  `$env:GATEWAY="http://localhost:8080"
  python scripts/demo.py normal
"@ -ForegroundColor Cyan
