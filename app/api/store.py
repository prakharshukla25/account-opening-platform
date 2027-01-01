"""Everything that touches Azure Storage lives here, so main.py stays testable."""
import json
import os

from azure.core.exceptions import ResourceExistsError
from azure.data.tables import TableServiceClient
from azure.identity import DefaultAzureCredential
from azure.storage.queue import QueueServiceClient

TARGETS = ("kyc", "core-banking", "crm")
TABLE = "applications"


def queue_name(target: str) -> str:
    return f"deliver-{target}"


class Store:
    def __init__(self) -> None:
        conn = os.getenv("STORAGE_CONNECTION_STRING")
        if conn:  # local only: Azurite
            tables = TableServiceClient.from_connection_string(conn)
            self._queues = QueueServiceClient.from_connection_string(conn)
        else:  # Azure: the pod's managed identity, no secret
            account = os.environ["STORAGE_ACCOUNT"]
            cred = DefaultAzureCredential()
            tables = TableServiceClient(f"https://{account}.table.core.windows.net", credential=cred)
            self._queues = QueueServiceClient(f"https://{account}.queue.core.windows.net", credential=cred)
        self._table = tables.get_table_client(TABLE)

    def ensure_created(self) -> None:
        """Local convenience. In Azure, Terraform creates these instead."""
        names = [queue_name(t) for t in TARGETS]
        names += [f"{n}-poison" for n in names]
        for create in [self._table.create_table] + [
            self._queues.get_queue_client(n).create_queue for n in names
        ]:
            try:
                create()
            except ResourceExistsError:
                pass

    def ping(self) -> None:
        next(iter(self._table.query_entities("PartitionKey eq 'ping'")), None)

    def save(self, app_id: str, customer: dict) -> None:
        self._table.create_entity({"PartitionKey": app_id, "RowKey": "application", **customer})
        for target in TARGETS:
            self._table.create_entity(
                {"PartitionKey": app_id, "RowKey": f"delivery-{target}", "status": "PENDING"}
            )

    def enqueue(self, app_id: str) -> None:
        for target in TARGETS:
            self._queues.get_queue_client(queue_name(target)).send_message(
                json.dumps({"applicationId": app_id, "target": target})
            )

    def deliveries(self, app_id: str) -> dict[str, str]:
        rows = self._table.query_entities("PartitionKey eq @id", parameters={"id": app_id})
        return {
            r["RowKey"].removeprefix("delivery-"): r["status"]
            for r in rows
            if r["RowKey"].startswith("delivery-")
        }
