# Déployer OliveChain sur Kubernetes, pas à pas (Windows + VS Code)

Durée : environ 1 h la première fois (surtout des téléchargements), puis 5 minutes les fois suivantes.
Il faut un PC avec au moins 16 Go de RAM idéalement (8 Go minimum, voir « Dépannage »).

Tout se fait dans le **terminal de VS Code** (menu *Terminal > Nouveau terminal*, c'est un PowerShell).
Pour ouvrir un 2e ou 3e terminal : bouton **+** en haut à droite du panneau terminal.

---

## Étape 0 : préparer

1. Ouvre **Docker Desktop** et attends qu'il soit vert (« Engine running »).
2. Dans VS Code : *Fichier > Ouvrir le dossier* → `D:\olivechain\olivechain`.
3. Arrête la version Docker Compose pour libérer la mémoire :
   ```powershell
   docker compose down
   Remove-Item Env:GATEWAY -ErrorAction SilentlyContinue
   ```

## Étape 1 : installer les outils (une seule fois)

### 1.1 minikube et kubectl
```powershell
winget install -e --id Kubernetes.minikube
winget install -e --id Kubernetes.kubectl
```

### 1.2 istioctl
1. Télécharge **istio-1.23.2-win.zip** sur https://github.com/istio/istio/releases/tag/1.23.2 (section *Assets*).
2. Décompresse-le dans `C:\` : tu dois obtenir `C:\istio-1.23.2\bin\istioctl.exe`.
3. Ajoute-le au PATH :
   ```powershell
   [Environment]::SetEnvironmentVariable("Path", $env:Path + ";C:\istio-1.23.2\bin", "User")
   ```

### 1.3 CLI Dapr
```powershell
powershell -Command "iwr -useb https://raw.githubusercontent.com/dapr/cli/master/install/install.ps1 | iex"
```

### 1.4 Redémarrer VS Code
**Ferme complètement VS Code et rouvre-le** (sinon le terminal ne voit pas les nouveaux outils). Vérifie :
```powershell
minikube version
kubectl version --client
istioctl version --remote=false
dapr version
```
Les 4 commandes doivent afficher une version. Si l'une dit « n'est pas reconnu », refais son installation puis redémarre VS Code.

## Étape 2 : déployer

Deux possibilités. **Option A** (recommandée) : un seul script. **Option B** : les commandes une par une, pour comprendre (utile pour le rapport).

### Option A : le script
```powershell
powershell -ExecutionPolicy Bypass -File scripts\k8s-deploy.ps1
```
Il dure 10 à 20 minutes la première fois. Passe ensuite directement à l'étape 3.

### Option B : à la main

**2.1 Démarrer le cluster** (un « Kubernetes » complet dans un conteneur Docker)
```powershell
minikube start --driver=docker --kubernetes-version=v1.31.0 --cpus 4 --memory 6144
minikube addons enable metrics-server
kubectl get nodes
```
Résultat attendu : `minikube   Ready   control-plane`.

**2.2 Installer Istio et ses outils d'observabilité**
```powershell
istioctl install --set profile=demo -y
kubectl apply -f C:\istio-1.23.2\samples\addons
```
Si la 2e commande affiche une erreur sur Kiali, relance-la une fois. Vérifie :
```powershell
kubectl get pods -n istio-system
```
Attends que tout soit `Running` (1 à 3 minutes).

**2.3 Installer Dapr dans le cluster**
```powershell
dapr init -k --enable-mtls=false --wait
dapr status -k
```
Tous les composants doivent être `Running` et `HEALTHY: True`.

**2.4 Charger les images dans minikube**
minikube a son propre stockage d'images : on construit avec Docker Desktop, puis on copie les images dans minikube.
```powershell
docker compose build
foreach ($s in "harvest","mill","lab","batch","fraud","trace","notification","shop") { minikube image load "olivechain/${s}:1.0" }
docker pull postgres:16-alpine
minikube image load postgres:16-alpine
minikube image ls | Select-String "olivechain|postgres"
```
La dernière commande doit lister les 8 images OliveChain et l'image postgres. (Ne pas utiliser `minikube docker-env` : il ne marche pas sous Windows avec le runtime containerd de minikube.)

**2.5 Déployer l'application**
```powershell
kubectl apply -f k8s/base/
kubectl apply -f k8s/dapr/
kubectl apply -f k8s/services/
kubectl apply -f k8s/istio/
```
Puis observe le démarrage (Ctrl+C pour quitter) :
```powershell
kubectl -n olivechain get pods -w
```
Résultat attendu après 2 à 4 minutes :
```
NAME                            READY   STATUS    RESTARTS
batch-xxxx                      3/3     Running   0
fraud-xxxx (x2)                 3/3     Running   0
harvest-xxxx (x2)               3/3     Running   0
...
postgres-xxxx                   2/2     Running   0
redis-xxxx                      2/2     Running   0
shop-xxxx                       3/3     Running   0
```
**3/3** = ton application + le sidecar Dapr + le proxy Istio. Redis et PostgreSQL ont 2/2 (pas de Dapr). Quelques `RESTARTS` au début sont normaux.

## Étape 3 : ouvrir l'application

**Terminal 2** (bouton +), à laisser ouvert pendant toute la démo :
```powershell
kubectl -n istio-system port-forward --address 0.0.0.0 svc/istio-ingressgateway 8080:80
```
Ouvre http://localhost:8080 : c'est le tableau de bord, servi cette fois via Istio.
Ouvre aussi **http://localhost:8080/boutique/** : la boutique en ligne.

**Terminal 3** :
```powershell
$env:GATEWAY="http://localhost:8080"
python scripts/demo.py normal
python scripts/demo.py fraud
python scripts/demo.py catalogue   # remplit la boutique
```
La première ligne affichée doit être `Cible : Kubernetes via la gateway http://localhost:8080`.

## Étape 4 : les outils d'administration

Chacun dans un terminal (il ouvre le navigateur tout seul, Ctrl+C pour fermer) :
```powershell
istioctl dashboard kiali      # Graph > namespace olivechain : le trafic entre services, cadenas = mTLS
istioctl dashboard grafana    # + > Import > téléverser monitoring/grafana/dashboards/olivechain.json
istioctl dashboard jaeger     # traces d'une requête à travers les services
```
Pour avoir des données dans Kiali, lance `python scripts/demo.py load 60` dans le terminal 3.

Commandes utiles pour montrer au jury :
```powershell
kubectl -n olivechain get all
kubectl -n olivechain get hpa
kubectl -n olivechain describe pod -l app=fraud
kubectl -n olivechain logs -l app=fraud -c fraud -f
kubectl -n olivechain get components,configurations     # objets Dapr
kubectl -n olivechain get gateway,virtualservice,destinationrule,peerauthentication   # objets Istio
```

## Étape 5 : répéter les démos

Suis `docs/SOUTENANCE.md`, démos 3 à 8 (garde `$env:GATEWAY` dans le terminal 3). Sous PowerShell, la boucle du canary s'écrit :
```powershell
1..50 | ForEach-Object { (Invoke-WebRequest http://localhost:8080/ -UseBasicParsing).Content -match "Trace v2" } | Group-Object | Select-Object Name, Count
```
(`True` = requêtes servies par la v2.)

## Arrêter et reprendre

**Arrêter** (tout est conservé : images, Pods, données) :
```powershell
minikube stop
```
Puis tu peux fermer VS Code, Docker Desktop et éteindre le PC.

**Reprendre un autre jour, ou le jour de la soutenance :**
1. Lance **Docker Desktop** et attends l'icône verte.
2. Ouvre `D:\olivechain\olivechain` dans VS Code, puis un terminal.
3. Lance :
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\start-demo.ps1
   ```
   Le script démarre minikube, attend les Pods, ouvre le port-forward et Kiali dans deux fenêtres, puis le tableau de bord dans le navigateur.
4. Dans le terminal VS Code :
   ```powershell
   $env:GATEWAY="http://localhost:8080"
   python scripts/demo.py normal
   ```
Tout supprimer : `minikube delete`.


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

---

## Dépannage

| Symptôme | Cause et solution |
|---|---|
| `ErrImageNeverPull` ou `ImagePullBackOff` sur un service OliveChain | Les images ne sont pas dans minikube. Refaire l'étape 2.4 puis `kubectl -n olivechain rollout restart deploy` |
| Pods en `Pending` | Pas assez de CPU ou de mémoire. `kubectl -n olivechain describe pod <nom>` (voir *Events*). Solution : `minikube delete` puis `minikube start --kubernetes-version=v1.31.0 --cpus 4 --memory 8192` si le PC a 16 Go, ou alléger : `kubectl -n olivechain scale deploy trace batch --replicas=1` |
| Pod en `CrashLoopBackOff` | Lire les logs : `kubectl -n olivechain logs <pod> -c daprd` puis `-c <nom-du-service>` et m'envoyer la sortie |
| Pods bloqués en `2/3` | Le sidecar Dapr attend Redis. Vérifier `kubectl -n olivechain get pods -l app=redis` puis attendre 1 minute |
| `minikube start` échoue | Docker Desktop doit être lancé. Sinon `minikube delete` puis recommencer |
| Le téléphone affiche « serveur introuvable » au scan | Lancer `scripts\scan-telephone.ps1 -Kubernetes` (voir la section « Scanner les QR codes avec un téléphone ») |
| http://localhost:8080 ne répond pas | Le port-forward du terminal 2 s'est arrêté : le relancer |
| `demo.py` renvoie des 404 | Vérifier `$env:GATEWAY="http://localhost:8080"` dans ce terminal |
| La boutique affiche « aucune huile » | Lancer `python scripts/demo.py catalogue` (avec `$env:GATEWAY` en Kubernetes) |
| Pod `shop` redémarre en boucle | PostgreSQL pas encore prêt : attendre 1 minute (`kubectl -n olivechain get pods -l app=postgres`). Logs : `kubectl -n olivechain logs -l app=shop -c shop` |
| PC trop lent (8 Go de RAM) | Ne pas installer les addons d'Istio sauf Kiali et Prometheus : `kubectl apply -f C:\istio-1.23.2\samples\addons\prometheus.yaml` et `kiali.yaml` |
