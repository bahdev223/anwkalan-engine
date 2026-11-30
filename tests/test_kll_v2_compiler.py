import json
from pathlib import Path
import pytest
from anwkalan_engine.kll.v2 import compile_lesson, KLLV2ValidationError, initial_state
from anwkalan_engine.kll.integrity import verify_ir_integrity
from anwkalan_engine.pathway_policies import PATHWAY_POLICIES

FIXTURES = Path(__file__).resolve().parents[1] / "specifications/kll/v0.2/fixtures"

def load(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))

def test_reference_source_compiles():
    source = load("number-4.kll.json")
    ir = compile_lesson(source)
    expected = load("number-4.ir.json")
    assert verify_ir_integrity(ir)
    assert ir["entry"] == expected["entry"]
    assert set(ir["nodes"]) == set(expected["nodes"])
    assert ir["policy"] == expected["policy"]
    assert initial_state(ir)["current_node"] == ir["entry"]

def test_unknown_instruction_rejected():
    source = load("number-4.kll.json")
    source["flow"]["nodes"][0]["instruction"] = "EXECUTE_CODE"
    with pytest.raises(KLLV2ValidationError):
        compile_lesson(source)

def test_bundled_pathway_policy():
    assert "standard_formal_v1" in PATHWAY_POLICIES
