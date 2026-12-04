"""
Customer Service : le CRM (gestion de la relation client) d'OliveChain.

Il construit automatiquement la fiche de chaque client à partir des commandes de la boutique,
sans jamais lire la base PostgreSQL du service Shop (principe « une base par microservice ») :
tout arrive par le bus d'événements Dapr.

- S'abonne (Dapr Pub/Sub) :
    order -> OrderPlaced     : crée ou met à jour la fiche client, l'historique d'achats,
                               les points de fidélité et le segment
    fraud -> FraudSuspected  : retrouve les clients qui ont acheté une bouteille du pressage suspect
                               et les met dans la liste « clients à contacter » (rappel produit)
- Publie (topic "customer") : CustomerCreated, CustomerSegmentChanged, CustomerRecallRequired
- Données : State Store Dapr (Redis), clés "customer:<id>" + un index des ids
- Pages web : /crm (tableau de bord clients) et /crm/clients/{id} (fiche client)
"""
import hashlib
import html
import logging
from collections import Counter as Tally
from typing import Literal

from fastapi import HTTPException
from fastapi.responses import HTMLResponse
from prometheus_client import Counter, Gauge
from pydantic import BaseModel, EmailStr, Field

from olive_common import APP_VERSION, EVENTS_RECEIVED, create_app, dapr, event_data, now_iso, subscription

app = create_app("customer", "OliveChain - CRM clients",
                 "Gestion de la relation client : fiches clients, historique d'achats, fidélité, segmentation, rappels produits.")
log = logging.getLogger("customer")

CUSTOMERS = Gauge("olivechain_customers", "Nombre de clients dans le CRM, par segment", ["segment"])
RECALLS = Gauge("olivechain_customers_to_contact", "Clients à contacter (rappel produit après une fraude)")
INTERACTIONS = Counter("olivechain_crm_interactions_total", "Interactions client enregistrées", ["channel"])
LOYALTY = Counter("olivechain_loyalty_points_total", "Points de fidélité distribués")

# ---------------- Règles de segmentation (simples et explicables) ----------------
# 1 point de fidélité par dinar dépensé. 100 points = 5 DT de remise (affiché au client).
SEGMENTS = ["PROSPECT", "NOUVEAU", "REGULIER", "FIDELE", "VIP"]
SEGMENT_LABEL = {"PROSPECT": "Prospect", "NOUVEAU": "Nouveau client", "REGULIER": "Client régulier",
                 "FIDELE": "Client fidèle", "VIP": "Client VIP"}


def segment_of(orders: int, spent: float) -> str:
    if orders == 0:
        return "PROSPECT"     # contact enregistré, pas encore d'achat
    if spent >= 1000:
        return "VIP"
    if orders >= 4 or spent >= 400:
        return "FIDELE"
    if orders >= 2 or spent >= 150:
        return "REGULIER"
    return "NOUVEAU"


def customer_id(email: str) -> str:
    """Identifiant stable dérivé de l'e-mail : la même personne garde toujours la même fiche."""
    return "CLI-" + hashlib.sha1(email.strip().lower().encode()).hexdigest()[:8].upper()


# ---------------- Accès aux données (State Store Dapr) ----------------
async def load(cid: str) -> dict | None:
    return await dapr.get(f"customer:{cid}")


async def store(c: dict) -> None:
    c["updated_at"] = now_iso()
    await dapr.save(f"customer:{c['id']}", c)
    await dapr.add_to_index("customers", c["id"], keep=2000)


async def all_customers() -> list[dict]:
    return await dapr.list_index("customers", "customer")


async def refresh_gauges(customers: list[dict] | None = None) -> None:
    customers = customers if customers is not None else await all_customers()
    counts = Tally(c["segment"] for c in customers)
    for s in SEGMENTS:
        CUSTOMERS.labels(s).set(counts.get(s, 0))
    RECALLS.set(sum(1 for c in customers if any(r["status"] == "A_CONTACTER" for r in c.get("recalls", []))))


def new_customer(name: str, email: str, phone: str = "", city: str = "", source: str = "BOUTIQUE") -> dict:
    return {"id": customer_id(email), "name": name, "email": email.strip().lower(), "phone": phone, "city": city,
            "source": source, "segment": "PROSPECT", "orders_count": 0, "total_spent": 0.0,
            "loyalty_points": 0, "first_order_at": None, "last_order_at": None, "favorite_variety": None,
            "marketing_consent": True, "tags": [], "notes": "", "orders": [], "interactions": [],
            "recalls": [], "created_at": now_iso()}


async def set_segment(c: dict) -> None:
    """Recalcule le segment ; publie un événement si le client change de segment."""
    old = c["segment"]
    c["segment"] = segment_of(c["orders_count"], c["total_spent"])
    if c["segment"] != old and c["segment"] not in ("PROSPECT", "NOUVEAU"):   # montée en gamme du client
        await dapr.publish("customer", "CustomerSegmentChanged", {
            "customer_id": c["id"], "customer_name": c["name"], "old_segment": old, "new_segment": c["segment"],
            "total_spent": c["total_spent"], "orders_count": c["orders_count"]})


# ---------------- Abonnements Dapr ----------------
@app.get("/dapr/subscribe", include_in_schema=False)
def subscribe():
    return [subscription("order", "/events/order"), subscription("fraud", "/events/fraud")]


@app.post("/events/order", include_in_schema=False)
async def on_order(envelope: dict):
    """OrderPlaced : met à jour la fiche client (idempotent : une commande n'est comptée qu'une fois)."""
    evt = event_data(envelope)
    EVENTS_RECEIVED.labels("order", evt.get("event_type", "?")).inc()
    if evt.get("event_type") != "OrderPlaced" or not evt.get("email"):
        return {"status": "SUCCESS"}   # ancien format d'événement sans e-mail : ignoré
    cid = customer_id(evt["email"])
    c = await load(cid)
    created = c is None
    if created:
        c = new_customer(evt["customer_name"], evt["email"], evt.get("phone", ""), evt.get("city", ""))
    if any(o["order_number"] == evt["order_number"] for o in c["orders"]):
        return {"status": "SUCCESS"}   # déjà traitée (livraison « at-least-once » de Dapr)

    total = float(evt["total"])
    points = int(total)
    c["orders"].insert(0, {"order_number": evt["order_number"], "date": evt.get("occurred_at", now_iso()),
                           "total": total, "city": evt.get("city", ""), "points": points,
                           "items": [{k: i.get(k) for k in ("sku", "name", "batch_id", "pressing_id", "variety",
                                                            "quantity", "unit_price")} for i in evt.get("items", [])]})
    c["orders_count"] += 1
    c["total_spent"] = round(c["total_spent"] + total, 2)
    c["loyalty_points"] += points
    c["name"], c["city"] = evt["customer_name"], evt.get("city") or c["city"]
    c["phone"] = evt.get("phone") or c["phone"]
    c["first_order_at"] = c["first_order_at"] or c["orders"][0]["date"]
    c["last_order_at"] = c["orders"][0]["date"]
    varieties = Tally()
    for o in c["orders"]:
        for i in o["items"]:
            if i.get("variety"):
                varieties[i["variety"]] += i.get("quantity") or 1
    c["favorite_variety"] = varieties.most_common(1)[0][0] if varieties else None
    await set_segment(c)
    await store(c)
    LOYALTY.inc(points)
    if created:
        await dapr.publish("customer", "CustomerCreated", {"customer_id": cid, "customer_name": c["name"],
                                                           "city": c["city"], "source": c["source"]})
    log.info("Client %s (%s) : commande %s, %.2f DT, segment %s", cid, c["name"], evt["order_number"], total, c["segment"])
    await refresh_gauges()
    return {"status": "SUCCESS"}


@app.post("/events/fraud", include_in_schema=False)
async def on_fraud(envelope: dict):
    """FraudSuspected : quels clients ont déjà acheté une bouteille de ce pressage ? -> rappel produit."""
    evt = event_data(envelope)
    EVENTS_RECEIVED.labels("fraud", evt.get("event_type", "?")).inc()
    pid = evt.get("pressing_id")
    if not pid:
        return {"status": "SUCCESS"}
    customers = await all_customers()
    for c in customers:
        bought = [(o["order_number"], i) for o in c["orders"] for i in o["items"] if i.get("pressing_id") == pid]
        if not bought or any(r["pressing_id"] == pid for r in c["recalls"]):
            continue
        recall = {"pressing_id": pid, "reason": evt.get("reason", "Suspicion de fraude"), "rule": evt.get("rule"),
                  "orders": sorted({n for n, _ in bought}), "bottles": sum(i.get("quantity") or 1 for _, i in bought),
                  "status": "A_CONTACTER", "created_at": now_iso(), "contacted_at": None}
        c["recalls"].insert(0, recall)
        await store(c)
        await dapr.publish("customer", "CustomerRecallRequired", {
            "customer_id": c["id"], "customer_name": c["name"], "phone": c["phone"], "pressing_id": pid,
            "bottles": recall["bottles"], "reason": recall["reason"]})
        log.warning("RAPPEL PRODUIT : %s (%s) a acheté %d bouteille(s) du pressage %s", c["name"], c["id"],
                    recall["bottles"], pid)
    await refresh_gauges()
    return {"status": "SUCCESS"}


# ---------------- API REST du CRM ----------------
class CustomerIn(BaseModel):
    name: str = Field(..., min_length=2, examples=["Leila Trabelsi"])
    email: EmailStr = Field(..., examples=["leila@example.com"])
    phone: str = Field("", examples=["+216 22 000 000"])
    city: str = Field("", examples=["Sousse"])
    source: Literal["BOUTIQUE", "SALON", "TELEPHONE", "PARTENAIRE", "RESEAUX_SOCIAUX"] = "SALON"
    notes: str = ""


class CustomerPatch(BaseModel):
    phone: str | None = None
    city: str | None = None
    notes: str | None = None
    tags: list[str] | None = None
    marketing_consent: bool | None = None


class InteractionIn(BaseModel):
    channel: Literal["APPEL", "EMAIL", "SMS", "VISITE", "RECLAMATION"] = Field(..., examples=["APPEL"])
    subject: str = Field(..., min_length=2, examples=["Suivi de commande"])
    note: str = Field("", examples=["Client satisfait, souhaite recevoir l'offre de Ramadan"])
    agent: str = Field("Service client", examples=["Service client"])


def summary(c: dict) -> dict:
    """Vue courte d'un client (liste)."""
    return {k: c.get(k) for k in ("id", "name", "email", "phone", "city", "segment", "orders_count", "total_spent",
                                  "loyalty_points", "last_order_at", "favorite_variety", "source", "tags")} | {
        "to_contact": any(r["status"] == "A_CONTACTER" for r in c.get("recalls", []))}


@app.get("/customers", tags=["crm"])
async def list_customers(segment: str | None = None, city: str | None = None, q: str | None = None,
                         to_contact: bool | None = None):
    """Liste des clients, triée par chiffre d'affaires (filtres : segment, ville, recherche, à contacter)."""
    out = [summary(c) for c in await all_customers()]
    if segment:
        out = [c for c in out if c["segment"] == segment.upper()]
    if city:
        out = [c for c in out if (c["city"] or "").lower() == city.lower()]
    if q:
        out = [c for c in out if q.lower() in f"{c['name']} {c['email']} {c['phone']}".lower()]
    if to_contact is not None:
        out = [c for c in out if c["to_contact"] == to_contact]
    return sorted(out, key=lambda c: (-c["total_spent"], c["name"]))


@app.post("/customers", tags=["crm"], status_code=201)
async def create_customer(body: CustomerIn):
    """Enregistre un prospect (contact pris sur un salon, au téléphone...). Il deviendra client à sa 1re commande."""
    cid = customer_id(body.email)
    if await load(cid):
        raise HTTPException(409, f"Ce client existe déjà ({cid})")
    c = new_customer(body.name, body.email, body.phone, body.city, body.source)
    c["notes"] = body.notes
    await store(c)
    await dapr.publish("customer", "CustomerCreated", {"customer_id": cid, "customer_name": c["name"],
                                                       "city": c["city"], "source": c["source"]})
    await refresh_gauges()
    return c


@app.get("/customers/by-email", tags=["crm"])
async def by_email(email: str):
    c = await load(customer_id(email))
    if not c:
        raise HTTPException(404, "Aucun client avec cet e-mail")
    return c


@app.get("/customers/{cid}", tags=["crm"])
async def get_customer(cid: str):
    c = await load(cid)
    if not c:
        raise HTTPException(404, "Client introuvable")
    return c


@app.patch("/customers/{cid}", tags=["crm"])
async def update_customer(cid: str, body: CustomerPatch):
    c = await get_customer(cid)
    c.update({k: v for k, v in body.model_dump().items() if v is not None})
    await store(c)
    return c


@app.get("/customers/{cid}/orders", tags=["crm"])
async def customer_orders(cid: str):
    """Historique d'achats du client."""
    return (await get_customer(cid))["orders"]


@app.post("/customers/{cid}/interactions", tags=["crm"], status_code=201)
async def add_interaction(cid: str, body: InteractionIn):
    """Note de suivi : appel, e-mail, SMS, visite, réclamation."""
    c = await get_customer(cid)
    it = {**body.model_dump(), "date": now_iso()}
    c["interactions"].insert(0, it)
    await store(c)
    INTERACTIONS.labels(body.channel).inc()
    return it


@app.post("/customers/{cid}/recalls/{pressing_id}/contacted", tags=["crm"])
async def recall_done(cid: str, pressing_id: str, agent: str = "Service client"):
    """Le client a été prévenu du rappel produit (remboursement ou échange proposé)."""
    c = await get_customer(cid)
    r = next((r for r in c["recalls"] if r["pressing_id"] == pressing_id), None)
    if not r:
        raise HTTPException(404, "Aucun rappel pour ce pressage")
    r.update(status="CONTACTE", contacted_at=now_iso())
    c["interactions"].insert(0, {"channel": "APPEL", "subject": f"Rappel produit (pressage {pressing_id})",
                                 "note": "Client prévenu, remboursement ou échange proposé", "agent": agent,
                                 "date": now_iso()})
    await store(c)
    await refresh_gauges()
    return r


@app.get("/recalls", tags=["crm"])
async def recalls():
    """Clients à contacter : ils ont acheté une bouteille d'un lot bloqué ensuite pour fraude."""
    return [{"customer_id": c["id"], "name": c["name"], "phone": c["phone"], "email": c["email"], **r}
            for c in await all_customers() for r in c["recalls"] if r["status"] == "A_CONTACTER"]


@app.get("/stats", tags=["crm"])
async def stats():
    """Indicateurs du CRM : clients par segment, chiffre d'affaires, panier moyen, villes, variétés."""
    cs = await all_customers()
    await refresh_gauges(cs)
    buyers = [c for c in cs if c["orders_count"] > 0]
    orders = sum(c["orders_count"] for c in cs)
    revenue = round(sum(c["total_spent"] for c in cs), 2)
    varieties = Tally()
    for c in cs:
        for o in c["orders"]:
            for i in o["items"]:
                if i.get("variety"):
                    varieties[i["variety"]] += i.get("quantity") or 1
    return {
        "customers": len(cs), "buyers": len(buyers), "prospects": len(cs) - len(buyers),
        "by_segment": {s: sum(1 for c in cs if c["segment"] == s) for s in SEGMENTS},
        "orders": orders, "revenue": revenue, "average_basket": round(revenue / orders, 2) if orders else 0.0,
        "repeat_rate": round(100 * sum(1 for c in buyers if c["orders_count"] > 1) / len(buyers), 1) if buyers else 0.0,
        "top_cities": Tally(c["city"] for c in buyers if c["city"]).most_common(5),
        "top_varieties": varieties.most_common(5),
        "to_contact": sum(1 for c in cs if any(r["status"] == "A_CONTACTER" for r in c["recalls"])),
        "loyalty_points": sum(c["loyalty_points"] for c in cs),
    }


# ---------------- Pages web du CRM ----------------
CSS = """
:root{--olive:#556b2f;--deep:#2f3d1a;--gold:#c9a227;--bg:#f7f5ee;--card:#fff;--muted:#666;--red:#b3261e;--green:#2e7d32}
*{box-sizing:border-box}body{margin:0;font-family:system-ui,Segoe UI,Roboto,sans-serif;background:var(--bg);color:#222}
header{background:var(--deep);color:#fff;padding:14px 20px;display:flex;justify-content:space-between;align-items:center}
header h1{margin:0;font-size:20px}header a{color:#e8dca8;margin-left:14px;font-size:14px}
main{max-width:1150px;margin:0 auto;padding:16px}
.card{background:var(--card);border-radius:12px;padding:16px;margin-bottom:16px;box-shadow:0 1px 3px rgba(0,0,0,.08)}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin-bottom:16px}
.kpi{background:#fff;border-radius:12px;padding:14px;box-shadow:0 1px 3px rgba(0,0,0,.08)}
.kpi b{display:block;font-size:26px;color:var(--deep)}.kpi span{color:var(--muted);font-size:13px}
table{width:100%;border-collapse:collapse;font-size:14px}th,td{text-align:left;padding:8px;border-bottom:1px solid #eee}
.seg{display:inline-block;padding:3px 9px;border-radius:999px;font-size:12px;font-weight:600;color:#fff}
.PROSPECT{background:#8d8d8d}.NOUVEAU{background:#1565c0}.REGULIER{background:var(--olive)}.FIDELE{background:#7a3e5a}.VIP{background:var(--gold);color:#222}
.alert{color:var(--red);font-weight:600}.muted{color:var(--muted);font-size:13px}a{color:var(--olive)}
.bar{height:10px;background:var(--olive);border-radius:6px}.grid2{display:grid;grid-template-columns:1fr 1fr;gap:16px}
@media(max-width:800px){.grid2{grid-template-columns:1fr}}
"""

e = lambda x: html.escape(str(x if x is not None else ""))  # noqa: E731


def page(title: str, body: str, refresh: bool = False) -> HTMLResponse:
    meta = '<meta http-equiv="refresh" content="5">' if refresh else ""
    return HTMLResponse(f"""<!doctype html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">{meta}<title>{e(title)}</title><style>{CSS}</style></head>
<body><header><h1>🫒 OliveChain · CRM clients</h1><nav><a href="/crm">Clients</a><a href="/docs">API</a>
<small style="opacity:.7;margin-left:14px">customer {APP_VERSION}</small></nav></header><main>{body}</main></body></html>""")


def seg(s: str) -> str:
    return f"<span class='seg {e(s)}'>{e(SEGMENT_LABEL.get(s, s))}</span>"


@app.get("/crm", response_class=HTMLResponse, include_in_schema=False)
async def crm_dashboard():
    s = await stats()
    cs = await list_customers()
    rc = await recalls()
    kpis = "".join(f"<div class='kpi'><b>{v}</b><span>{k}</span></div>" for k, v in [
        ("Clients", s["customers"]), ("Acheteurs", s["buyers"]), ("Commandes", s["orders"]),
        ("Chiffre d'affaires", f"{s['revenue']:.2f} DT"), ("Panier moyen", f"{s['average_basket']:.2f} DT"),
        ("Taux de réachat", f"{s['repeat_rate']} %"), ("À contacter", s["to_contact"])])
    top = max(s["by_segment"].values()) or 1
    segs = "".join(f"<tr><td>{seg(k)}</td><td style='width:60%'><div class='bar' style='width:{100 * v / top:.0f}%'></div></td>"
                   f"<td>{v}</td></tr>" for k, v in s["by_segment"].items())
    cities = "".join(f"<tr><td>{e(c)}</td><td>{n} client(s)</td></tr>" for c, n in s["top_cities"]) \
        or "<tr><td class='muted'>Pas encore de commande</td></tr>"
    rows = "".join(
        f"<tr><td><a href='/crm/clients/{e(c['id'])}'><b>{e(c['name'])}</b></a><div class='muted'>{e(c['email'])}</div></td>"
        f"<td>{e(c['city'])}</td><td>{seg(c['segment'])}</td><td>{c['orders_count']}</td><td>{c['total_spent']:.2f} DT</td>"
        f"<td>{c['loyalty_points']}</td><td>{e(c['favorite_variety'] or '')}</td>"
        f"<td>{'<span class=alert>⚠ à contacter</span>' if c['to_contact'] else ''}</td></tr>" for c in cs
    ) or "<tr><td colspan=8 class='muted'>Aucun client : passez une commande sur la boutique.</td></tr>"
    rec = "".join(
        f"<tr><td><a href='/crm/clients/{e(r['customer_id'])}'>{e(r['name'])}</a></td><td>{e(r['phone'])}</td>"
        f"<td>{r['bottles']} bouteille(s), pressage {e(r['pressing_id'])}</td><td class='alert'>{e(r['reason'])}</td></tr>"
        for r in rc)
    rec_card = f"<div class='card'><h2>🚨 Rappel produit : clients à prévenir</h2><table><tr><th>Client</th><th>Téléphone</th>" \
               f"<th>Achat concerné</th><th>Motif</th></tr>{rec}</table></div>" if rc else ""
    body = f"""<div class="kpis">{kpis}</div>{rec_card}
<div class="grid2"><div class="card"><h2>Segments</h2><table>{segs}</table>
<p class="muted">Nouveau : 1 commande · Régulier : 2 commandes ou 150 DT · Fidèle : 4 commandes ou 400 DT · VIP : 1000 DT</p></div>
<div class="card"><h2>Villes</h2><table>{cities}</table></div></div>
<div class="card"><h2>Clients</h2><table><tr><th>Client</th><th>Ville</th><th>Segment</th><th>Commandes</th><th>Total</th>
<th>Points</th><th>Variété préférée</th><th></th></tr>{rows}</table></div>
<p class="muted">Page rafraîchie toutes les 5 s. Les fiches sont construites à partir des événements OrderPlaced (Dapr Pub/Sub).</p>"""
    return page("OliveChain - CRM clients", body, refresh=True)


@app.get("/crm/clients/{cid}", response_class=HTMLResponse, include_in_schema=False)
async def crm_customer(cid: str):
    c = await load(cid)
    if not c:
        return page("Client introuvable", "<div class='card'>Client introuvable. <a href='/crm'>Retour</a></div>")
    def order_row(o: dict) -> str:
        products = "<br>".join(f"{i.get('quantity')} × {e(i.get('name'))}" for i in o["items"])
        links = " ".join(f"<a href='/scan/{e(i.get('batch_id'))}'>traçabilité</a>" for i in o["items"])
        return (f"<tr><td><b>{e(o['order_number'])}</b><div class='muted'>{e(o['date'])}</div></td>"
                f"<td>{products}</td><td>{o['total']:.2f} DT</td><td>+{o['points']}</td><td>{links}</td></tr>")

    orders = "".join(order_row(o) for o in c["orders"]) or "<tr><td class='muted'>Aucune commande (prospect)</td></tr>"
    inter = "".join(f"<tr><td>{e(i['channel'])}</td><td><b>{e(i['subject'])}</b><div class='muted'>{e(i['note'])}</div></td>"
                    f"<td class='muted'>{e(i['agent'])}<br>{e(i['date'])}</td></tr>" for i in c["interactions"]) \
        or "<tr><td class='muted'>Aucune interaction</td></tr>"
    rec = "".join(f"<tr><td class='{'alert' if r['status'] == 'A_CONTACTER' else 'muted'}'>{e(r['status'].replace('_', ' '))}</td>"
                  f"<td>{r['bottles']} bouteille(s), pressage {e(r['pressing_id'])}</td><td>{e(r['reason'])}</td></tr>"
                  for r in c["recalls"])
    body = f"""<div class="card"><h2>{e(c['name'])} {seg(c['segment'])}</h2>
<p>{e(c['email'])} · {e(c['phone'])} · {e(c['city'])} · source : {e(c['source'])}</p>
<div class="kpis"><div class="kpi"><b>{c['orders_count']}</b><span>Commandes</span></div>
<div class="kpi"><b>{c['total_spent']:.2f} DT</b><span>Total dépensé</span></div>
<div class="kpi"><b>{c['loyalty_points']}</b><span>Points de fidélité</span></div>
<div class="kpi"><b>{e(c['favorite_variety'] or '-')}</b><span>Variété préférée</span></div></div>
<p class="muted">Client depuis {e(c['first_order_at'] or c['created_at'])} · dernière commande {e(c['last_order_at'] or '-')}</p>
{f"<p>Notes : {e(c['notes'])}</p>" if c['notes'] else ""}</div>
{f"<div class='card'><h2>🚨 Rappels produit</h2><table>{rec}</table></div>" if rec else ""}
<div class="card"><h2>Historique d'achats</h2><table><tr><th>Commande</th><th>Produits</th><th>Total</th><th>Points</th><th></th></tr>{orders}</table></div>
<div class="card"><h2>Interactions</h2><table>{inter}</table></div>
<p class="muted"><a href="/crm">← Tous les clients</a> · <a href="/customers/{e(c['id'])}">JSON</a></p>"""
    return page(f"Client {c['name']}", body)
