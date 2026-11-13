#!/usr/bin/env python3
"""
Script de démonstration OliveChain (Python standard, aucune dépendance).

  python scripts/demo.py normal       # parcours complet d'une bouteille honnête
  python scripts/demo.py fraud        # moulin fraudeur : 500 kg -> 300 L  => lot bloqué
  python scripts/demo.py overbottle   # embouteilleur qui met plus d'huile que pressé
  python scripts/demo.py load 60      # saison de récolte : charge pendant 60 s (démo HPA)
  python scripts/demo.py panne fraud  # démo résilience : arrête le service Fraud ET son sidecar Dapr
  python scripts/demo.py reprise fraud  # le redémarre : les événements en attente dans Redis sont traités
  python scripts/demo.py catalogue    # remplit la boutique : 4 huiles de 4 régions (Chemlali, Chetoui, ...)
  python scripts/demo.py acheter      # un client commande en ligne : le stock baisse dans PostgreSQL
  python scripts/demo.py retrait      # un lot EN VENTE devient frauduleux : la boutique le retire toute seule

Cible :
  - Docker Compose (défaut) : chaque service sur son port (8001..8006, trace 8080, boutique 8090)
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
         "shop": 8090}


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
]


def shop_home() -> str:
    return f"{GATEWAY.rstrip('/')}/boutique/" if GATEWAY else "http://localhost:8090/boutique/"


def products():
    return call("shop", "/products", quiet=True) or []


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
    dispo = [p for p in products() if p["status"] == "EN_VENTE" and p["stock"] > 0]
    if not dispo:
        print("Aucun produit en vente : lancez d'abord « python scripts/demo.py catalogue ».")
        sys.exit(1)
    choix = dispo[:2]
    step("Stock avant la commande (lu dans PostgreSQL)")
    for p in choix:
        print(f"  {p['sku']:<14} {p['name']:<40} stock {p['stock']}")
    step("Le client « Asma Ben Salah » commande en ligne (paiement à la livraison)")
    o = call("shop", "/orders", {"customer_name": "Asma Ben Salah", "email": "client@example.com",
                                 "phone": "+216 20 000 000", "address": "12 rue de l'Olivier", "city": "Tunis",
                                 "items": [{"sku": p["sku"], "quantity": i + 2} for i, p in enumerate(choix)]})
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


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "normal"
    mode = f"Kubernetes via la gateway {GATEWAY}" if GATEWAY else "Docker Compose (localhost)"
    print(f"\033[2mCible : {mode}\033[0m")
    {"normal": normal, "fraud": fraud, "overbottle": overbottle,
     "load": lambda: load(int(sys.argv[2]) if len(sys.argv) > 2 else 60),
     "panne": lambda: panne(sys.argv[2] if len(sys.argv) > 2 else "fraud"),
     "reprise": lambda: reprise(sys.argv[2] if len(sys.argv) > 2 else "fraud"),
     "catalogue": catalogue, "acheter": acheter, "retrait": retrait}[cmd]()
