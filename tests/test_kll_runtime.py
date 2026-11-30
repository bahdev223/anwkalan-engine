import copy
import json
from pathlib import Path
import pytest
from anwkalan_engine.kll import KLLRuntime, KLLRuntimeError, next_node
from anwkalan_engine.kll.integrity import verify_ir_integrity
from anwkalan_engine.kll.v2 import KLLV2RuntimeError, initial_state, refresh_trusted_facts, step_runtime

ROOT = Path(__file__).resolve().parents[1] / "specifications" / "kll"

def fixture(version, name):
    return json.loads((ROOT / version / "fixtures" / name).read_text(encoding="utf-8"))

V1 = fixture("v0.1", "lesson-reference.ir.json")
V2 = fixture("v0.2", "number-4.ir.json")

@pytest.mark.parametrize("scenario", fixture("v0.1", "runtime-scenarios.json"), ids=lambda x: x["name"])
def test_v1_reference_transitions(scenario):
    assert verify_ir_integrity(V1)
    assert next_node(V1, scenario["current"], scenario["event"], scenario["state"]) == scenario["expected"]

def test_v1_initial_node():
    assert KLLRuntime(V1).current == V1["entry"]

@pytest.mark.parametrize("scenario", fixture("v0.2", "runtime-scenarios.json")["scenarios"], ids=lambda x: x["name"])
def test_v2_reference_session(scenario):
    state = initial_state(V2)
    for transition in scenario["events"]:
        if "trusted_facts" in transition:
            state = refresh_trusted_facts(state, transition["trusted_facts"])
        result = step_runtime(V2, state, transition["event"])
        state = result["state"]
        assert state["current_node"] == transition["expect_node"]
        if "expect_effect" in transition:
            assert result["effect"]["kind"] == transition["expect_effect"]
        if "expect_completed" in transition:
            assert state["completed"] == transition["expect_completed"]

def test_v2_rejects_client_mastery():
    state = initial_state(V2)
    with pytest.raises(KLLV2RuntimeError, match="privilégiés"):
        step_runtime(V2, state, {"type": "CONTINUE", "facts": {"skill.mastery": 1}})

@pytest.mark.parametrize("ir, constructor, error", [(V1, KLLRuntime, KLLRuntimeError), (V2, initial_state, KLLV2RuntimeError)])
def test_rejects_altered_ir(ir, constructor, error):
    altered = copy.deepcopy(ir)
    altered["entry"] = "unknown"
    with pytest.raises(error):
        constructor(altered)
