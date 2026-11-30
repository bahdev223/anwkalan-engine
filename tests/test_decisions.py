import json
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from anwkalan_engine.api import app
from anwkalan_engine.pedagogy import decide_next_action

SCENARIOS = json.loads((Path(__file__).parent / "fixtures" / "decision-scenarios.json").read_text())

@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda x: x["id"])
def test_reference_decisions(scenario):
    result = decide_next_action(scenario["input"])
    assert {k: result[k] for k in scenario["expected"]} == scenario["expected"]

@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda x: x["id"])
def test_http_parity(scenario):
    response = TestClient(app).post("/v1/pedagogy/decide", json=scenario["input"])
    assert response.status_code == 200
    assert response.json() == decide_next_action(scenario["input"])

@pytest.mark.parametrize("payload,decision", [
    ({"outcome": "failure", "consecutive_failures": 2}, "GIVE_HINT"),
    ({"outcome": "failure", "consecutive_failures": 3}, "SHOW_EXAMPLE"),
    ({"outcome": "success", "progression_status": "PROVISIONAL"}, "ASSESS"),
    ({"outcome": "success", "progression_status": "ACQUIRED"}, "NEXT_COMPETENCY"),
])
def test_additional_paths(payload, decision):
    result = decide_next_action(payload)
    assert result["decision"] == decision
    assert result["reveal_answer"] is False
