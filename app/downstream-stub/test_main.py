from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def test_same_key_is_processed_once():
    headers = {"Idempotency-Key": "app-1:kyc"}
    assert client.post("/deliver", headers=headers).json()["duplicate"] is False
    assert client.post("/deliver", headers=headers).json()["duplicate"] is True
    assert client.get("/stats").json()["accounts_processed"] == 1
