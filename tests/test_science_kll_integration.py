"""Regression checks for the KLL/Science integration and public preview."""
import copy
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from anwkalan_engine.api import app
from anwkalan_engine.kll.v2 import compile_lesson, KLLV2ValidationError
from anwkalan_engine.kll.integrity import verify_ir_integrity
from anwkalan_engine.science import grade_component, ScienceContractError

ROOT = Path(__file__).resolve().parents[1] / "specifications/kll"
FEATURE = "science_component_v1"


def circuit():
    component = json.loads((ROOT / "science/v1/fixtures/rl.component.json").read_text())
    component["mode"] = "exploration"
    return component


def lesson():
    source = json.loads((ROOT / "v0.2/fixtures/number-4.kll.json").read_text())
    # Minimal acyclic fixture exercising the same production compiler.
    intro = source["flow"]["nodes"][0]
    intro["next"] = "ask"
    intro["science"] = [circuit()]
    question = {
        "id": "ask", "instruction": "ASK", "phase": "GUIDED_PRACTICE",
        "capability": "choice", "capability_version": 1,
        "with": {"question": "Quel est le type du circuit ?", "choices": ["RL", "RC"], "expected_answer": "RL"},
        "evidence_role": "PRACTICE",
        "routes": [{"otherwise": {"goto": "finish"}}],
        "science": [circuit()],
    }
    source["flow"]["nodes"] = [intro, question, source["flow"]["nodes"][-1]]
    return source


def test_science_in_show_and_ask():
    source = lesson()
    original = copy.deepcopy(source)
    ir = compile_lesson(source, device_features=[FEATURE])
    assert source == original
    assert verify_ir_integrity(ir)
    assert ir["required_science_contracts"] == ["kll.science.component.v1"]
    assert ir["offline_manifest"]["required_features"] == [FEATURE]
    assert ir["nodes"]["intro"]["science_ir"] == ir["nodes"]["ask"]["science_ir"]
    assert ir["nodes"]["ask"]["capability"] == "choice"
    assert ir["nodes"]["ask"]["science_ir"][0]["metrics"]["steady_current"]["value"] == pytest.approx(.2)
    assert ir["offline_manifest"]["estimated_storage"] > 2061
    assert "rubric" not in ir["nodes"]["ask"]["science_ir"][0]


@pytest.mark.parametrize("kwargs", [{}, {"renderer": "native", "device_features": [FEATURE]}])
def test_science_requires_supported_renderer(kwargs):
    with pytest.raises(KLLV2ValidationError, match="KLL2-SCI004"):
        compile_lesson(lesson(), **kwargs)


@pytest.mark.parametrize("change,code", [
    (lambda s: s["flow"]["nodes"][0]["science"].append(circuit()), "KLL2-SCI002"),
    (lambda s: s["flow"]["nodes"][0]["science"][0].update(mode="exam"), "KLL2-SCI003"),
    (lambda s: s["flow"]["nodes"][-1].update(science=[circuit()]), "KLL2-SCI001"),
    (lambda s: s["flow"]["nodes"][0]["science"][0].update(schema="future"), "KLL2-SCI002"),
    (lambda s: s["offline"].update(maximum_bytes=2061), "KLL2-E060"),
])
def test_reject_invalid_science(change, code):
    s = lesson()
    change(s)
    with pytest.raises(KLLV2ValidationError, match=code):
        compile_lesson(s, device_features=[FEATURE])


def test_legacy_unchanged_without_science():
    s = lesson()
    for n in s["flow"]["nodes"]:
        n.pop("science", None)
    ir = compile_lesson(s)
    assert "required_science_contracts" not in ir
    assert "required_features" not in ir["offline_manifest"]
    assert all("science_ir" not in n for n in ir["nodes"].values())


def test_preview_api_and_no_grading_route():
    client = TestClient(app)
    c = circuit()
    assert client.get("/v1/science/catalogue").json()["schema"] == "kll.science.component.v1"
    response = client.post("/v1/science/compile", json={"component":c,"overrides":{"R1.value":20,"L1.value":.8}})
    assert response.status_code == 200
    assert response.json()["metrics"]["time_constant"]["value"] == pytest.approx(.04)
    assert "rubric" not in response.json()
    assert client.post("/v1/science/compile", json={"component":c,"overrides":{"G1.value":9}}).status_code == 422
    assert client.post("/v1/science/compile", json={"component":c,"rubric":[]}).status_code == 422
    assert client.post("/v1/science/grade", json={}).status_code == 404


def test_malformed_private_grade_fails_closed():
    for obj in (None, {}, {"mode":"exercise"}):
        with pytest.raises(ScienceContractError):
            grade_component(obj, {}, [])
