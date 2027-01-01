import logging
import os
import uuid
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

from store import Store

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(message)s")
logging.getLogger("azure").setLevel(logging.WARNING)
log = logging.getLogger("account-api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.store = Store()
    if os.getenv("CREATE_STORAGE") == "true":
        app.state.store.ensure_created()
    yield


app = FastAPI(title="account-api", lifespan=lifespan)


def get_store(request: Request) -> Store:
    return request.app.state.store


class Application(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    account_type: str = Field(pattern="^(savings|current)$")


def overall_status(deliveries: dict[str, str]) -> str:
    states = set(deliveries.values())
    if "FAILED" in states:
        return "ACTION_REQUIRED"
    return "COMPLETED" if states == {"DELIVERED"} else "PROCESSING"


@app.post("/applications", status_code=202)
def submit(body: Application, store: Store = Depends(get_store)):
    app_id = str(uuid.uuid4())
    store.save(app_id, body.model_dump())
    store.enqueue(app_id)
    log.info("accepted application_id=%s", app_id)  # the ID only, never personal data
    return {"applicationId": app_id, "status": "PROCESSING"}


@app.get("/applications/{app_id}")
def status(app_id: uuid.UUID, store: Store = Depends(get_store)):
    deliveries = store.deliveries(str(app_id))
    if not deliveries:
        raise HTTPException(404, "application not found")
    return {"applicationId": str(app_id), "status": overall_status(deliveries), "deliveries": deliveries}


@app.get("/healthz")
def liveness():
    return {"status": "alive"}


@app.get("/readyz")
def readiness(store: Store = Depends(get_store)):
    try:
        store.ping()
    except Exception as exc:
        log.warning("not ready: %s", type(exc).__name__)
        raise HTTPException(503, "storage unavailable")
    return {"status": "ready"}
