from fastapi.testclient import TestClient

from main import app, get_store, overall_status


class FakeStore:
    def __init__(self):
        self.saved, self.queued = {}, []

    def save(self, app_id, customer):
        self.saved[app_id] = customer

    def enqueue(self, app_id):
        self.queued.append(app_id)


VALID = {"full_name": "Test Customer", "email": "test@example.com", "account_type": "savings"}


def submit(body):
    store = FakeStore()
    app.dependency_overrides[get_store] = lambda: store
    return TestClient(app).post("/applications", json=body), store


def test_valid_application_is_saved_and_queued():
    response, store = submit(VALID)
    assert response.status_code == 202
    app_id = response.json()["applicationId"]
    assert app_id in store.saved
    assert store.queued == [app_id]


def test_invalid_application_is_rejected_before_storage():
    response, store = submit({**VALID, "account_type": "crypto"})
    assert response.status_code == 422
    assert store.saved == {} and store.queued == []


def test_status_needs_every_downstream_system():
    assert overall_status({"kyc": "DELIVERED", "crm": "PENDING"}) == "PROCESSING"
    assert overall_status({"kyc": "DELIVERED", "crm": "DELIVERED"}) == "COMPLETED"
    assert overall_status({"kyc": "DELIVERED", "crm": "FAILED"}) == "ACTION_REQUIRED"
