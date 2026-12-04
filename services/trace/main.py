"""
Trace Service : reconstruit l'historique complet d'une bouteille à partir de son lot.
Il n'a PAS de base de données : il interroge les autres services en synchrone
(Dapr Service Invocation) : batch -> mill -> harvest -> lab -> fraud.

Pages HTML :
  /               tableau de bord (lots, alertes, notifications)
  /scan/{batch}   page affichée quand le consommateur scanne le QR code
"""
import asyncio
import html
import os

from fastapi import HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from olive_common import APP_VERSION, create_app, dapr

app = create_app("trace", "OliveChain - Trace", "Traçabilité d'une bouteille, de l'arbre à la bouteille.")


@app.get("/trace/{batch_id}", tags=["trace"])
async def trace(batch_id: str):
    batch = await dapr.invoke_json("batch", f"batches/{batch_id}")
    if batch is None:
        raise HTTPException(404, "Lot inconnu : ce QR code n'a pas été émis par OliveChain")
    pid = batch["pressing_id"]
    # Appels en parallèle vers les services indépendants
    pressing, analysis, alerts = await asyncio.gather(
        dapr.invoke_json("mill", f"pressings/{pid}"),
        dapr.invoke_json("lab", f"analyses/{pid}"),
        dapr.invoke_json("fraud", f"alerts?pressing_id={pid}"),
    )
    harvest = await dapr.invoke_json("harvest", f"harvests/{batch['harvest_id']}")

    timeline = []
    if harvest:
        timeline.append({"step": "HarvestRecorded", "date": harvest["recorded_at"], "actor": harvest["farmer"],
                         "label": f"Récolte de {harvest['olive_kg']:.0f} kg de {harvest['variety']}",
                         "where": f"{harvest['orchard']}, {harvest['region']}"})
    if pressing:
        timeline.append({"step": "OilPressed", "date": pressing["recorded_at"], "actor": pressing["mill_name"],
                         "label": f"{pressing['oil_liters']:.0f} L d'huile ({pressing['extraction_method']})",
                         "where": pressing["region"]})
    if analysis:
        timeline.append({"step": "QualityCertified", "date": analysis["certified_at"], "actor": analysis["lab_name"],
                         "label": f"{analysis['grade'].replace('_', ' ').title()} : acidité {analysis['acidity']} %, "
                                  f"peroxydes {analysis['peroxide']}", "where": ""})
    timeline.append({"step": "BatchBottled", "date": batch["bottled_at"], "actor": batch["bottler"],
                     "label": f"{batch['bottles']} bouteilles de {batch['bottle_volume_l']} L", "where": ""})
    if batch.get("shipment"):
        s = batch["shipment"]
        timeline.append({"step": "ShipmentSent", "date": s["shipped_at"], "actor": s["exporter"],
                         "label": f"Expédié ({s['transport']})", "where": s["destination"]})

    authentic = batch["status"] != "BLOCKED" and not alerts
    return {"batch_id": batch_id, "status": batch["status"], "authentic": authentic, "grade": batch["grade"],
            "timeline": timeline, "alerts": alerts or [], "batch": batch, "harvest": harvest,
            "pressing": pressing, "analysis": analysis, "trace_version": APP_VERSION}


@app.get("/qr/{batch_id}.png", include_in_schema=False)
async def qr(batch_id: str):
    r = await dapr.invoke("batch", f"batches/{batch_id}/qr.png")
    if r.status_code != 200:
        raise HTTPException(404, "QR introuvable")
    return Response(r.content, media_type="image/png")


# ---------------- Pages HTML ----------------
CSS = """
:root{--olive:#556b2f;--gold:#c9a227;--bg:#f7f5ee;--card:#fff;--txt:#222;--muted:#666;--red:#b3261e;--green:#2e7d32}
*{box-sizing:border-box}body{margin:0;font-family:system-ui,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--txt)}
header{background:var(--olive);color:#fff;padding:14px 20px;display:flex;justify-content:space-between;align-items:center}
header h1{margin:0;font-size:20px}header small{opacity:.8}
main{max-width:1100px;margin:0 auto;padding:16px}
.card{background:var(--card);border-radius:12px;padding:16px;margin-bottom:16px;box-shadow:0 1px 3px rgba(0,0,0,.08)}
table{width:100%;border-collapse:collapse;font-size:14px}th,td{text-align:left;padding:8px;border-bottom:1px solid #eee;vertical-align:middle}
.badge{display:inline-block;padding:3px 9px;border-radius:999px;font-size:12px;font-weight:600;color:#fff}
.BOTTLED{background:var(--olive)}.SHIPPED{background:#1565c0}.BLOCKED{background:var(--red)}
.CRITICAL{color:var(--red);font-weight:600}.muted{color:var(--muted);font-size:13px}
a{color:var(--olive)}img.qr{width:64px;height:64px}
.verdict{padding:18px;border-radius:12px;color:#fff;font-size:20px;font-weight:700;text-align:center}
.ok{background:var(--green)}.ko{background:var(--red)}
.tl{list-style:none;padding:0;margin:0;border-left:3px solid var(--gold);margin-left:8px}
.tl li{position:relative;padding:0 0 18px 20px}.tl li:before{content:"";position:absolute;left:-9px;top:3px;width:15px;height:15px;border-radius:50%;background:var(--olive)}
.v2{background:var(--gold);color:#222;padding:2px 8px;border-radius:6px;font-size:12px}
"""


def page(title: str, body: str, refresh: bool = False) -> HTMLResponse:
    meta = '<meta http-equiv="refresh" content="5">' if refresh else ""
    v = f'<span class="v2">Trace {APP_VERSION}</span>' if APP_VERSION != "v1" else f"<small>Trace {APP_VERSION}</small>"
    return HTMLResponse(f"""<!doctype html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">{meta}<title>{title}</title><style>{CSS}</style></head>
<body><header><h1>🫒 OliveChain</h1>{v}</header><main>{body}</main></body></html>""")


e = lambda x: html.escape(str(x if x is not None else ""))  # noqa: E731


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
async def dashboard():
    batches, alerts, notes, crm = await asyncio.gather(
        dapr.invoke_json("batch", "batches"), dapr.invoke_json("fraud", "alerts"),
        dapr.invoke_json("notification", "notifications?limit=15"), dapr.invoke_json("customer", "stats"),
        return_exceptions=True)
    crm = crm if isinstance(crm, dict) else None
    batches = batches if isinstance(batches, list) else []
    alerts = alerts if isinstance(alerts, list) else []
    notes = notes if isinstance(notes, list) else []

    rows = "".join(
        f"<tr><td><img class='qr' src='/qr/{e(b['batch_id'])}.png' alt='QR'></td>"
        f"<td><a href='/scan/{e(b['batch_id'])}'><b>{e(b['batch_id'])}</b></a><div class='muted'>{e(b['bottler'])}</div></td>"
        f"<td>{e(b['grade']).replace('_', ' ')}</td><td>{e(b['bottles'])} × {e(b['bottle_volume_l'])} L</td>"
        f"<td><span class='badge {e(b['status'])}'>{e(b['status'])}</span></td></tr>" for b in batches
    ) or "<tr><td colspan=5 class='muted'>Aucun lot pour l'instant. Lancez scripts/demo.sh</td></tr>"
    alert_rows = "".join(
        f"<tr><td class='CRITICAL'>{e(a['rule'])}</td><td>{e(a['reason'])}</td><td class='muted'>{e(a['pressing_id'])}</td>"
        f"<td class='muted'>{e(a['detected_at'])}</td></tr>" for a in alerts
    ) or "<tr><td colspan=4 class='muted'>Aucune fraude détectée</td></tr>"
    note_rows = "".join(
        f"<tr><td class='{e(n['level'])}'>{e(n['level'])}</td><td>{e(n['message'])}</td><td class='muted'>{e(n['to'])}</td></tr>"
        for n in notes)
    if crm:
        to_contact = f" · <span class='CRITICAL'>{crm['to_contact']} client(s) à contacter</span>" if crm["to_contact"] else ""
        names = {"PROSPECT": "Prospects", "NOUVEAU": "Nouveaux", "REGULIER": "Réguliers", "FIDELE": "Fidèles", "VIP": "VIP"}
        segs = " · ".join(f"{names.get(k, k)} {v}" for k, v in crm["by_segment"].items() if v)
        crm_card = (f"<div class='card'><h2>👥 Clients (CRM)</h2><p><b>{crm['customers']}</b> clients · "
                    f"<b>{crm['orders']}</b> commandes · <b>{crm['revenue']:.2f} DT</b> · panier moyen "
                    f"<b>{crm['average_basket']:.2f} DT</b>"
                    f"{to_contact}</p>"
                    f"<p class='muted'>{e(segs) or 'Aucun client pour l’instant'}</p><a href='/crm'>Ouvrir le CRM clients →</a></div>")
    else:
        crm_card = "<div class='card'><h2>👥 Clients (CRM)</h2><p class='muted'>Service Customer indisponible</p></div>"
    body = f"""{crm_card}
<div class="card"><h2>Lots de bouteilles</h2><table><tr><th>QR</th><th>Lot</th><th>Catégorie</th><th>Volume</th><th>Statut</th></tr>{rows}</table></div>
<div class="card"><h2>🚨 Alertes de fraude</h2><table><tr><th>Règle</th><th>Motif</th><th>Pressage</th><th>Date</th></tr>{alert_rows}</table></div>
<div class="card"><h2>Notifications</h2><table>{note_rows}</table></div>
<p class="muted">Page rafraîchie toutes les 5 s. API : <a href="/docs">/docs</a></p>"""
    return page("OliveChain - Tableau de bord", body, refresh=True)


@app.get("/scan/{batch_id}", response_class=HTMLResponse, include_in_schema=False)
async def scan(batch_id: str):
    try:
        t = await trace(batch_id)
    except HTTPException as ex:
        return page("Lot inconnu", f"<div class='verdict ko'>⚠️ {e(ex.detail)}</div>")

    if t["authentic"]:
        verdict = f"<div class='verdict ok'>✅ Huile tunisienne authentique<br><small>{e(t['grade']).replace('_', ' ')}</small></div>"
    else:
        reasons = "".join(f"<li>{e(a['reason'])}</li>" for a in t["alerts"]) or f"<li>{e(t['batch'].get('blocked_reason'))}</li>"
        verdict = f"<div class='verdict ko'>⛔ Lot bloqué : suspicion de fraude</div><div class='card'><ul>{reasons}</ul></div>"

    steps = "".join(
        f"<li><b>{e(s['label'])}</b><div>{e(s['actor'])} {('· ' + e(s['where'])) if s['where'] else ''}</div>"
        f"<div class='muted'>{e(s['date'])} · {e(s['step'])}</div></li>" for s in t["timeline"])

    extra = ""
    if APP_VERSION != "v1":   # Nouvelle fonctionnalité déployée en canary avec Istio
        h, p = t["harvest"] or {}, t["pressing"] or {}
        if h and p:
            ratio = p["oil_liters"] / h["olive_kg"]
            extra = (f"<div class='card'><h3>Nouveau : indicateurs</h3><p>Rendement du moulin : <b>{ratio:.2f} L/kg</b> "
                     f"(normal : 0.15 à 0.25)</p><p>Délai récolte → pressage : <b>{e(h['harvest_date'])} → "
                     f"{e(p['pressing_date'])}</b></p></div>")

    body = f"""{verdict}<div class="card"><h2>Lot {e(batch_id)}</h2>
<p class="muted">{e(t['batch']['bottles'])} bouteilles · statut {e(t['status'])}</p><ul class="tl">{steps}</ul></div>{extra}
<p class="muted"><a href="/">Tableau de bord</a> · <a href="/trace/{e(batch_id)}">JSON</a></p>"""
    return page(f"OliveChain - Lot {batch_id}", body)


CRM_PUBLIC_URL = os.getenv("CRM_PUBLIC_URL", "http://localhost:8007").rstrip("/")


@app.get("/crm", include_in_schema=False)
def crm_redirect():
    """En Docker Compose le CRM a son propre port (8007) : on y redirige.
    En Kubernetes, Istio envoie /crm directement au service Customer."""
    return RedirectResponse(f"{CRM_PUBLIC_URL}/crm")
