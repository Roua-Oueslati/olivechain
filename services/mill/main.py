"""
Mill Service : le moulin presse les olives d'une récolte et déclare le volume d'huile.
Appelle  : harvest (Service Invocation) pour vérifier que la récolte existe
Publie   : OilPressed (topic "oil")
S'abonne : fraud  -> marque le pressage comme SUSPECT
"""
from datetime import date

from fastapi import HTTPException
from prometheus_client import Counter
from pydantic import BaseModel, Field

from olive_common import EVENTS_RECEIVED, create_app, dapr, event_data, new_id, now_iso, subscription

app = create_app("mill", "OliveChain - Mill", "Transformation des olives en huile au moulin.")

OIL_LITERS = Counter("olivechain_oil_pressed_liters_total", "Litres d'huile déclarés par les moulins", ["mill"])


class PressingIn(BaseModel):
    harvest_id: str = Field(..., examples=["HRV-1A2B3C4D"])
    mill_name: str = Field(..., examples=["Huilerie Zitouna Sfax"])
    oil_liters: float = Field(..., gt=0, examples=[100])
    extraction_method: str = Field("2 phases", examples=["2 phases", "3 phases", "traditionnel"])
    pressing_date: date | None = None


@app.post("/pressings", status_code=201, tags=["mill"])
async def press_oil(body: PressingIn):
    # Service Invocation : le moulin ne peut presser qu'une récolte déclarée
    harvest = await dapr.invoke_json("harvest", f"harvests/{body.harvest_id}")
    if harvest is None:
        raise HTTPException(404, f"Récolte {body.harvest_id} inconnue : pressage refusé")

    pressing = body.model_dump(mode="json")
    pressing.update(
        pressing_id=new_id("PRS"),
        pressing_date=pressing["pressing_date"] or date.today().isoformat(),
        region=harvest["region"],
        status="OK",
        recorded_at=now_iso(),
    )
    await dapr.save(f"pressing:{pressing['pressing_id']}", pressing)
    await dapr.add_to_index("pressings", pressing["pressing_id"])
    await dapr.publish("oil", "OilPressed", pressing)
    OIL_LITERS.labels(body.mill_name).inc(body.oil_liters)
    return pressing


@app.get("/pressings", tags=["mill"])
async def list_pressings():
    return await dapr.list_index("pressings", "pressing")


@app.get("/pressings/{pressing_id}", tags=["mill"])
async def get_pressing(pressing_id: str):
    pressing = await dapr.get(f"pressing:{pressing_id}")
    if not pressing:
        raise HTTPException(404, "Pressage inconnu")
    return pressing


# ---------------- Abonnements Dapr ----------------
@app.get("/dapr/subscribe", include_in_schema=False)
def subscribe():
    return [subscription("fraud", "/events/fraud")]


@app.post("/events/fraud", include_in_schema=False)
async def on_fraud(envelope: dict):
    evt = event_data(envelope)
    EVENTS_RECEIVED.labels("fraud", evt.get("event_type", "?")).inc()
    pid = evt.get("pressing_id")
    pressing = await dapr.get(f"pressing:{pid}") if pid else None
    if pressing:
        pressing["status"] = "SUSPECT"
        pressing.setdefault("fraud_reasons", []).append(evt.get("reason"))
        await dapr.save(f"pressing:{pid}", pressing)
    return {"status": "SUCCESS"}
