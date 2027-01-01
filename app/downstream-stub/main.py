"""Imitates one downstream system. SYSTEM_NAME decides which one it is."""
import os
import time

from fastapi import FastAPI, Header, HTTPException

app = FastAPI(title="downstream-stub")
SYSTEM = os.getenv("SYSTEM_NAME", "unknown")
state = {"mode": "ok"}
processed: set[str] = set()


@app.post("/deliver")
def deliver(idempotency_key: str = Header()):
    if state["mode"] == "slow":
        time.sleep(10)
    if state["mode"] == "fail":
        raise HTTPException(503, f"{SYSTEM} is unavailable")
    duplicate = idempotency_key in processed
    processed.add(idempotency_key)
    return {"system": SYSTEM, "duplicate": duplicate}


@app.put("/mode/{mode}")
def set_mode(mode: str):
    if mode not in ("ok", "slow", "fail"):
        raise HTTPException(422, "mode must be ok, slow or fail")
    state["mode"] = mode
    return state


@app.get("/stats")
def stats():
    return {"system": SYSTEM, "accounts_processed": len(processed), **state}


@app.get("/healthz")
def liveness():
    return {"status": "alive"}
