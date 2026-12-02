import pytest
from anwkalan_engine.pedagogy.composition import compose_course
from anwkalan_engine.pedagogy.university_pack import build_university_pack
from anwkalan_engine.kll.v2 import compile_lesson, KLLV2ValidationError, initial_state
from anwkalan_engine.kll.integrity import verify_ir_integrity


def pack(explanation="A proof uses assumptions.", practice=None):
    plan = compose_course(level="M1", discipline="mathematics", available_forms=["text"],
        units=[{"unit_id":"a", "objective":"Explain an assumption", "content_types":["reasoning"],
                "evidence_kind":"prove", "evidence_task":"Write a proof", "criteria":["valid reasoning"],
                "source_refs":["synthetic:p1"]}])
    materials = {"a":{"explanation":explanation}}
    if practice is not None:
        materials["a"]["practice_question"] = practice
    return build_university_pack(plan, materials, lesson_code="demo.math", country="ML",
        curriculum="demo", subject="mathematics", competency="proof", pathway="demo.higher")


def test_draft_compiles_without_primary_policy():
    result = pack()
    assert verify_ir_integrity(result["ir"])
    assert result["ir"]["policy"]["version"] == "higher-education-advisory-v1"
    assert initial_state(result["ir"])["current_node"] == "unit-1-intro"
    assert not result["publication_allowed"] and not result["mastery_certified"]
    assert result["manual_evidence_required"]
    assert all(n.get("evidence_role") != "ASSESSMENT" for n in result["ir"]["nodes"].values())


def test_wrong_policy_rejected():
    source = pack()["source"]
    source["pedagogy"]["policy_version"] = "primary-mali-v1"
    with pytest.raises(KLLV2ValidationError):
        compile_lesson(source)


def test_preview_escapes_untrusted_text():
    assert "<script>" not in pack("<script>alert(1)</script>")["preview_html"]


def test_practice_not_mastery():
    result = pack(practice={"question":"2+2?", "choices":["4","5"], "expected_answer":"4"})
    assert result["ir"]["nodes"]["unit-1-practice"]["evidence_role"] == "PRACTICE"
