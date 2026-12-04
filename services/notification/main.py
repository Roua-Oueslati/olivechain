"""
Notification Service : prévient les acteurs de la chaîne à chaque événement.
(Dans ce projet, les notifications sont journalisées et consultables via l'API ;
on pourrait brancher un envoi SMS / e-mail à cet endroit.)
S'abonne : harvest, oil, quality, batch, shipment, fraud, order, customer (CRM)
"""
import logging

from prometheus_client import Counter

from olive_common import EVENTS_RECEIVED, create_app, dapr, event_data, now_iso, subscription

app = create_app("notification", "OliveChain - Notification", "Alertes et notifications aux acteurs.")
log = logging.getLogger("notification")
SENT = Counter("olivechain_notifications_total", "Notifications envoyées", ["level"])
MAX_FEED = 200

TOPICS = ["harvest", "oil", "quality", "batch", "shipment", "fraud", "order", "customer"]


def render(evt: dict) -> tuple[str, str, str]:
    """Retourne (niveau, destinataires, message)."""
    t = evt.get("event_type")
    if t == "HarvestRecorded":
        return "INFO", "Coopérative", f"{evt['farmer']} a récolté {evt['olive_kg']:.0f} kg de {evt['variety']} à {evt['region']}"
    if t == "OilPressed":
        return "INFO", "Laboratoire", f"{evt['mill_name']} a produit {evt['oil_liters']:.0f} L (pressage {evt['pressing_id']}) : analyse à prévoir"
    if t == "QualityCertified":
        return "INFO", "Embouteilleur", f"Pressage {evt['pressing_id']} certifié {evt['grade'].replace('_', ' ')} (acidité {evt['acidity']} %)"
    if t == "BatchBottled":
        return "INFO", "Exportateur", f"Lot {evt['batch_id']} prêt : {evt['bottles']} bouteilles ({evt['total_liters']} L)"
    if t == "ShipmentSent":
        return "INFO", "Douane, Importateur", f"Lot {evt['batch_id']} expédié vers {evt['destination']} par {evt['exporter']}"
    if t == "FraudSuspected":
        return "CRITICAL", "ONH, Moulin, Embouteilleur", f"FRAUDE SUSPECTÉE ({evt['rule']}) : {evt['reason']}. Lots du pressage {evt['pressing_id']} bloqués."
    if t == "OrderPlaced":
        return "INFO", "Préparation, Client", f"Commande {evt['order_number']} de {evt['customer_name']} ({evt['city']}) : {sum(i['quantity'] for i in evt['items'])} bouteille(s), {evt['total']:.2f} DT"
    if t == "CustomerCreated":
        return "INFO", "Service client", f"Nouveau client dans le CRM : {evt['customer_name']} ({evt.get('city') or 'ville inconnue'})"
    if t == "CustomerSegmentChanged":
        return "INFO", "Service client, Marketing", f"{evt['customer_name']} devient {evt['new_segment'].replace('_', ' ').lower()} ({evt['orders_count']} commande(s), {evt['total_spent']:.2f} DT)"
    if t == "CustomerRecallRequired":
        return "CRITICAL", "Service client", f"RAPPEL PRODUIT : prévenir {evt['customer_name']} ({evt.get('phone') or 'sans téléphone'}), {evt['bottles']} bouteille(s) du pressage {evt['pressing_id']}"
    return "INFO", "Tous", f"Événement {t}"


@app.get("/dapr/subscribe", include_in_schema=False)
def subscribe():
    return [subscription(t, f"/events/{t}") for t in TOPICS]


@app.post("/events/{topic}", include_in_schema=False)
async def on_event(topic: str, envelope: dict):
    evt = event_data(envelope)
    EVENTS_RECEIVED.labels(topic, evt.get("event_type", "?")).inc()
    feed = await dapr.get("feed", [])
    if any(n.get("event_id") == evt.get("event_id") for n in feed):
        return {"status": "SUCCESS"}  # déjà notifié (livraison "at-least-once")
    level, to, message = render(evt)
    feed.insert(0, {"event_id": evt.get("event_id"), "event_type": evt.get("event_type"), "level": level,
                    "to": to, "message": message, "sent_at": now_iso()})
    await dapr.save("feed", feed[:MAX_FEED])
    SENT.labels(level).inc()
    (log.warning if level == "CRITICAL" else log.info)("[%s] -> %s : %s", level, to, message)
    return {"status": "SUCCESS"}


@app.get("/notifications", tags=["notification"])
async def notifications(limit: int = 50):
    return (await dapr.get("feed", []))[:limit]
