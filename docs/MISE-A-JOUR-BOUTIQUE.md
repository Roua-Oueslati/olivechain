# Mettre à jour son PC avec la boutique en ligne

La boutique ajoute un 8e microservice (**shop**) et une base **PostgreSQL**. Tout l'ancien projet est conservé.

## 1. Remplacer le dossier

1. Arrêter ce qui tourne : dans VS Code, `docker compose down` (si Compose tourne) et/ou `minikube stop`.
2. Extraire le nouveau `olivechain.zip` à la place de l'ancien dossier `D:\olivechain\` (remplacer tous les fichiers).
3. Rouvrir le dossier `D:\olivechain\olivechain` dans VS Code.

## 2. Docker Compose (le plus simple, à faire d'abord)

```powershell
Remove-Item Env:GATEWAY -ErrorAction SilentlyContinue
docker compose up -d --build
python scripts/demo.py catalogue
```
Ouvrir **http://localhost:8090/boutique/**

```powershell
python scripts/demo.py acheter    # une commande : le stock baisse
python scripts/demo.py retrait    # ouvrir la fiche produit pendant la pause, puis Entrée
```

## 3. Kubernetes (minikube)

Si le port 8080 est pris par Compose : `docker compose down`.

```powershell
minikube start
docker compose build
minikube image load olivechain/shop:1.0
minikube image load olivechain/notification:1.0
minikube image load olivechain/batch:1.0
docker pull postgres:16-alpine
minikube image load postgres:16-alpine
kubectl apply -f k8s/base/
kubectl apply -f k8s/services/
kubectl apply -f k8s/istio/
kubectl -n olivechain rollout restart deploy/notification deploy/batch
kubectl -n olivechain get pods -w
```
Attendre `postgres 2/2` et `shop 3/3` (Ctrl+C pour quitter), puis dans un autre terminal :
```powershell
kubectl -n istio-system port-forward --address 0.0.0.0 svc/istio-ingressgateway 8080:80
```
Et dans un troisième :
```powershell
$env:GATEWAY="http://localhost:8080"
python scripts/demo.py catalogue
```
Ouvrir **http://localhost:8080/boutique/**

Le script `scripts\start-demo.ps1` ouvre maintenant aussi la boutique.

## Scanner les QR codes avec un téléphone

Par défaut, le QR code contient `http://localhost:8080/...`. Sur le téléphone, « localhost » désigne le téléphone lui-même : il affiche « serveur introuvable ». Il faut mettre dans le QR code **l'adresse IP du PC sur le Wi-Fi**, et autoriser cette connexion dans le pare-feu Windows. Un script fait tout :

```powershell
powershell -ExecutionPolicy Bypass -File scripts\scan-telephone.ps1               # Docker Compose
powershell -ExecutionPolicy Bypass -File scripts\scan-telephone.ps1 -Kubernetes   # minikube
```

Il trouve l'IP (comme `ipconfig`), ouvre les ports 8080 et 8090 dans le pare-feu (cliquer « Oui » à la demande administrateur) et redémarre Batch, Trace et Shop avec `TRACE_PUBLIC_URL=http://<IP>:8080` (fichier `.env` pour Compose, ConfigMap pour Kubernetes). Les QR codes des lots déjà créés sont aussi corrigés.

- Le téléphone doit être sur le **même Wi-Fi** que le PC. Test : ouvrir `http://<IP>:8080` dans le navigateur du téléphone.
- En Kubernetes, le port-forward doit écouter sur toutes les cartes : `kubectl -n istio-system port-forward --address 0.0.0.0 svc/istio-ingressgateway 8080:80` (déjà le cas dans `start-demo.ps1`).
- Le Wi-Fi de l'école isole souvent les appareils entre eux : activer alors le **partage de connexion du téléphone**, y connecter le PC, et relancer le script (l'IP change).
- À la main, sans script : `ipconfig` (ligne « Adresse IPv4 » de la carte Wi-Fi), mettre `TRACE_PUBLIC_URL=http://192.168.x.x:8080` dans un fichier `.env` à la racine du projet, puis `docker compose up -d`.
