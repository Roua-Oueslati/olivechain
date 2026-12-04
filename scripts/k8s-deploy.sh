#!/usr/bin/env bash
# Déploiement complet d'OliveChain sur minikube : Istio + Dapr + application.
# Prérequis : minikube, kubectl, istioctl (1.23+), dapr CLI (1.14+), docker.
set -euo pipefail
cd "$(dirname "$0")/.."

echo "== 1. Cluster minikube =="
minikube status >/dev/null 2>&1 || minikube start --kubernetes-version=v1.31.0 --cpus 4 --memory 8192
minikube addons enable metrics-server          # requis par l'HPA

echo "== 2. Istio (profil demo) + addons d'observabilité =="
istioctl install --set profile=demo -y
ISTIO_DIR=${ISTIO_DIR:-$(dirname "$(dirname "$(command -v istioctl)")")}
for addon in prometheus grafana kiali jaeger; do
  kubectl apply -f "$ISTIO_DIR/samples/addons/$addon.yaml"
done

echo "== 3. Dapr (mTLS Dapr désactivé : Istio s'en charge) =="
dapr status -k >/dev/null 2>&1 || dapr init -k --enable-mtls=false --wait

echo "== 4. Images : construites localement puis chargées dans minikube =="
docker compose build
for s in harvest mill lab batch fraud trace notification shop customer; do
  minikube image load "olivechain/$s:1.0"
done
docker pull postgres:16-alpine && minikube image load postgres:16-alpine   # base de la boutique

echo "== 5. Application =="
kubectl apply -f k8s/base/          # namespace, ConfigMap, Secrets, Redis, PostgreSQL, HPA
kubectl apply -f k8s/dapr/          # composants Dapr (pubsub, statestore, resiliency, config)
kubectl apply -f k8s/services/      # 9 microservices (dont la boutique Shop et le CRM Customer)
kubectl apply -f k8s/istio/         # gateway, routes, retries, mTLS STRICT
kubectl -n olivechain wait --for=condition=available deploy --all --timeout=300s
kubectl -n olivechain get pods

cat <<'MSG'

OliveChain est déployé. Pour y accéder :
  kubectl -n istio-system port-forward --address 0.0.0.0 svc/istio-ingressgateway 8080:80
  -> http://localhost:8080          (tableau de bord)
  -> GATEWAY=http://localhost:8080 python3 scripts/demo.py normal

Observabilité : istioctl dashboard kiali | grafana | jaeger
MSG
