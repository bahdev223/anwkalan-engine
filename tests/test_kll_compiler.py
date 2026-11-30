import json
from pathlib import Path
import pytest
from anwkalan_engine.kll import compile_lesson, validate_source, KLLValidationError
from anwkalan_engine.kll.integrity import verify_ir_integrity
from anwkalan_engine.activity_types import ActivityType
from anwkalan_engine.capability_runtime import CapabilityRegistry

FIXTURES = Path(__file__).resolve().parents[1] / "specifications/kll/v0.1/fixtures"

def load(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))

def test_original_lesson_compiles():
    source = load("lesson-reference.json")
    ir = compile_lesson(source)
    assert verify_ir_integrity(ir)
    expected = load("lesson-reference.ir.json")
    assert ir["entry"] == expected["entry"]
    assert set(ir["nodes"]) == set(expected["nodes"])
    assert ir["policy"] == expected["policy"]
    assert validate_source(source)["valid"] is True

def test_arbitrary_code_rejected():
    source = load("lesson-reference.json")
    source["script"] = "arbitrary"
    with pytest.raises(KLLValidationError):
        compile_lesson(source)

def test_capability_activity_codes():
    assert ActivityType.COUNT == "count"
    assert CapabilityRegistry().get("count_objects").key == "count_objects"
