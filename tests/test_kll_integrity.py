"""Contrat d'intégrité KLL : JCS (RFC 8785) partagé par Python, Web et mobile."""
import json
from copy import deepcopy
from importlib import resources
from pathlib import Path

import pytest

from anwkalan_engine.kll import v2
from anwkalan_engine.kll import compile_lesson as compile_v1
from anwkalan_engine.kll.integrity import (
    CANONICALIZATION, canonical_json, legacy_canonical_json, sha256_payload, sha256_text,
    unsigned_ir, verify_ir_integrity, verify_offline_manifest, verify_source_digest,
)

SPEC = Path(__file__).resolve().parents[1] / "specifications" / "kll"


def vectors():
    text = resources.files("anwkalan_engine").joinpath("data/kll/integrity/v1/vectors.json").read_text(encoding="utf-8")
    return json.loads(text)


def test_vectors_are_bundled_and_declare_jcs():
    document = vectors()
    assert document["schema"] == "anwkalan.kll.integrity-vectors.v1"
    assert document["canonicalization"] == CANONICALIZATION == "jcs-rfc8785"
    assert len(document["vectors"]) >= 10


@pytest.mark.parametrize("vector", vectors()["vectors"], ids=lambda v: v["name"])
def test_canonical_form_matches_vector(vector):
    assert canonical_json(vector["value"]) == vector["canonical"]
    assert sha256_payload(vector["value"]) == vector["sha256"]
    if "legacy_sha256" in vector:
        assert sha256_text(legacy_canonical_json(vector["value"])) == vector["legacy_sha256"]
        assert vector["legacy_sha256"] != vector["sha256"]


@pytest.mark.parametrize("case", vectors()["rejects"], ids=lambda v: v["name"])
def test_non_portable_values_are_refused(case):
    with pytest.raises(ValueError):
        canonical_json(json.loads(case["json"]))


def test_non_finite_and_foreign_types_are_refused():
    for value in (float("nan"), float("inf"), {1: "x"}, {"a": {1, 2}}):
        with pytest.raises((TypeError, ValueError)):
            canonical_json(value)


def test_integral_float_signs_like_javascript():
    assert canonical_json({"b": 1.0, "a": [2.50, -0.0]}) == '{"a":[2.5,0],"b":1}'


def test_v2_compilation_is_signed_in_jcs_and_verifiable():
    source = json.loads((SPEC / "v0.2/fixtures/number-4.kll.json").read_text(encoding="utf-8"))
    ir = v2.compile_lesson(source)
    assert ir["integrity"]["payload_sha256"] == sha256_payload(unsigned_ir(ir))
    assert ir["integrity"]["source_sha256"] == sha256_payload(source)
    assert verify_ir_integrity(ir, allow_legacy=False)
    assert verify_offline_manifest(ir["offline_manifest"], allow_legacy=False)
    assert verify_source_digest(ir, source, allow_legacy=False)
    # La référence historique (signée avant JCS) reste identique octet pour octet.
    expected = json.loads((SPEC / "v0.2/fixtures/number-4.ir.json").read_text(encoding="utf-8"))
    assert ir == expected


def test_v1_reference_compilation_is_unchanged():
    source = json.loads((SPEC / "v0.1/fixtures/lesson-reference.json").read_text(encoding="utf-8"))
    expected = json.loads((SPEC / "v0.1/fixtures/lesson-reference.ir.json").read_text(encoding="utf-8"))
    assert compile_v1(source) == expected
    assert verify_ir_integrity(expected, allow_legacy=False)


def _legacy_signed(ir):
    signed = deepcopy(ir)
    signed["integrity"]["payload_sha256"] = sha256_text(legacy_canonical_json(unsigned_ir(signed)))
    return signed


def test_ir_signed_with_legacy_form_stays_verifiable_but_is_never_produced():
    source = json.loads((SPEC / "v0.2/fixtures/number-4.kll.json").read_text(encoding="utf-8"))
    ir = v2.compile_lesson(source)
    ir["audience"] = {**ir.get("audience", {}), "weight": 1.0}
    legacy = _legacy_signed(ir)
    assert legacy["integrity"]["payload_sha256"] != sha256_payload(unsigned_ir(legacy))
    assert verify_ir_integrity(legacy)
    assert not verify_ir_integrity(legacy, allow_legacy=False)


def test_tampering_is_detected():
    source = json.loads((SPEC / "v0.2/fixtures/number-4.kll.json").read_text(encoding="utf-8"))
    ir = v2.compile_lesson(source)
    tampered = deepcopy(ir)
    tampered["entry"] = "autre"
    assert not verify_ir_integrity(tampered)
    manifest = deepcopy(ir["offline_manifest"])
    manifest["estimated_storage"] = manifest.get("estimated_storage", 0) + 1
    assert not verify_offline_manifest(manifest)
    assert not verify_ir_integrity({"integrity": {"payload_sha256": float("nan")}})
