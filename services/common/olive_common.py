"""
Librairie commune OliveChain.

Elle est copiée dans l'image Docker de chaque microservice. Elle regroupe :
  - le client Dapr (Pub/Sub, State Store, Service Invocation) via l'API HTTP du sidecar ;
  - la création de l'application FastAPI (santé, métriques Prometheus, logs).

Chaque service ne parle JAMAIS directement à Redis ni aux autres services :
tout passe par son sidecar Dapr sur http://localhost:3500.
"""
import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException
from prometheus_client import Counter
from prometheus_fastapi_instrumentator import Instrumentator

DAPR_HTTP_PORT = os.getenv("DAPR_HTTP_PORT", "3500")
DAPR_URL = f"http://localhost:{DAPR_HTTP_PORT}/v1.0"
PUBSUB = os.getenv("PUBSUB_NAME", "pubsub")
STATESTORE = os.getenv("STATESTORE_NAME", "statestore")
APP_VERSION = os.getenv("APP_VERSION", "v1")

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logging.getLogger("httpx").setLevel(logging.WARNING)  # évite un log par appel Dapr

# Métriques métier communes (exposées sur /metrics, lues par Prometheus)
EVENTS_PUBLISHED = Counter(
    "olivechain_events_published_total", "Événements publiés sur le bus Dapr", ["topic", "event_type"]
)
EVENTS_RECEIVED = Counter(
    "olivechain_events_received_total", "Événements reçus depuis le bus Dapr", ["topic", "event_type"]
)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8].upper()}"


class DaprClient:
    """Petit client pour l'API HTTP du sidecar Dapr."""

    def __init__(self) -> None:
        self.log = logging.getLogger("dapr")
        self._client: httpx.AsyncClient | None = None

    @property
    def client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=10.0)
        return self._client

    # ---------- Pub/Sub ----------
    async def publish(self, topic: str, event_type: str, data: dict) -> dict:
        """Publie un événement métier. Dapr l'enveloppe dans un CloudEvent."""
        event = {"event_type": event_type, "event_id": new_id("EVT"), "occurred_at": now_iso(), **data}
        r = await self.client.post(f"{DAPR_URL}/publish/{PUBSUB}/{topic}", json=event)
        if r.status_code >= 300:
            raise HTTPException(502, f"Publication Dapr impossible sur '{topic}': {r.text}")
        EVENTS_PUBLISHED.labels(topic, event_type).inc()
        self.log.info("Publié %s sur le topic '%s'", event_type, topic)
        return event

    # ---------- State Store (Redis) ----------
    async def save(self, key: str, value: Any) -> None:
        r = await self.client.post(f"{DAPR_URL}/state/{STATESTORE}", json=[{"key": key, "value": value}])
        if r.status_code >= 300:
            raise HTTPException(502, f"Sauvegarde d'état impossible: {r.text}")

    async def get(self, key: str, default: Any = None) -> Any:
        r = await self.client.get(f"{DAPR_URL}/state/{STATESTORE}/{key}")
        if r.status_code == 204 or not r.content:
            return default
        if r.status_code >= 300:
            raise HTTPException(502, f"Lecture d'état impossible: {r.text}")
        return r.json()

    async def delete(self, key: str) -> None:
        await self.client.delete(f"{DAPR_URL}/state/{STATESTORE}/{key}")

    async def add_to_index(self, index: str, item_id: str, keep: int = 500) -> None:
        """Les State Stores clé/valeur ne savent pas lister : on garde un index des ids.
        L'index est limité aux `keep` derniers éléments, sinon il grossit sans fin
        sous forte charge (test HPA) et chaque écriture devient de plus en plus lente."""
        ids = await self.get(f"index:{index}", [])
        if item_id not in ids:
            ids.append(item_id)
            await self.save(f"index:{index}", ids[-keep:])

    async def list_index(self, index: str, prefix: str) -> list[dict]:
        ids = await self.get(f"index:{index}", [])
        if not ids:
            return []
        r = await self.client.post(
            f"{DAPR_URL}/state/{STATESTORE}/bulk", json={"keys": [f"{prefix}:{i}" for i in ids]}
        )
        items = [x.get("data") for x in r.json() if x.get("data")]
        return items

    # ---------- Service Invocation ----------
    async def invoke(self, app_id: str, path: str, method: str = "GET", json: Any = None) -> httpx.Response:
        """Appel synchrone d'un autre microservice, via son nom logique (app-id)."""
        url = f"{DAPR_URL}/invoke/{app_id}/method/{path.lstrip('/')}"
        return await self.client.request(method, url, json=json)

    async def invoke_json(self, app_id: str, path: str) -> dict | list | None:
        """Renvoie le JSON, ou None si la ressource n'existe pas (404)."""
        try:
            r = await self.invoke(app_id, path)
        except httpx.HTTPError as e:
            raise HTTPException(503, f"Service '{app_id}' injoignable: {e}")
        if r.status_code == 404:
            return None
        if r.status_code >= 300:
            raise HTTPException(502, f"Erreur du service '{app_id}' ({r.status_code}): {r.text}")
        return r.json()

    async def healthy(self) -> bool:
        try:
            r = await self.client.get(f"{DAPR_URL}/healthz/outbound")
            return r.status_code < 300
        except httpx.HTTPError:
            return False


dapr = DaprClient()


def create_app(name: str, title: str, description: str) -> FastAPI:
    """Crée une application FastAPI avec santé, readiness et métriques."""
    app = FastAPI(title=title, description=description, version=APP_VERSION)

    @app.get("/health", tags=["admin"])
    async def health():
        """Liveness probe : le processus répond."""
        return {"status": "ok", "service": name, "version": APP_VERSION}

    @app.get("/ready", tags=["admin"])
    async def ready():
        """Readiness probe : le sidecar Dapr est prêt, on peut recevoir du trafic."""
        if not await dapr.healthy():
            raise HTTPException(503, "Sidecar Dapr pas encore prêt")
        return {"status": "ready", "service": name}

    Instrumentator(excluded_handlers=["/metrics", "/health", "/ready"]).instrument(app).expose(
        app, include_in_schema=False
    )
    return app


def event_data(envelope: dict) -> dict:
    """Extrait l'événement métier du CloudEvent envoyé par Dapr."""
    data = envelope.get("data", envelope)
    return data if isinstance(data, dict) else {}


def subscription(topic: str, route: str) -> dict:
    return {"pubsubname": PUBSUB, "topic": topic, "route": route}
