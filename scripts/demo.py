#!/usr/bin/env python3
"""
Script de démonstration OliveChain (Python standard, aucune dépendance).

  python scripts/demo.py normal       # parcours complet d'une bouteille honnête
  python scripts/demo.py fraud        # moulin fraudeur : 500 kg -> 300 L  => lot bloqué
  python scripts/demo.py overbottle   # embouteilleur qui met plus d'huile que pressé
  python scripts/demo.py load 60      # saison de récolte : charge pendant 60 s (démo HPA)
  python scripts/demo.py panne fraud  # démo résilience : arrête le service Fraud ET son sidecar Dapr
  python scripts/demo.py reprise fraud  # le redémarre : les événements en attente dans Redis sont traités
  python scripts/demo.py catalogue    # remplit la boutique : 12 huiles de 12 régions (Chemlali, Chetoui, ...)
  python scripts/demo.py acheter      # un client commande en ligne : le stock baisse dans PostgreSQL
  python scripts/demo.py retrait      # un lot EN VENTE devient frauduleux : la boutique le retire toute seule
  python scripts/demo.py crm          # CRM : plusieurs clients commandent, fiches, fidélité et segments
  python scripts/demo.py rappel       # CRM : un client a acheté un lot ensuite bloqué -> « client à contacter »

Cible :
  - Docker Compose (défaut) : chaque service sur son port (8001..8006, trace 8080, boutique 8090, CRM 8007)
  - Kubernetes + Istio      : GATEWAY=http://<ip-ingress> python scripts/demo.py normal
"""
import json
import os
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

GATEWAY = os.getenv("GATEWAY")  # ex. http://localhost:8080 en Kubernetes (Istio Ingress)
PORTS = {"harvest": 8001, "mill": 8002, "lab": 8003, "batch": 8004, "fraud": 8005, "notification": 8006, "trace": 8080,
         "shop": 8090, "customer": 8007}


def url(service: str, path: str) -> str:
    if service == "shop":   # la boutique expose son API sous /boutique/api
        return f"{GATEWAY.rstrip('/')}/api/shop{path}" if GATEWAY else f"http://localhost:8090/boutique/api{path}"
    if GATEWAY:
        return f"{GATEWAY.rstrip('/')}/api/{service}{path}" if service != "trace" else f"{GATEWAY.rstrip('/')}{path}"
    return f"http://localhost:{PORTS[service]}{path}"


def call(service: str, path: str, body: dict | None = None, quiet: bool = False):
    req = urllib.request.Request(url(service, path), method="POST" if body is not None else "GET",
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        try:
            detail = json.loads(e.read() or b"{}").get("detail")
        except ValueError:
            detail = None
        data = {"http_error": e.code, "detail": detail}
    except (urllib.error.URLError, OSError):
        print(f"  \033[1;33m⚠ Service « {service} » indisponible.\033[0m", end=" ")
        if service == "fraud":
            print("Les événements attendent dans Redis : ils seront traités au redémarrage de Fraud.")
        else:
            print("Vérifiez qu'il tourne (docker compose ps).")
        return None
    if not quiet:
        print(f"  {'POST' if body is not None else 'GET '} {service}{path} -> {json.dumps(data, ensure_ascii=False)[:160]}")
    return data


def step(title: str):
    time.sleep(float(os.getenv("PAUSE", "1.5")))  # laisse le temps au jury (et aux événements)
    print(f"\n\033[1;32m▶ {title}\033[0m")


def need(result, key: str):
    """Arrête proprement la démo si une étape a échoué."""
    if not isinstance(result, dict) or key not in result:
        print("\n\033[1;31m✖ Étape refusée, démo interrompue.\033[0m")
        if GATEWAY:
            print(f"  Mode Kubernetes actif (GATEWAY={GATEWAY}). Pour Docker Compose, supprimez la variable :")
            print("  PowerShell : Remove-Item Env:GATEWAY      bash : unset GATEWAY")
        sys.exit(1)
    return result


def chain(olive_kg: float, oil_liters: float, bottles: int, mill: str, farmer: str = "Mohamed Ben Ali",
          region: str = "Sfax", orchard: str = "Verger El Hencha", variety: str = "Chemlali",
          volume: float = 1.0, acidity: float = 0.3):
    step(f"1. L'agriculteur déclare {olive_kg:.0f} kg d'olives (HarvestRecorded)")
    h = call("harvest", "/harvests", {"farmer": farmer, "region": region, "orchard": orchard,
                                      "variety": variety, "olive_kg": olive_kg})
    need(h, "harvest_id")
    step(f"2. Le moulin « {mill} » déclare {oil_liters:.0f} L d'huile (OilPressed)")
    p = call("mill", "/pressings", {"harvest_id": h["harvest_id"], "mill_name": mill, "oil_liters": oil_liters})
    need(p, "pressing_id")
    step("3. Le laboratoire analyse l'huile (QualityCertified)")
    call("lab", "/analyses", {"pressing_id": p["pressing_id"], "acidity": acidity, "peroxide": 8})
    step(f"4. L'embouteilleur crée un lot de {bottles} bouteilles de {volume:g} L avec QR code (BatchBottled)")
    b = call("batch", "/batches", {"pressing_id": p["pressing_id"], "bottler": "Carthage Oil", "bottles": bottles,
                                   "bottle_volume_l": volume})
    return h, p, b


def ship(batch_id: str):
    step("5. L'exportateur expédie le lot (ShipmentSent)")
    return call("batch", f"/batches/{batch_id}/ship", {"exporter": "Tunisian Olive Export SA",
                                                       "destination": "Montréal, Canada"})


def normal():
    _, _, b = chain(500, 100, 100, "Huilerie Zitouna Sfax")
    need(b, "batch_id")
    time.sleep(1)
    ship(b["batch_id"])
    print(f"\n✅ Scannez le QR code : {url('trace', '/scan/' + b['batch_id'])}")


def fraud():
    _, p, b = chain(500, 300, 100, "Moulin El Ghach")
    step("Fraud a reçu OilPressed : 300 L pour 500 kg, rendement 0.60 L/kg > 0.25 => FraudSuspected")
    time.sleep(3)
    if call("fraud", f"/alerts?pressing_id={p['pressing_id']}") is None:
        print("\n⏳ Fraud est arrêté : personne ne surveille, le lot est créé (statut BOTTLED).")
        print("   Lancez « python scripts/demo.py reprise fraud » puis regardez le lot passer en BLOCKED.")
        print(f"   {url('trace', '/')}")
        return
    if b and "batch_id" in b:
        step("L'exportateur essaie d'expédier le lot...")
        ship(b["batch_id"])
        print(f"\n⛔ Scannez le QR code : {url('trace', '/scan/' + b['batch_id'])}")
    else:
        print("\n⛔ Le pressage est déjà bloqué : l'embouteilleur ne peut pas créer de lot avec cette huile.")


def overbottle():
    _, p, b1 = chain(500, 100, 100, "Huilerie Zitouna Sfax")
    step("4 bis. Un 2e lot de 150 bouteilles sur le même pressage de 100 L (huile ajoutée !)")
    b2 = call("batch", "/batches", {"pressing_id": p["pressing_id"], "bottler": "Carthage Oil", "bottles": 150})
    time.sleep(3)
    call("batch", f"/batches/{b1['batch_id']}")
    call("batch", f"/batches/{b2['batch_id']}")
    print(f"\n⛔ Les deux lots sont bloqués : {url('trace', '/')}")


def compose(*args: str):
    cmd = ["docker", "compose", *args]
    print("  $", " ".join(cmd))
    subprocess.run(cmd, check=False)


def panne(service: str = "fraud"):
    """Arrête un service. En Docker Compose, il faut arrêter AUSSI son sidecar Dapr
    (<service>-dapr), qui partage le réseau du service."""
    step(f"Panne simulée du service {service}")
    if GATEWAY:
        subprocess.run(["kubectl", "-n", "olivechain", "scale", f"deploy/{service}", "--replicas=0"])
    else:
        compose("stop", f"{service}-dapr", service)
    print(f"\nLe service {service} est arrêté. Lancez maintenant : python scripts/demo.py fraud")


def reprise(service: str = "fraud"):
    step(f"Redémarrage du service {service}")
    def blocked_now() -> set:
        return {b["batch_id"] for b in (call("batch", "/batches", quiet=True) or [])
                if isinstance(b, dict) and b.get("status") == "BLOCKED"}
    before = blocked_now()
    if GATEWAY:
        subprocess.run(["kubectl", "-n", "olivechain", "scale", f"deploy/{service}", "--replicas=2"])
    else:
        compose("start", service)
        compose("restart", f"{service}-dapr")   # le sidecar doit se rattacher au nouveau réseau du service
    print("\nAttente du traitement des événements restés dans Redis...")
    for _ in range(12):
        time.sleep(5)
        blocked = sorted(blocked_now() - before)
        if blocked:
            print(f"✅ Événements rattrapés : lots bloqués {', '.join(blocked)}  ->  {url('trace', '/')}")
            return
    print("Pas encore de lot bloqué : regardez « docker compose logs fraud fraud-dapr ».")


def load(seconds: int = 60, threads: int = 10):
    print(f"Saison de récolte : {threads} coopératives envoient des récoltes pendant {seconds} s...")
    stop = time.time() + seconds
    count = [0]

    def worker():
        while time.time() < stop:
            call("harvest", "/harvests", {"farmer": "Coopérative", "region": "Sfax", "orchard": "Charge",
                                          "olive_kg": 500}, quiet=True)
            count[0] += 1

    ts = [threading.Thread(target=worker) for _ in range(threads)]
    [t.start() for t in ts]
    while any(t.is_alive() for t in ts):
        time.sleep(5)
        print(f"  {count[0]} récoltes envoyées")


# ---------------------------------------------------------------- Boutique en ligne (service Shop)
CATALOGUE = [
    dict(farmer="Mohamed Ben Ali", region="Sfax", orchard="Verger El Hencha", variety="Chemlali",
         olive_kg=600, oil=120, bottles=80, volume=1.0, mill="Huilerie Zitouna Sfax", acidity=0.3),
    dict(farmer="Fatma Trabelsi", region="Béja", orchard="Domaine Oued Zarga", variety="Chetoui",
         olive_kg=400, oil=80, bottles=100, volume=0.75, mill="Moulin de Testour", acidity=0.2),
    dict(farmer="Hédi Gharbi", region="Gabès", orchard="Oasis de Chenini", variety="Zarrazi",
         olive_kg=300, oil=60, bottles=120, volume=0.5, mill="Huilerie du Sud", acidity=0.4),
    dict(farmer="Salma Jaziri", region="Kairouan", orchard="Ferme Oueslatia", variety="Oueslati",
         olive_kg=500, oil=100, bottles=30, volume=3.0, mill="Moulin El Ala", acidity=0.25),
    dict(farmer="Karim Mejri", region="Sousse", orchard="Oliveraie de Msaken", variety="Chemlali",
         olive_kg=350, oil=70, bottles=60, volume=0.5, mill="Huilerie du Sahel", acidity=0.5),
    dict(farmer="Amel Bouzid", region="Nabeul", orchard="Verger du Cap Bon", variety="Chetoui",
         olive_kg=450, oil=90, bottles=18, volume=5.0, mill="Moulin de Grombalia", acidity=0.35),
    dict(farmer="Nizar Haddad", region="Zaghouan", orchard="Domaine Jebel Zaghouan", variety="Chetoui",
         olive_kg=250, oil=50, bottles=40, volume=1.0, mill="Moulin de Zaghouan", acidity=1.2),
    dict(farmer="Leila Ferchichi", region="Médenine", orchard="Oliveraie de Zarzis", variety="Zarrazi",
         olive_kg=400, oil=80, bottles=70, volume=1.0, mill="Huilerie de Zarzis", acidity=0.6),
    dict(farmer="Youssef Karray", region="Mahdia", orchard="Ferme Chebba", variety="Chemlali",
         olive_kg=300, oil=60, bottles=50, volume=0.75, mill="Moulin de Mahdia", acidity=0.45),
    dict(farmer="Rim Ayari", region="Siliana", orchard="Verger de Makthar", variety="Oueslati",
         olive_kg=200, oil=40, bottles=50, volume=0.25, mill="Moulin de Makthar", acidity=0.2),
    dict(farmer="Sami Laabidi", region="Sidi Bouzid", orchard="Oliveraie de Regueb", variety="Chemlali",
         olive_kg=550, oil=110, bottles=35, volume=3.0, mill="Huilerie Sidi Bouzid", acidity=1.5),
    dict(farmer="Ines Chaabane", region="Monastir", orchard="Domaine de Ksibet", variety="Chemlali",
         olive_kg=320, oil=64, bottles=90, volume=0.5, mill="Moulin de Monastir", acidity=0.3),
]


def shop_home() -> str:
    return f"{GATEWAY.rstrip('/')}/boutique/" if GATEWAY else "http://localhost:8090/boutique/"


def products():
    r = call("shop", "/products", quiet=True)
    return r if isinstance(r, list) else []   # erreur (ex. 503 : Pods pas encore prêts) -> aucun produit


def wait_product(batch_id: str, timeout: int = 20):
    for _ in range(timeout):
        for prod in products():
            if prod.get("batch_id") == batch_id:
                return prod
        time.sleep(1)
    return None


def catalogue():
    os.environ.setdefault("PAUSE", "0.3")
    for c in CATALOGUE:
        print(f"\n\033[1;36m═══ {c['variety']} de {c['region']} ═══\033[0m")
        _, _, b = chain(c["olive_kg"], c["oil"], c["bottles"], c["mill"], c["farmer"], c["region"],
                        c["orchard"], c["variety"], c["volume"], c["acidity"])
        need(b, "batch_id")
    step("La boutique reçoit BatchBottled par Dapr et crée les fiches produit dans PostgreSQL")
    time.sleep(3)
    for prod in products():
        print(f"  🫒 {prod['sku']:<14} {prod['name']:<40} {prod['price']:>7.2f} DT  stock {prod['stock']:<4} {prod['status']}")
    print(f"\n🛒 Ouvrez la boutique : {shop_home()}")


def acheter():
    client = {"customer_name": "Asma Ben Salah", "email": "client@example.com",
              "phone": "+216 20 000 000", "address": "12 rue de l'Olivier", "city": "Tunis"}
    o, choix = None, []
    for essai in range(6):
        dispo = [p for p in products() if p["status"] == "EN_VENTE" and p["stock"] > 0]
        if not dispo:
            print("Aucun produit en vente : tapez R dans le menu (remise à zéro) ou lancez « python scripts/demo.py catalogue ».")
            sys.exit(1)
        choix = dispo[:2]
        if essai == 0:
            step("Stock avant la commande (lu dans PostgreSQL)")
        for p in choix:
            print(f"  {p['sku']:<14} {p['name']:<40} stock {p['stock']}")
        step("Le client « Asma Ben Salah » commande en ligne (paiement à la livraison)")
        o = call("shop", "/orders", {**client, "items": [{"sku": p["sku"], "quantity": i + 2} for i, p in enumerate(choix)]})
        if isinstance(o, dict) and o.get("http_error") == 409:
            # un produit venait d'un pressage frauduleux : la boutique vient de le retirer, on en choisit un autre
            print("  ↪ Produit retiré par le contrôle qualité (fraude d'une démo précédente) : on choisit d'autres bouteilles.")
            time.sleep(1)
            continue
        break
    need(o, "order_number")
    step("Stock après la commande (transaction SQL SELECT ... FOR UPDATE)")
    for p in choix:
        after = call("shop", f"/products/{p['sku']}", quiet=True)
        print(f"  {p['sku']:<14} stock {p['stock']} -> {after['stock']}")
    step("OrderPlaced publié sur Dapr : Notification prévient la préparation de commande")
    time.sleep(1)
    print(f"\n✅ Commande {o['order_number']} : {o['total']:.2f} DT (dont livraison {o['shipping']:.2f} DT)")


def retrait():
    os.environ.setdefault("PAUSE", "0.8")
    print("\033[1;36mScénario : un lot honnête est en vente... puis l'embouteilleur triche sur le même pressage.\033[0m")
    _, p, b1 = chain(500, 100, 100, "Huilerie Zitouna Sfax")
    need(b1, "batch_id")
    prod = wait_product(b1["batch_id"])
    if prod:
        print(f"  🛒 En vente sur la boutique : {prod['sku']}  {prod['name']}  {prod['price']:.2f} DT  [{prod['status']}]")
    input("\n   ⏸  Ouvrez la fiche produit dans la boutique, puis appuyez sur Entrée...")
    step("Un 2e lot de 150 bouteilles sur le même pressage de 100 L (huile ajoutée !)")
    call("batch", "/batches", {"pressing_id": p["pressing_id"], "bottler": "Carthage Oil", "bottles": 150})
    step("Fraud publie FraudSuspected -> Batch bloque les lots -> Shop retire le produit de la vente")
    for _ in range(15):
        time.sleep(1)
        after = call("shop", f"/products/{prod['sku']}", quiet=True) if prod else None
        if after and after.get("status") == "RETIRE":
            print(f"  ⛔ {after['sku']} : {after['status']} ({after.get('blocked_reason')})")
            break
    print("\n⛔ Regardez la boutique : la bouteille est grisée, « Retiré de la vente », impossible de l'acheter.")


# ---------------- CRM (service Customer) ----------------
def crm_home() -> str:
    return f"{GATEWAY.rstrip('/')}/crm" if GATEWAY else "http://localhost:8007/crm"


CLIENTS = [  # clients fictifs pour la démonstration
    {"customer_name": "Leila Trabelsi", "email": "leila.trabelsi@example.com", "phone": "+216 22 111 222",
     "address": "5 avenue Habib Bourguiba", "city": "Sousse", "orders": [1]},
    {"customer_name": "Karim Jaziri", "email": "karim.jaziri@example.com", "phone": "+216 98 333 444",
     "address": "18 route de Gabès", "city": "Sfax", "orders": [2, 3]},
    {"customer_name": "Yasmine Gharbi", "email": "yasmine.gharbi@example.com", "phone": "+216 55 555 666",
     "address": "3 rue de Marseille", "city": "Tunis", "orders": [6, 8, 5, 4]},
]


def order_for(client: dict, product: dict, qty: int):
    body = {k: v for k, v in client.items() if k != "orders"}
    return call("shop", "/orders", {**body, "items": [{"sku": product["sku"], "quantity": qty}]}, quiet=True)


def show_crm():
    st = call("customer", "/stats", quiet=True) or {}
    st = st if "customers" in st else {}
    print(f"  👥 {st.get('customers', 0)} clients · {st.get('orders', 0)} commandes · {st.get('revenue', 0):.2f} DT · "
          f"panier moyen {st.get('average_basket', 0):.2f} DT · réachat {st.get('repeat_rate', 0)} %")
    cs = call("customer", "/customers", quiet=True)
    for c in cs if isinstance(cs, list) else []:
        flag = "  ⚠ À CONTACTER" if c.get("to_contact") else ""
        print(f"  {c['name']:<18} {c['city']:<8} {c['segment']:<9} {c['orders_count']} cmd  {c['total_spent']:>8.2f} DT  "
              f"{c['loyalty_points']:>5} pts  {c.get('favorite_variety') or ''}{flag}")


def crm():
    dispo = [p for p in products() if p["status"] == "EN_VENTE" and p["stock"] > 10]
    if not dispo:
        print("Aucun produit en vente : lancez d'abord « python scripts/demo.py catalogue ».")
        sys.exit(1)
    os.environ.setdefault("PAUSE", "0.8")
    for client in CLIENTS:
        step(f"{client['customer_name']} ({client['city']}) passe {len(client['orders'])} commande(s) sur la boutique")
        for n, qty in enumerate(client["orders"]):
            o = order_for(client, dispo[n % len(dispo)], qty)
            if o and "order_number" in o:
                print(f"  🛒 {o['order_number']} : {qty} × {dispo[n % len(dispo)]['name']} = {o['total']:.2f} DT")
    step("OrderPlaced (Dapr Pub/Sub) -> le CRM met à jour les fiches clients, les points et les segments")
    time.sleep(3)
    show_crm()
    print(f"\n👥 Ouvrez le CRM : {crm_home()}")


def rappel():
    os.environ.setdefault("PAUSE", "0.8")
    print("\033[1;36mScénario : un client achète une bouteille... puis le lot est bloqué pour fraude.\033[0m")
    _, p, b1 = chain(500, 100, 100, "Huilerie Zitouna Sfax")
    need(b1, "batch_id")
    prod = wait_product(b1["batch_id"])
    if not prod:
        print("Le produit n'est pas apparu dans la boutique.")
        sys.exit(1)
    client = {"customer_name": "Sami Haddad", "email": "sami.haddad@example.com", "phone": "+216 27 777 888",
              "address": "9 rue Ibn Khaldoun", "city": "Bizerte"}
    step("Sami Haddad (Bizerte) achète 2 bouteilles de ce lot")
    o = need(order_for(client, prod, 2), "order_number")
    print(f"  🛒 {o['order_number']} : 2 × {prod['name']}")
    step("L'embouteilleur triche sur le même pressage : 150 bouteilles avec 100 L pressés")
    call("batch", "/batches", {"pressing_id": p["pressing_id"], "bottler": "Carthage Oil", "bottles": 150})
    step("FraudSuspected -> la boutique retire le produit ET le CRM retrouve les clients qui l'ont acheté")
    for _ in range(15):
        time.sleep(1)
        rc = call("customer", "/recalls", quiet=True)
        r = [x for x in (rc if isinstance(rc, list) else []) if x["pressing_id"] == p["pressing_id"]]
        if r:
            for x in r:
                print(f"  ⚠ À contacter : {x['name']} ({x['phone']}), {x['bottles']} bouteille(s) : {x['reason']}")
            break
    print(f"\n👥 Ouvrez le CRM : {crm_home()} (encadré rouge « Rappel produit »)")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "normal"
    mode = f"Kubernetes via la gateway {GATEWAY}" if GATEWAY else "Docker Compose (localhost)"
    print(f"\033[2mCible : {mode}\033[0m")
    {"normal": normal, "fraud": fraud, "overbottle": overbottle,
     "load": lambda: load(int(sys.argv[2]) if len(sys.argv) > 2 else 60),
     "panne": lambda: panne(sys.argv[2] if len(sys.argv) > 2 else "fraud"),
     "reprise": lambda: reprise(sys.argv[2] if len(sys.argv) > 2 else "fraud"),
     "catalogue": catalogue, "acheter": acheter, "retrait": retrait, "crm": crm, "rappel": rappel}[cmd]()
