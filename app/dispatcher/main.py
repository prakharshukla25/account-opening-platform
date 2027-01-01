"""Delivers queued applications. One thread per system, so one outage cannot block the others."""
import json
import logging
import os
import pathlib
import signal
import threading

import httpx
from azure.data.tables import TableServiceClient, UpdateMode
from azure.identity import DefaultAzureCredential
from azure.storage.queue import QueueServiceClient

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(message)s")
logging.getLogger("azure").setLevel(logging.WARNING)
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("account-dispatcher")

TARGETS = ("kyc", "core-banking", "crm")
MAX_ATTEMPTS = int(os.getenv("MAX_ATTEMPTS", "5"))
BASE_DELAY = int(os.getenv("BASE_DELAY_SECONDS", "5"))
HEARTBEAT_DIR = pathlib.Path(os.getenv("HEARTBEAT_DIR", "/tmp"))
stop = threading.Event()


def retry_delay(attempt: int) -> int:
    """5, 10, 20, 40 seconds: give a struggling system room to recover."""
    return BASE_DELAY * 2 ** (attempt - 1)


def process(msg, target, queue, poison, table, http) -> str:
    app_id = json.loads(msg.content)["applicationId"]
    row = {"PartitionKey": app_id, "RowKey": f"delivery-{target}"}
    try:
        http.post("/deliver", headers={"Idempotency-Key": f"{app_id}:{target}"}).raise_for_status()
    except httpx.HTTPError as exc:
        attempt = msg.dequeue_count
        if attempt >= MAX_ATTEMPTS:
            poison.send_message(msg.content)
            table.update_entity({**row, "status": "FAILED"}, mode=UpdateMode.MERGE)
            queue.delete_message(msg)
            log.error("poisoned application_id=%s target=%s attempts=%s", app_id, target, attempt)
            return "FAILED"
        delay = retry_delay(attempt)
        queue.update_message(msg, visibility_timeout=delay)
        log.warning("retry application_id=%s target=%s attempt=%s delay=%ss error=%s",
                    app_id, target, attempt, delay, type(exc).__name__)
        return "RETRY"
    # Record success first, delete last. A crash in between causes a retry, never a loss.
    table.update_entity({**row, "status": "DELIVERED"}, mode=UpdateMode.MERGE)
    queue.delete_message(msg)
    log.info("delivered application_id=%s target=%s", app_id, target)
    return "DELIVERED"


def run(target: str, queues, table) -> None:
    queue = queues.get_queue_client(f"deliver-{target}")
    poison = queues.get_queue_client(f"deliver-{target}-poison")
    url = os.environ["URL_" + target.upper().replace("-", "_")]
    with httpx.Client(base_url=url, timeout=3) as http:
        while not stop.is_set():
            try:
                msg = queue.receive_message(visibility_timeout=30)
                (HEARTBEAT_DIR / f"heartbeat-{target}").touch()
                if msg:
                    process(msg, target, queue, poison, table, http)
                    continue
            except Exception:
                log.exception("loop error target=%s", target)
            stop.wait(1)


def main() -> None:
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    conn = os.getenv("STORAGE_CONNECTION_STRING")
    if conn:
        queues = QueueServiceClient.from_connection_string(conn)
        tables = TableServiceClient.from_connection_string(conn)
    else:
        account, cred = os.environ["STORAGE_ACCOUNT"], DefaultAzureCredential()
        queues = QueueServiceClient(f"https://{account}.queue.core.windows.net", credential=cred)
        tables = TableServiceClient(f"https://{account}.table.core.windows.net", credential=cred)
    table = tables.get_table_client("applications")
    threads = [threading.Thread(target=run, args=(t, queues, table)) for t in TARGETS]
    for t in threads:
        t.start()
    log.info("started targets=%s", ",".join(TARGETS))
    for t in threads:
        t.join()
    log.info("stopped cleanly")


if __name__ == "__main__":
    main()
