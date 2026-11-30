from fastapi.testclient import TestClient
from anwkalan_engine.api import app

def test_live():
    assert TestClient(app).get("/health/live").json()["service"] == "engine"

def test_not_ready_until_extraction():
    assert TestClient(app).get("/health/ready").status_code == 503
