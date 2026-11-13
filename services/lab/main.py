"""
Lab Service : le laboratoire analyse l'huile et certifie sa catégorie.
Appelle : mill (Service Invocation) pour vérifier que le pressage existe
Publie  : QualityCertified (topic "quality")

Règles simplifiées du Conseil Oléicole International (COI) :
  extra vierge : acidité <= 0.8 %  et peroxydes <= 20 meq O2/kg
  vierge       : acidité <= 2.0 %  et peroxydes <= 20
  lampante     : sinon (impropre à la consommation en l'état)
"""
from fastapi import HTTPException
from prometheus_client import Counter
from pydantic import BaseModel, Field

from olive_common import create_app, dapr, now_iso

app = create_app("lab", "OliveChain - Lab", "Analyses qualité et certification de l'huile.")

CERTIFICATES = Counter("olivechain_quality_certificates_total", "Certificats émis par catégorie", ["grade"])


class AnalysisIn(BaseModel):
    pressing_id: str = Field(..., examples=["PRS-1A2B3C4D"])
    lab_name: str = Field("Laboratoire ONH Tunis", examples=["Laboratoire ONH Tunis"])
    acidity: float = Field(..., ge=0, le=20, description="Acidité libre en % d'acide oléique", examples=[0.3])
    peroxide: float = Field(..., ge=0, le=100, description="Indice de peroxyde (meq O2/kg)", examples=[8])


def grade_for(acidity: float, peroxide: float) -> str:
    if acidity <= 0.8 and peroxide <= 20:
        return "EXTRA_VIERGE"
    if acidity <= 2.0 and peroxide <= 20:
        return "VIERGE"
    return "LAMPANTE"


@app.post("/analyses", status_code=201, tags=["lab"])
async def certify(body: AnalysisIn):
    pressing = await dapr.invoke_json("mill", f"pressings/{body.pressing_id}")
    if pressing is None:
        raise HTTPException(404, f"Pressage {body.pressing_id} inconnu")

    analysis = body.model_dump()
    analysis.update(
        grade=grade_for(body.acidity, body.peroxide),
        harvest_id=pressing["harvest_id"],
        certified_at=now_iso(),
    )
    await dapr.save(f"analysis:{body.pressing_id}", analysis)
    await dapr.add_to_index("analyses", body.pressing_id)
    await dapr.publish("quality", "QualityCertified", analysis)
    CERTIFICATES.labels(analysis["grade"]).inc()
    return analysis


@app.get("/analyses", tags=["lab"])
async def list_analyses():
    return await dapr.list_index("analyses", "analysis")


@app.get("/analyses/{pressing_id}", tags=["lab"])
async def get_analysis(pressing_id: str):
    analysis = await dapr.get(f"analysis:{pressing_id}")
    if not analysis:
        raise HTTPException(404, "Aucune analyse pour ce pressage")
    return analysis
