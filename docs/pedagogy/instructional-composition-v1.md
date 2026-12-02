# Instructional composition v1 (experimental)

This additive Python library composes **advisory** plans per unit, not lesson text. It does not modify KLL, the original lesson models, progression, assessment or learner records. It is a separate capability from primary learning decisions. No institution-specific curriculum, private prompts or student data are included.

Call `anwkalan_engine.pedagogy.composition.compose_course` with classified units, explicitly stated learning objectives, evidence kinds, actual evidence task and criteria, source references, prerequisites, level, discipline and supported representations. These inputs must be supplied by the caller; the engine does not infer or certify them. The result includes deterministic per-content and per-evidence choices, reasons, preferred and selected forms, review warnings and level/discipline guidance.

Example:
```python
from anwkalan_engine.pedagogy.composition import compose_course
plan = compose_course(
    level="L2", discipline="mathematics",
    available_forms=["equation", "exercise", "text"],
    units=[{
        "unit_id": "example-1", "objective": "Calculate a result with units",
        "content_types": ["calculation"], "evidence_kind": "calculate",
        "evidence_task": "Solve a new exercise",
        "criteria": ["correct result", "correct units"],
        "source_refs": ["example:page-1"], "prerequisites": ["algebra"]
    }],
)
```
The references and objective above are synthetic. A string reference does not establish provenance or rights. No result claims that knowledge has been mastered or that the scientific content has been verified. The status is always draft or needs_review. Fallback forms require review and do not certify equivalence. Missing forms are explicit null values. Unknown identifiers and malformed requests are rejected. Low bandwidth limits eligible forms rather than pretending a rich renderer exists. Evidence tasks and criteria remain intact.

Run targeted tests: `pytest tests/test_pedagogical_composition.py`. The tests are software regression tests, not pedagogical validation.

Not yet included: classification from actual sources, custom institutional policy mapping, duration/prerequisite dependency ordering, locked-plan persistence, full component registry, renderer, KLL adapter, authenticated service endpoint, scientific review, classroom experiment. Do not expose a new public endpoint or change official learning records without the integration gates and approval. No changes to existing endpoints or deployment.
