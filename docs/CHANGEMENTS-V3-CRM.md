# Ce qui change dans la version 3 (CRM cloud native)

Le prof demande de présenter le projet comme un **« Déploiement d'un CRM cloud native basé sur une architecture microservices »**. La partie cloud native et microservices existait déjà ; la v3 ajoute le vrai volet **CRM** (gestion de la relation client).

## 1. Nouveau microservice : `customer` (le CRM), le 9e service
- `services/customer/` : `main.py`, `Dockerfile`, `requirements.txt`.
- Fiche client créée automatiquement à chaque commande (événement `OrderPlaced`), même client reconnu grâce à son e-mail.
- Historique d'achats (avec le lot de chaque bouteille), points de fidélité (1 DT = 1 point, 100 points = 5 DT de remise).
- Segments : prospect, nouveau, régulier, fidèle, VIP.
- Prospects saisis à la main, interactions du service client (appel, e-mail, SMS, visite, réclamation).
- Rappel produit : si un lot déjà vendu est bloqué pour fraude, les clients qui l'ont acheté passent « à contacter ».
- Pages web : tableau de bord CRM `/crm` et fiche client `/crm/clients/{id}` ; API documentée sur `/docs`.
- Publie le nouveau topic `customer` : `CustomerCreated`, `CustomerSegmentChanged`, `CustomerRecallRequired`.

## 2. Petites modifications des services existants
- **shop** : l'événement `OrderPlaced` contient maintenant l'e-mail, le téléphone, et le lot/variété de chaque bouteille ; nouvelle page **Fidélité** dans la boutique ; la page de remerciement affiche les points gagnés.
- **notification** : écoute aussi le topic `customer` (nouveau client, changement de segment, rappel produit).
- **trace** : le tableau de bord affiche un encadré « Clients (CRM) » et un lien vers le CRM.

## 3. Déploiement et administration
- `docker-compose.yml` : services `customer` + `customer-dapr` (port 8007).
- `k8s/services/customer.yaml` : Deployment + Service (sidecar Dapr, proxy Istio, sondes, ressources).
- `k8s/base/04-hpa.yaml` : HPA du CRM (1 à 3 Pods).
- `k8s/istio/` : routes `/crm` et `/api/customer/`, DestinationRule (mTLS) ; mêmes routes dans `k8s/demo/canary-*.yaml`.
- `monitoring/` : Prometheus lit le CRM ; 5 nouveaux panneaux Grafana (clients, fidèles + VIP, points, clients à contacter, clients par segment).
- Scripts : `customer` ajouté dans `k8s-deploy.sh`, `k8s-deploy.ps1`, `demo-prof.ps1` (nouvelle entrée **C** « CRM clients ») ; `demo.py` a deux nouveaux scénarios `crm` et `rappel`.

## 4. Documents
- **Rapport v3** : `rapport/Rapport_OliveChain_Complet_v3.docx` et `.pdf` (la v2 n'est pas modifiée), généré par `rapport/build_complet_v3.js`.
  - Nouveau titre ; résumé, introduction et conclusion recadrés CRM.
  - Nouvelle section 1.4 « Qu'est-ce qu'un CRM cloud native ? » avec le tableau des fonctions CRM.
  - Nouvel acteur « Service client », 6 nouveaux besoins fonctionnels (BF12 à BF17).
  - Nouvelle section 4.9 « Customer : le CRM », section 6.2 « Pourquoi un microservice CRM séparé ? ».
  - Nouvelle séquence « de la commande à la fiche client », section 9.3 « Le CRM clients » avec captures, tests CRM ajoutés.
- Diagrammes simples mis à jour : contexte, architecture, cas d'utilisation, séquence commande, déploiement, schéma global (9 Pods), Pub/Sub. Nouveaux : `21-sequence-crm`, `22-customer-crm`.
- Captures : `crm-dashboard.png`, `crm-fiche-client.png`, `boutique-fidelite.png`, `dashboard-crm.png`.
- `README.md`, `docs/ARCHITECTURE.md`, `docs/SOUTENANCE.md` (nouvelle démo 7 bis et questions du jury sur le CRM).

## 5. Pour mettre à jour ton cluster
Dans le menu `demo-prof.ps1`, l'option **0** détecte que le CRM manque et reconstruit puis déploie tout automatiquement.
