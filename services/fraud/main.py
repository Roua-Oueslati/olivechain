"""
Fraud Service : abonné à tous les événements de la chaîne, il détecte les incohérences.

Règles :
  R1 RENDEMENT_IMPOSSIBLE : litres d'huile / kg d'olives > MAX_YIELD (0.25 L/kg par défaut).
     En Tunisie, 500 kg d'olives donnent environ 100 L d'huile (0.20 L/kg).
  R2 ORIGINE_INCONNUE     : huile pressée à partir d'une récolte jamais déclarée.
  R3 SUR_EMBOUTEILLAGE    : plus de litres mis en bouteille que de litres pressés.

Publie   : FraudSuspected (topic "fraud")  -> Batch bloque les lots, Notification alerte
S'abonne : harvest, oil, quality, batch
"""
import logging
import os

from prometheus_client import Counter, Gauge

from olive_common import (APP_VERSION, EVENTS_RECEIVED, create_app, dapr, event_data, new_id, now_iso,
                          subscription)

app = create_app("fraud", "OliveChain - Fraud", "Détection des incohérences de volumes dans la chaîne.")
log = logging.getLogger("fraud")

MAX_YIELD = float(os.getenv("MAX_YIELD", "0.25"))           # litres d'huile max par kg d'olives
BOTTLING_TOLERANCE = float(os.getenv("BOTTLING_TOLERANCE", "1.02"))  # 2 % de tolérance

FRAUD_ALERTS = Counter("olivechain_fraud_alerts_total", "Alertes de fraude levées", ["rule"])
YIELD_GAUGE = Gauge("olivechain_last_yield_l_per_kg", "Dernier rendement observé (L/kg)")


# ---------------- Logique de détection ----------------
async def raise_alert(rule: str, reason: str, pressing_id: str | None, harvest_id: str | None, **details):
    key = f"alert-key:{rule}:{pressing_id}"
    if await dapr.get(key):            # idempotence : Dapr garantit "at-least-once"
        return
    alert = {
        "alert_id": new_id("ALR"), "rule": rule, "reason": reason, "severity": "HIGH",
        "pressing_id": pressing_id, "harvest_id": harvest_id, "details": details,
        "detected_at": now_iso(), "detector_version": APP_VERSION,
    }
    await dapr.save(key, alert["alert_id"])
    await dapr.save(f"alert:{alert['alert_id']}", alert)
    await dapr.add_to_index("alerts", alert["alert_id"])
    await dapr.publish("fraud", "FraudSuspected", alert)
    FRAUD_ALERTS.labels(rule).inc()
    log.warning("FRAUDE SUSPECTÉE [%s] %s", rule, reason)


async def known_harvest(harvest_id: str) -> dict | None:
    """Copie locale de la récolte ; sinon on la demande au service Harvest (Service Invocation).
    Utile si les événements arrivent dans le désordre (ex. après un redémarrage)."""
    h = await dapr.get(f"harvest:{harvest_id}")
    if h is None:
        h = await dapr.invoke_json("harvest", f"harvests/{harvest_id}")
        if h:
            await dapr.save(f"harvest:{harvest_id}", {"harvest_id": harvest_id, "olive_kg": h["olive_kg"]})
    return h


async def known_pressing(pressing_id: str) -> dict | None:
    p = await dapr.get(f"pressing:{pressing_id}")
    if p is None:
        p = await dapr.invoke_json("mill", f"pressings/{pressing_id}")
        if p:
            await dapr.save(f"pressing:{pressing_id}", {k: p[k] for k in ("pressing_id", "harvest_id", "oil_liters")})
    return p


async def on_harvest_recorded(evt: dict):
    await dapr.save(f"harvest:{evt['harvest_id']}", {"harvest_id": evt["harvest_id"], "olive_kg": evt["olive_kg"]})


async def on_oil_pressed(evt: dict):
    pid, hid, liters = evt["pressing_id"], evt["harvest_id"], float(evt["oil_liters"])
    await dapr.save(f"pressing:{pid}", {"pressing_id": pid, "harvest_id": hid, "oil_liters": liters})

    harvest = await known_harvest(hid)
    if harvest is None:
        await raise_alert("ORIGINE_INCONNUE", f"Huile pressée à partir d'une récolte inconnue ({hid})", pid, hid)
        return

    # Plusieurs pressages peuvent provenir de la même récolte : on cumule
    per_pressing = await dapr.get(f"harvest-oil:{hid}", {})
    per_pressing[pid] = liters
    await dapr.save(f"harvest-oil:{hid}", per_pressing)
    total = sum(per_pressing.values())
    ratio = total / float(harvest["olive_kg"])
    YIELD_GAUGE.set(ratio)
    log.info("Rendement récolte %s : %.1f L / %.0f kg = %.3f L/kg (max %.2f)", hid, total,
             harvest["olive_kg"], ratio, MAX_YIELD)
    if ratio > MAX_YIELD:
        expected = round(float(harvest["olive_kg"]) * 0.20)
        await raise_alert(
            "RENDEMENT_IMPOSSIBLE",
            f"{total:.0f} L déclarés pour {harvest['olive_kg']:.0f} kg d'olives "
            f"(≈ {expected} L attendus, rendement {ratio:.2f} L/kg > {MAX_YIELD} L/kg)",
            pid, hid, declared_liters=total, olive_kg=harvest["olive_kg"], yield_l_per_kg=round(ratio, 3),
        )


async def on_quality_certified(evt: dict):
    if await known_pressing(evt["pressing_id"]) is None:
        await raise_alert("ORIGINE_INCONNUE", "Certificat émis pour un pressage inconnu",
                          evt["pressing_id"], evt.get("harvest_id"))


async def on_batch_bottled(evt: dict):
    pid = evt["pressing_id"]
    pressing = await known_pressing(pid)
    if pressing is None:
        await raise_alert("ORIGINE_INCONNUE", "Lot embouteillé à partir d'un pressage inconnu", pid, None)
        return
    per_batch = await dapr.get(f"pressing-bottled:{pid}", {})
    per_batch[evt["batch_id"]] = float(evt["total_liters"])
    await dapr.save(f"pressing-bottled:{pid}", per_batch)
    bottled = sum(per_batch.values())
    if bottled > float(pressing["oil_liters"]) * BOTTLING_TOLERANCE:
        await raise_alert(
            "SUR_EMBOUTEILLAGE",
            f"{bottled:.0f} L mis en bouteille alors que le moulin n'a pressé que {pressing['oil_liters']:.0f} L "
            "(huile coupée ou ajoutée ?)",
            pid, pressing["harvest_id"], bottled_liters=bottled, pressed_liters=pressing["oil_liters"],
        )


HANDLERS = {
    "harvest": on_harvest_recorded,
    "oil": on_oil_pressed,
    "quality": on_quality_certified,
    "batch": on_batch_bottled,
}


# ---------------- Abonnements Dapr ----------------
@app.get("/dapr/subscribe", include_in_schema=False)
def subscribe():
    return [subscription(topic, f"/events/{topic}") for topic in HANDLERS]


@app.post("/events/{topic}", include_in_schema=False)
async def on_event(topic: str, envelope: dict):
    evt = event_data(envelope)
    EVENTS_RECEIVED.labels(topic, evt.get("event_type", "?")).inc()
    handler = HANDLERS.get(topic)
    if handler:
        await handler(evt)      # une exception => HTTP 500 => Dapr réessaiera plus tard
    return {"status": "SUCCESS"}


# ---------------- API de consultation ----------------
@app.get("/alerts", tags=["fraud"])
async def list_alerts(pressing_id: str | None = None):
    alerts = await dapr.list_index("alerts", "alert")
    if pressing_id:
        alerts = [a for a in alerts if a.get("pressing_id") == pressing_id]
    return sorted(alerts, key=lambda a: a["detected_at"], reverse=True)


@app.get("/rules", tags=["fraud"])
def rules():
    return {"version": APP_VERSION, "max_yield_l_per_kg": MAX_YIELD, "bottling_tolerance": BOTTLING_TOLERANCE}
