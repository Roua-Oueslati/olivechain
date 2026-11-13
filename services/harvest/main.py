"""
Harvest Service : l'agriculteur enregistre sa récolte d'olives.
Publie : HarvestRecorded (topic "harvest")
"""
from datetime import date

from fastapi import HTTPException
from prometheus_client import Counter
from pydantic import BaseModel, Field

from olive_common import create_app, dapr, new_id, now_iso

app = create_app("harvest", "OliveChain - Harvest", "Enregistrement des récoltes d'olives par les agriculteurs.")

OLIVES_KG = Counter("olivechain_olives_harvested_kg_total", "Kilos d'olives récoltés", ["region"])


class HarvestIn(BaseModel):
    farmer: str = Field(..., examples=["Mohamed Ben Ali"])
    region: str = Field(..., examples=["Sfax"])
    orchard: str = Field(..., examples=["Verger El Hencha"])
    variety: str = Field("Chemlali", examples=["Chemlali"])
    olive_kg: float = Field(..., gt=0, le=1_000_000, examples=[500])
    harvest_date: date | None = None


@app.post("/harvests", status_code=201, tags=["harvest"])
async def record_harvest(body: HarvestIn):
    harvest = body.model_dump(mode="json")
    harvest["harvest_id"] = new_id("HRV")
    harvest["harvest_date"] = harvest["harvest_date"] or date.today().isoformat()
    harvest["recorded_at"] = now_iso()

    await dapr.save(f"harvest:{harvest['harvest_id']}", harvest)
    await dapr.add_to_index("harvests", harvest["harvest_id"])
    await dapr.publish("harvest", "HarvestRecorded", harvest)
    OLIVES_KG.labels(harvest["region"]).inc(harvest["olive_kg"])
    return harvest


@app.get("/harvests", tags=["harvest"])
async def list_harvests():
    return await dapr.list_index("harvests", "harvest")


@app.get("/harvests/{harvest_id}", tags=["harvest"])
async def get_harvest(harvest_id: str):
    harvest = await dapr.get(f"harvest:{harvest_id}")
    if not harvest:
        raise HTTPException(404, "Récolte inconnue")
    return harvest
