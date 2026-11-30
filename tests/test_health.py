from fastapi.testclient import TestClient
from anwkalan_engine.api import app

def test_live():
    assert TestClient(app).get("/health/live").json()["service"] == "engine"

def test_partial_readiness():
    response = TestClient(app).get("/health/ready")
    assert response.status_code == 200
    assert response.json()["extraction_complete"] is False

def test_invalid_outcome():
    assert TestClient(app).post("/v1/pedagogy/decide", json={"outcome": "unknown"}).status_code == 422
