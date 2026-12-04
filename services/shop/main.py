"""
Shop Service : la boutique en ligne d'OliveChain.

- Base de données PROPRE au service : PostgreSQL (produits, stock, commandes).
  C'est le principe « une base par microservice » : aucun autre service n'y accède.
- S'abonne (Dapr Pub/Sub) :
    batch -> BatchBottled  : chaque nouveau lot devient automatiquement un produit en vente
    fraud -> FraudSuspected : les produits issus du pressage suspect sont RETIRÉS de la vente
    shipment -> ShipmentSent : un lot parti entièrement à l'export n'est plus vendu en ligne
- Appelle (Dapr Service Invocation) : harvest (origine du lot), batch (QR code), trace (historique), fraud (contrôle avant paiement)
- Publie : OrderPlaced (topic "order"), lu par Notification et par le CRM (service Customer)
- Appelle aussi customer (CRM) pour afficher l'espace fidélité du client
- Sert le site web de vente sur /boutique
"""
import asyncio
import logging
import os
import random
import string
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import quote

import asyncpg
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from prometheus_client import Counter, Gauge
from pydantic import BaseModel, EmailStr, Field

from olive_common import EVENTS_RECEIVED, create_app, dapr, event_data, subscription

log = logging.getLogger("shop")
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://olive:olive@postgres:5432/shop")
STATIC = Path(__file__).parent / "static"

ORDERS = Counter("olivechain_orders_total", "Commandes passées sur la boutique")
REVENUE = Counter("olivechain_revenue_dt_total", "Chiffre d'affaires (dinars tunisiens)")
WITHDRAWN = Counter("olivechain_products_withdrawn_total", "Produits retirés de la vente pour fraude")
ON_SALE = Gauge("olivechain_products_on_sale", "Produits actuellement en vente")
RETIRED = Gauge("olivechain_products_retired", "Produits retirés de la vente (lu dans PostgreSQL)")

# Prix au litre selon la catégorie certifiée par le laboratoire (en dinars tunisiens)
PRICE_PER_L = {"EXTRA_VIERGE": 28.0, "VIERGE": 19.0}
GRADE_LABEL = {"EXTRA_VIERGE": "Extra vierge", "VIERGE": "Vierge"}
VARIETY_NOTES = {
    "chemlali": "Fruité doux et rond, notes d'amande fraîche et de pomme. La variété emblématique du Sahel tunisien.",
    "chetoui": "Fruité vert intense, notes d'herbe coupée et d'artichaut, belle ardence en fin de bouche. Variété du Nord.",
    "zarrazi": "Fruité mûr et généreux, notes de fruits secs. Typique des oasis du Sud tunisien.",
    "oueslati": "Équilibré et élégant, notes de tomate verte et d'amande, légère amertume. Région de Kairouan.",
    "zalmati": "Doux et parfumé, notes de fruits blancs. Variété ancestrale de Zarzis.",
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS products (
    id            SERIAL PRIMARY KEY,
    sku           TEXT UNIQUE NOT NULL,
    batch_id      TEXT UNIQUE NOT NULL,
    pressing_id   TEXT NOT NULL,
    name          TEXT NOT NULL,
    variety       TEXT NOT NULL,
    region        TEXT NOT NULL,
    orchard       TEXT,
    farmer        TEXT,
    grade         TEXT NOT NULL,
    acidity       NUMERIC(4,2),
    volume_l      NUMERIC(5,2) NOT NULL,
    price         NUMERIC(8,2) NOT NULL,
    stock         INTEGER NOT NULL CHECK (stock >= 0),
    status        TEXT NOT NULL DEFAULT 'EN_VENTE',   -- EN_VENTE | RETIRE
    blocked_reason TEXT,
    description   TEXT,
    harvest_date  TEXT,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_products_pressing ON products(pressing_id);
CREATE TABLE IF NOT EXISTS orders (
    id            SERIAL PRIMARY KEY,
    order_number  TEXT UNIQUE NOT NULL,
    customer_name TEXT NOT NULL,
    email         TEXT NOT NULL,
    phone         TEXT NOT NULL,
    address       TEXT NOT NULL,
    city          TEXT NOT NULL,
    total         NUMERIC(10,2) NOT NULL,
    status        TEXT NOT NULL DEFAULT 'CONFIRMEE',
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS order_items (
    id          SERIAL PRIMARY KEY,
    order_id    INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    product_id  INTEGER NOT NULL REFERENCES products(id),
    quantity    INTEGER NOT NULL CHECK (quantity > 0),
    unit_price  NUMERIC(8,2) NOT NULL
);
"""

pool: asyncpg.Pool | None = None


async def connect_db() -> asyncpg.Pool:
    """Connexion à PostgreSQL avec quelques essais (la base peut démarrer après le service)."""
    for attempt in range(30):
        try:
            p = await asyncpg.create_pool(DATABASE_URL, min_size=1, max_size=10)
            async with p.acquire() as con:
                await con.execute(SCHEMA)
            log.info("Connecté à PostgreSQL, schéma prêt")
            return p
        except Exception as e:  # noqa: BLE001
            log.warning("PostgreSQL pas encore prêt (%s), nouvel essai...", e)
            await asyncio.sleep(2)
    raise RuntimeError("Impossible de joindre PostgreSQL")


@asynccontextmanager
async def lifespan(_app):
    global pool
    pool = await connect_db()
    await refresh_gauge()
    asyncio.create_task(sync_catalog_later())
    yield
    await pool.close()


app = create_app("shop", "OliveChain - Shop", "Boutique en ligne : catalogue, stock, panier et commandes (PostgreSQL).")
app.router.lifespan_context = lifespan
api = APIRouter(prefix="/boutique/api", tags=["shop"])


def row(r) -> dict:
    d = dict(r)
    for k in ("price", "volume_l", "acidity", "total", "unit_price"):
        if d.get(k) is not None:
            d[k] = float(d[k])
    if d.get("created_at"):
        d["created_at"] = d["created_at"].isoformat()
    img = STATIC / "img" / "products" / f"{d.get('variety', '').lower()}.jpg"
    if "variety" in d:
        d["image_url"] = f"/boutique/static/img/products/{img.name}" if img.exists() else None
    return d


async def refresh_gauge():
    ON_SALE.set(await pool.fetchval("SELECT count(*) FROM products WHERE status='EN_VENTE' AND stock>0"))
    RETIRED.set(await pool.fetchval("SELECT count(*) FROM products WHERE status='RETIRE'"))


# ---------------- Création des produits à partir des lots ----------------
async def import_batch(batch: dict) -> bool:
    """Transforme un lot embouteillé en produit vendable. Idempotent (batch_id unique)."""
    if await pool.fetchval("SELECT 1 FROM products WHERE batch_id=$1", batch["batch_id"]):
        return False
    harvest = await dapr.invoke_json("harvest", f"harvests/{batch['harvest_id']}") or {}
    analysis = await dapr.invoke_json("lab", f"analyses/{batch['pressing_id']}") or {}
    grade = batch.get("grade", "EXTRA_VIERGE")
    vol = float(batch.get("bottle_volume_l", 1.0))
    price = round(round(PRICE_PER_L.get(grade, 15.0) * vol + (2.5 if vol < 1 else 0), 1) - 0.1, 2)
    variety = harvest.get("variety", "Chemlali")
    region = harvest.get("region", "Tunisie")
    status = "RETIRE" if batch.get("status") == "BLOCKED" else "EN_VENTE"
    vol_label = f"{int(vol * 100)} cl" if vol < 1 else f"{vol:g} L"
    await pool.execute(
        """INSERT INTO products (sku, batch_id, pressing_id, name, variety, region, orchard, farmer, grade,
             acidity, volume_l, price, stock, status, blocked_reason, description, harvest_date)
           VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,$17)
           ON CONFLICT (batch_id) DO NOTHING""",
        f"{variety[:3].upper()}-{batch['batch_id'][3:]}", batch["batch_id"], batch["pressing_id"],
        f"{variety} {GRADE_LABEL.get(grade, grade)} · {vol_label}", variety, region,
        harvest.get("orchard"), harvest.get("farmer"), grade, analysis.get("acidity"), vol, price,
        int(batch["bottles"]), status, batch.get("blocked_reason"),
        VARIETY_NOTES.get(variety.lower(), "Huile d'olive tunisienne de première pression à froid."),
        harvest.get("harvest_date"),
    )
    log.info("Nouveau produit en vente : lot %s (%s, %s)", batch["batch_id"], variety, region)
    await refresh_gauge()
    return True


async def sync_catalog() -> int:
    """Importe tous les lots existants (utile au premier démarrage de la boutique)."""
    batches = await dapr.invoke_json("batch", "batches") or []
    n = 0
    for b in batches:
        if b.get("status") != "SHIPPED":   # un lot déjà expédié à l'export n'est pas vendu en ligne
            n += await import_batch(b)
    return n


async def sync_catalog_later():
    for _ in range(10):
        await asyncio.sleep(5)
        try:
            n = await sync_catalog()
            log.info("Synchronisation du catalogue : %d produit(s) importé(s)", n)
            return
        except Exception as e:  # noqa: BLE001
            log.info("Catalogue pas encore synchronisé (%s)", e)


# ---------------- API du catalogue ----------------
@api.get("/products")
async def list_products(region: str | None = None, variety: str | None = None):
    q = "SELECT * FROM products WHERE status<>'EXPORTE' AND ($1::text IS NULL OR region=$1) AND ($2::text IS NULL OR variety=$2) " \
        "ORDER BY (status='EN_VENTE' AND stock>0) DESC, created_at DESC"
    return [row(r) for r in await pool.fetch(q, region, variety)]


@api.get("/products/{sku}")
async def get_product(sku: str):
    r = await pool.fetchrow("SELECT * FROM products WHERE sku=$1", sku)
    if not r:
        raise HTTPException(404, "Produit introuvable")
    return row(r)


@api.get("/products/{sku}/trace")
async def product_trace(sku: str):
    """Historique complet de la bouteille, demandé au service Trace (Service Invocation)."""
    p = await get_product(sku)
    t = await dapr.invoke_json("trace", f"trace/{p['batch_id']}")
    if t is None:
        raise HTTPException(404, "Historique indisponible")
    return {"authentic": t["authentic"], "timeline": t["timeline"], "alerts": t["alerts"],
            "analysis": t.get("analysis"), "pressing": t.get("pressing")}


@api.get("/qr/{batch_id}.png", response_class=Response)
async def qr(batch_id: str):
    r = await dapr.invoke("batch", f"batches/{batch_id}/qr.png")
    if r.status_code != 200:
        raise HTTPException(404, "QR introuvable")
    return Response(r.content, media_type="image/png", headers={"Cache-Control": "max-age=3600"})


@api.post("/sync")
async def sync():
    """Réimporte les lots du service Batch (administration)."""
    return {"imported": await sync_catalog()}


# ---------------- Commandes ----------------
class CartItem(BaseModel):
    sku: str
    quantity: int = Field(..., gt=0, le=50)


class OrderIn(BaseModel):
    customer_name: str = Field(..., min_length=2, examples=["Asma Ben Salah"])
    email: EmailStr = Field(..., examples=["client@example.com"])
    phone: str = Field(..., min_length=8, examples=["+216 20 000 000"])
    address: str = Field(..., min_length=3, examples=["12 rue de l'Olivier"])
    city: str = Field(..., examples=["Tunis"])
    items: list[CartItem] = Field(..., min_length=1)


def order_number() -> str:
    return "CMD-" + "".join(random.choices(string.ascii_uppercase + string.digits, k=6))


@api.post("/orders", status_code=201)
async def place_order(body: OrderIn):
    # 1. Contrôle synchrone auprès de Fraud : on ne vend jamais un lot suspect,
    #    même si l'événement FraudSuspected n'est pas encore arrivé.
    skus = [i.sku for i in body.items]
    products = {r["sku"]: r for r in await pool.fetch("SELECT * FROM products WHERE sku = ANY($1)", skus)}
    for sku in skus:
        if sku not in products:
            raise HTTPException(404, f"Produit {sku} introuvable")
        alerts = await dapr.invoke_json("fraud", f"alerts?pressing_id={products[sku]['pressing_id']}") or []
        if alerts:
            await withdraw(products[sku]["pressing_id"], alerts[0]["reason"])
            raise HTTPException(409, f"{products[sku]['name']} vient d'être retiré de la vente (contrôle qualité)")

    # 2. Transaction PostgreSQL : verrou des lignes produits, contrôle et décrément du stock
    async with pool.acquire() as con:
        async with con.transaction():
            total = 0.0
            lines = []
            for item in body.items:
                p = await con.fetchrow("SELECT * FROM products WHERE sku=$1 FOR UPDATE", item.sku)
                if p["status"] != "EN_VENTE":
                    raise HTTPException(409, f"{p['name']} n'est plus en vente")
                if p["stock"] < item.quantity:
                    raise HTTPException(409, f"Stock insuffisant pour {p['name']} ({p['stock']} restant(s))")
                await con.execute("UPDATE products SET stock = stock - $1 WHERE id=$2", item.quantity, p["id"])
                total += float(p["price"]) * item.quantity
                lines.append((p, item.quantity))
            shipping = 0.0 if total >= 100 else 7.0
            total = round(total + shipping, 2)
            num = order_number()
            oid = await con.fetchval(
                """INSERT INTO orders (order_number, customer_name, email, phone, address, city, total)
                   VALUES ($1,$2,$3,$4,$5,$6,$7) RETURNING id""",
                num, body.customer_name, body.email, body.phone, body.address, body.city, total)
            for p, q in lines:
                await con.execute("INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES ($1,$2,$3,$4)",
                                  oid, p["id"], q, p["price"])

    # 3. Événement pour les autres services (Notification)
    items = [{"sku": p["sku"], "name": p["name"], "batch_id": p["batch_id"], "pressing_id": p["pressing_id"],
              "variety": p["variety"], "region": p["region"], "quantity": q, "unit_price": float(p["price"])}
             for p, q in lines]
    # L'événement porte les coordonnées du client : le CRM (service Customer) construit sa fiche avec,
    # sans jamais lire cette base PostgreSQL.
    await dapr.publish("order", "OrderPlaced", {"order_number": num, "customer_name": body.customer_name,
                                                "email": body.email, "phone": body.phone, "city": body.city,
                                                "total": total, "items": items})
    ORDERS.inc()
    REVENUE.inc(total)
    await refresh_gauge()
    return {"order_number": num, "total": total, "shipping": shipping, "items": items, "status": "CONFIRMEE",
            "loyalty_points_earned": int(total)}


@api.get("/orders")
async def list_orders(limit: int = 20):
    rows = await pool.fetch("SELECT * FROM orders ORDER BY created_at DESC LIMIT $1", limit)
    return [row(r) for r in rows]


@api.get("/orders/{number}")
async def get_order(number: str):
    o = await pool.fetchrow("SELECT * FROM orders WHERE order_number=$1", number)
    if not o:
        raise HTTPException(404, "Commande introuvable")
    items = await pool.fetch(
        """SELECT p.sku, p.name, p.batch_id, i.quantity, i.unit_price FROM order_items i
           JOIN products p ON p.id = i.product_id WHERE i.order_id=$1""", o["id"])
    return {**row(o), "items": [row(i) for i in items]}


@api.get("/fidelite")
async def loyalty(email: EmailStr):
    """Espace fidélité du client : demandé au CRM (service Customer) par Dapr Service Invocation.
    On ne renvoie au navigateur que des informations non sensibles."""
    try:
        r = await dapr.invoke("customer", f"customers/by-email?email={quote(str(email))}")
    except Exception:  # noqa: BLE001
        raise HTTPException(503, "Espace fidélité momentanément indisponible")
    if r.status_code == 404:
        raise HTTPException(404, "Aucune commande avec cet e-mail pour l'instant")
    if r.status_code >= 300:
        raise HTTPException(503, "Espace fidélité momentanément indisponible")
    c = r.json()
    return {"first_name": c["name"].split(" ")[0], "segment": c["segment"], "orders_count": c["orders_count"],
            "total_spent": c["total_spent"], "loyalty_points": c["loyalty_points"],
            "favorite_variety": c["favorite_variety"],
            "orders": [{k: o[k] for k in ("order_number", "date", "total", "points")} for o in c["orders"][:10]],
            "recall": any(x["status"] == "A_CONTACTER" for x in c.get("recalls", []))}


@api.get("/stats")
async def stats():
    return dict(await pool.fetchrow(
        """SELECT (SELECT count(*) FROM products WHERE status='EN_VENTE' AND stock>0) AS products_on_sale,
                  (SELECT count(*) FROM products WHERE status='RETIRE') AS products_withdrawn,
                  (SELECT count(*) FROM orders) AS orders,
                  (SELECT coalesce(sum(total),0)::float FROM orders) AS revenue"""))


app.include_router(api)


# ---------------- Abonnements Dapr ----------------
async def withdraw(pressing_id: str, reason: str) -> int:
    res = await pool.execute(
        "UPDATE products SET status='RETIRE', blocked_reason=$2 WHERE pressing_id=$1 AND status<>'RETIRE'",
        pressing_id, reason)
    n = int(res.split()[-1])
    if n:
        WITHDRAWN.inc(n)
        log.warning("%d produit(s) du pressage %s RETIRÉ(S) DE LA VENTE : %s", n, pressing_id, reason)
        await refresh_gauge()
    return n


@app.get("/dapr/subscribe", include_in_schema=False)
def subscribe():
    return [subscription("batch", "/events/batch"), subscription("fraud", "/events/fraud"),
            subscription("shipment", "/events/shipment")]


@app.post("/events/batch", include_in_schema=False)
async def on_batch(envelope: dict):
    evt = event_data(envelope)
    EVENTS_RECEIVED.labels("batch", evt.get("event_type", "?")).inc()
    await import_batch(evt)
    return {"status": "SUCCESS"}


@app.post("/events/fraud", include_in_schema=False)
async def on_fraud(envelope: dict):
    evt = event_data(envelope)
    EVENTS_RECEIVED.labels("fraud", evt.get("event_type", "?")).inc()
    if evt.get("pressing_id"):
        await withdraw(evt["pressing_id"], evt.get("reason", "Suspicion de fraude"))
    return {"status": "SUCCESS"}


@app.post("/events/shipment", include_in_schema=False)
async def on_shipment(envelope: dict):
    """Un lot entier expédié à l'export n'est plus disponible sur la boutique en ligne."""
    evt = event_data(envelope)
    EVENTS_RECEIVED.labels("shipment", evt.get("event_type", "?")).inc()
    if evt.get("batch_id"):
        await pool.execute("UPDATE products SET status='EXPORTE', stock=0 WHERE batch_id=$1 AND status='EN_VENTE'",
                           evt["batch_id"])
        await refresh_gauge()
    return {"status": "SUCCESS"}


# ---------------- Site web ----------------
app.mount("/boutique/static", StaticFiles(directory=STATIC), name="static")


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse("/boutique/")


@app.get("/boutique", include_in_schema=False)
@app.get("/boutique/", include_in_schema=False)
def index():
    return FileResponse(STATIC / "index.html")


TRACE_PUBLIC_URL = os.getenv("TRACE_PUBLIC_URL", "http://localhost:8080").rstrip("/")


@app.get("/scan/{batch_id}", include_in_schema=False)
def scan(batch_id: str):
    """En Docker Compose la boutique (8090) et Trace (8080) ont des ports différents :
    on redirige vers la fiche officielle. En Kubernetes, Istio envoie /scan directement à Trace."""
    return RedirectResponse(f"{TRACE_PUBLIC_URL}/scan/{batch_id}")
