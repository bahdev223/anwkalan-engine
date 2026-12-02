import copy
import pytest
from anwkalan_engine.pedagogy.composition import compose_course


def unit(**overrides):
    return dict(unit_id="u1", objective="Calculate and justify a result",
                content_types=["calculation"], evidence_kind="calculate",
                evidence_task="Solve an unseen case", criteria=["correct units", "reasoning"],
                source_refs=["source:1"], prerequisites=["algebra"]) | overrides


def compose(units=None, **kwargs):
    return compose_course(**(dict(units=[unit()] if units is None else units,
        level="L2", discipline="mathematics",
        available_forms=["equation", "exercise", "concept_map", "diagram", "open_response", "text"]) | kwargs))


def test_mixed_chapters_choose_distinct_methods():
    result = compose([unit(), unit(unit_id="u2", content_types=["concept"],
                                   evidence_kind="explain")])
    assert [u["choices"][0]["method"] for u in result["units"]] == ["worked_example", "guided_discovery"]
    assert result["status"] == "draft"


def test_multiple_content_types_and_evidence():
    u = compose([unit(content_types=["concept", "calculation", "reasoning"], evidence_kind="prove")])["units"][0]
    assert len(u["choices"]) == 3
    assert u["evidence"]["kind"] == "prove"
    assert u["evidence"]["method"] == "independent_practice"


def test_low_bandwidth_fallback():
    u = compose([unit(content_types=["concept"])], low_bandwidth=True)["units"][0]
    assert u["choices"][0]["form"] == "text"
    assert u["choices"][0]["fallback"]
    assert "representation_fallback_requires_review" in u["warnings"]


def test_missing_source_is_not_certified():
    result = compose([unit(source_refs=[])])
    assert result["status"] == "needs_review"
    assert not result["source_verified"]
    assert not result["scientifically_validated"]


def test_no_available_forms_is_explicit():
    u = compose(available_forms=[])["units"][0]
    assert u["choices"][0]["form"] is None
    assert "unsupported_evidence_form" in u["warnings"]


def test_text_only_does_not_certify_evidence_delivery():
    u = compose(available_forms=["text"])["units"][0]
    assert "evidence_delivery_requires_review" in u["warnings"]


def test_determinism_and_no_mutation():
    units = [unit()]
    original = copy.deepcopy(units)
    assert compose(units) == compose(units)
    assert units == original


@pytest.mark.parametrize("bad", [{"content_types": ["unknown"]}, {"criteria": []},
                                {"objective": " "}, {"evidence_kind": "unknown"},
                                {"source_refs": "source"}, {"unknown": True}])
def test_bad_unit(bad):
    with pytest.raises(ValueError):
        compose([unit(**bad)])


def test_duplicate_ids():
    with pytest.raises(ValueError):
        compose([unit(), unit()])


@pytest.mark.parametrize("bad", [{"level": "unknown"}, {"discipline": "unknown"},
                                {"available_forms": ["imaginary"]}, {"low_bandwidth": "yes"}])
def test_bad_request(bad):
    with pytest.raises(ValueError):
        compose(**bad)


def test_level_never_overrides_objective():
    assert compose(level="M2")["units"][0]["objective"] == unit()["objective"]
