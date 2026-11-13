"""
Batch Service : l'embouteilleur crée des lots de bouteilles avec un QR code,
puis l'exportateur expédie le lot.
Appelle  : lab et mill (Service Invocation)
Publie   : BatchBottled (topic "batch"), ShipmentSent (topic "shipment")
S'abonne : fraud -> bloque le pressage et tous ses lots
"""
import io
import os

import qrcode
from fastapi import HTTPException
from fastapi.responses import Response
from prometheus_client import Counter
from pydantic import BaseModel, Field

from olive_common import EVENTS_RECEIVED, create_app, dapr, event_data, new_id, now_iso, subscription

app = create_app("batch", "OliveChain - Batch", "Lots de bouteilles, QR codes et expéditions.")

# URL publique de la page consommateur, encodée dans le QR code
TRACE_PUBLIC_URL = os.getenv("TRACE_PUBLIC_URL", "http://localhost:8080").rstrip("/")
BOTTLES = Counter("olivechain_bottles_total", "Bouteilles produites", ["grade"])
BLOCKED = Counter("olivechain_batches_blocked_total", "Lots bloqués suite à une suspicion de fraude")


class BatchIn(BaseModel):
    pressing_id: str = Field(..., examples=["PRS-1A2B3C4D"])
    bottler: str = Field(..., examples=["Embouteillage Carthage Oil"])
    bottles: int = Field(..., gt=0, le=1_000_000, examples=[100])
    bottle_volume_l: float = Field(1.0, gt=0, le=25, examples=[0.75, 1.0])


class ShipmentIn(BaseModel):
    exporter: str = Field(..., examples=["Tunisian Olive Export SA"])
    destination: str = Field(..., examples=["Montréal, Canada"])
    transport: str = Field("Maritime", examples=["Maritime", "Aérien", "Routier"])


@app.post("/batches", status_code=201, tags=["batch"])
async def create_batch(body: BatchIn):
    if await dapr.get(f"blocked:{body.pressing_id}"):
        raise HTTPException(409, "Pressage bloqué pour suspicion de fraude : embouteillage interdit")

    pressing = await dapr.invoke_json("mill", f"pressings/{body.pressing_id}")
    if pressing is None:
        raise HTTPException(404, f"Pressage {body.pressing_id} inconnu")
    analysis = await dapr.invoke_json("lab", f"analyses/{body.pressing_id}")
    if analysis is None:
        raise HTTPException(409, "Huile non analysée : le laboratoire doit d'abord la certifier")
    if analysis["grade"] == "LAMPANTE":
        raise HTTPException(409, "Huile lampante : impropre à la mise en bouteille")

    batch = body.model_dump()
    batch_id = new_id("OC")
    batch.update(
        batch_id=batch_id,
        harvest_id=pressing["harvest_id"],
        grade=analysis["grade"],
        total_liters=round(body.bottles * body.bottle_volume_l, 2),
        status="BOTTLED",
        qr_url=f"{TRACE_PUBLIC_URL}/scan/{batch_id}",
        bottled_at=now_iso(),
    )
    await dapr.save(f"batch:{batch_id}", batch)
    await dapr.add_to_index("batches", batch_id)
    await dapr.add_to_index(f"pressing-batches:{body.pressing_id}", batch_id)
    await dapr.publish("batch", "BatchBottled", batch)
    BOTTLES.labels(batch["grade"]).inc(body.bottles)
    return await apply_block(batch)


@app.get("/batches", tags=["batch"])
async def list_batches():
    batches = [await apply_block(b) for b in await dapr.list_index("batches", "batch")]
    return sorted(batches, key=lambda b: b["bottled_at"], reverse=True)


async def apply_block(batch: dict) -> dict:
    """Les événements sont asynchrones : un lot a pu être créé juste avant l'arrivée
    de FraudSuspected. On revérifie donc le blocage du pressage à chaque lecture."""
    # L'adresse du QR code suit toujours TRACE_PUBLIC_URL actuelle : si on change l'IP du PC
    # (scan au téléphone), les QR codes des lots déjà créés sont corrigés aussi.
    batch["qr_url"] = f"{TRACE_PUBLIC_URL}/scan/{batch['batch_id']}"
    if batch["status"] != "BLOCKED":
        blocked = await dapr.get(f"blocked:{batch['pressing_id']}")
        if blocked:
            batch["status"] = "BLOCKED"
            batch["blocked_reason"] = blocked.get("reason")
            await dapr.save(f"batch:{batch['batch_id']}", batch)
            BLOCKED.inc()
    return batch


@app.get("/batches/{batch_id}", tags=["batch"])
async def get_batch(batch_id: str):
    batch = await dapr.get(f"batch:{batch_id}")
    if not batch:
        raise HTTPException(404, "Lot inconnu")
    return await apply_block(batch)


@app.get("/batches/{batch_id}/qr.png", tags=["batch"], response_class=Response)
async def batch_qr(batch_id: str):
    batch = await get_batch(batch_id)
    img = qrcode.make(batch["qr_url"], box_size=8, border=2)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return Response(buf.getvalue(), media_type="image/png")


@app.post("/batches/{batch_id}/ship", tags=["batch"])
async def ship_batch(batch_id: str, body: ShipmentIn):
    batch = await get_batch(batch_id)
    if batch["status"] == "BOTTLED":
        # Contrôle synchrone final avant l'export (Service Invocation vers Fraud) :
        # on ne dépend pas seulement de l'arrivée asynchrone de FraudSuspected.
        alerts = await dapr.invoke_json("fraud", f"alerts?pressing_id={batch['pressing_id']}") or []
        if alerts:
            await dapr.save(f"blocked:{batch['pressing_id']}", {"reason": alerts[0]["reason"], "at": now_iso()})
            batch = await apply_block(batch)
    if batch["status"] == "BLOCKED":
        raise HTTPException(409, "Lot bloqué pour suspicion de fraude : expédition interdite")
    if batch["status"] == "SHIPPED":
        raise HTTPException(409, "Lot déjà expédié")
    batch["shipment"] = {**body.model_dump(), "shipped_at": now_iso()}
    batch["status"] = "SHIPPED"
    await dapr.save(f"batch:{batch_id}", batch)
    await dapr.publish("shipment", "ShipmentSent", {"batch_id": batch_id, "pressing_id": batch["pressing_id"],
                                                    **batch["shipment"]})
    return batch


# ---------------- Abonnements Dapr ----------------
@app.get("/dapr/subscribe", include_in_schema=False)
def subscribe():
    return [subscription("fraud", "/events/fraud")]


@app.post("/events/fraud", include_in_schema=False)
async def on_fraud(envelope: dict):
    """FraudSuspected : on bloque le pressage et tous les lots qui en sont issus."""
    evt = event_data(envelope)
    EVENTS_RECEIVED.labels("fraud", evt.get("event_type", "?")).inc()
    pid = evt.get("pressing_id")
    if not pid:
        return {"status": "SUCCESS"}
    await dapr.save(f"blocked:{pid}", {"reason": evt.get("reason"), "at": now_iso()})
    for batch in await dapr.list_index(f"pressing-batches:{pid}", "batch"):
        if batch["status"] != "BLOCKED":
            batch["status"] = "BLOCKED"
            batch["blocked_reason"] = evt.get("reason")
            await dapr.save(f"batch:{batch['batch_id']}", batch)
            BLOCKED.inc()
    return {"status": "SUCCESS"}
