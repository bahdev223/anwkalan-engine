"""Deterministic, advisory instructional composition; no content generation."""
from __future__ import annotations

VERSION = "composition-v1-draft"
# Generic rules, intentionally independent of any institution's private policy.
# Each rule has a method and preferred representation with lighter alternatives.
RULES = {
    "concept": ("guided_discovery", ("concept_map", "diagram", "text")),
    "theory": ("structured_explanation", ("diagram", "text")),
    "fact": ("structured_explanation", ("table", "text")),
    "calculation": ("worked_example", ("equation", "worked_example", "text")),
    "reasoning": ("worked_example", ("worked_example", "equation", "text")),
    "procedure": ("demonstration", ("demonstration", "worked_example", "text")),
    "application": ("problem_solving", ("case_study", "worked_example", "text")),
    "analysis": ("case_analysis", ("chart", "table", "text")),
    "research": ("investigation", ("practical_task", "table", "text")),
    "argumentation": ("argumentation", ("annotated_source", "text")),
}
EVIDENCE = {
    "explain": ("structured_explanation", ("open_response", "text")),
    "calculate": ("independent_practice", ("exercise", "text")),
    "perform": ("independent_practice", ("practical_task", "text")),
    "prove": ("independent_practice", ("open_response", "text")),
    "interpret": ("case_analysis", ("case_study", "open_response", "text")),
    "design": ("project", ("project", "open_response", "text")),
    "evaluate": ("argumentation", ("open_response", "text")),
}
PROFILES = {
    "mathematics": ("Check assumptions, notation and proof steps.",),
    "computing": ("Check reproducibility, runtime assumptions and test cases.",),
    "geoscience": ("Check scales, units, labels and interpretation of observations.",),
    "law": ("Check applicable jurisdiction, date and authority.",),
    "accounting": ("Check applicable standards, dates, units and reconciliation.",),
    "general": (),
}
LEVELS = {
    "L1": "Guided foundations; retain the approved objective.",
    "L2": "Increasing independence; retain the approved objective.",
    "L3": "Application and design; retain the approved objective.",
    "M1": "Critical analysis; retain the approved objective.",
    "M2": "Methodological justification and synthesis; retain the approved objective.",
}
FORMS = frozenset(form for _, forms in (*RULES.values(), *EVIDENCE.values()) for form in forms)
LIGHT_FORMS = frozenset({"text", "equation", "table", "open_response", "exercise", "worked_example"})
ALLOWED_UNIT_FIELDS = frozenset({"unit_id", "objective", "content_types", "evidence_kind", "evidence_task", "criteria", "source_refs", "prerequisites"})


def _string(value, name):
    if not isinstance(value, str) or not value.strip() or len(value) > 2000:
        raise ValueError(f"{name}: expected nonblank string of at most 2000 characters")
    return value.strip()


def _strings(value, name, *, required=False, limit=100):
    if not isinstance(value, (list, tuple)) or len(value) > limit:
        raise ValueError(f"{name}: expected a list of at most {limit} strings")
    if required and not value:
        raise ValueError(f"{name}: required")
    return list(dict.fromkeys(_string(v, name) for v in value))


def _selection(method, forms, available, reason):
    chosen = next((form for form in forms if form in available), None)
    return {
        "method": method, "form": chosen, "preferred_form": forms[0],
        "fallback": chosen is not None and chosen != forms[0],
        "reason": reason,
    }


def compose_course(*, units, level, discipline, available_forms, low_bandwidth=False):
    """Return a draft plan. Caller supplies classified units and evidence;
    source existence, correctness and learner mastery are NOT verified here.
    """
    if level not in LEVELS:
        raise ValueError("unsupported level")
    if discipline not in PROFILES:
        raise ValueError("unsupported discipline")
    if not isinstance(low_bandwidth, bool):
        raise ValueError("low_bandwidth must be boolean")
    available = set(_strings(available_forms, "available_forms"))
    if available - FORMS:
        raise ValueError("unknown available form")
    if low_bandwidth:
        available &= LIGHT_FORMS
    if not isinstance(units, (list, tuple)) or not 1 <= len(units) <= 100:
        raise ValueError("expected 1 to 100 units")
    seen = set()
    plans = []
    for unit in units:
        if not isinstance(unit, dict) or set(unit) - ALLOWED_UNIT_FIELDS:
            raise ValueError("invalid unit fields")
        uid = _string(unit.get("unit_id"), "unit_id")
        if uid in seen:
            raise ValueError("duplicate unit_id")
        seen.add(uid)
        objective = _string(unit.get("objective"), "objective")
        kinds = _strings(unit.get("content_types"), "content_types", required=True)
        if set(kinds) - RULES.keys():
            raise ValueError("unknown content type")
        evidence_kind = _string(unit.get("evidence_kind"), "evidence_kind")
        if evidence_kind not in EVIDENCE:
            raise ValueError("unknown evidence kind")
        task = _string(unit.get("evidence_task"), "evidence_task")
        criteria = _strings(unit.get("criteria"), "criteria", required=True)
        refs = _strings(unit.get("source_refs", []), "source_refs")
        prereqs = _strings(unit.get("prerequisites", []), "prerequisites")
        choices = [_selection(*RULES[k], available, "content:" + k) for k in kinds]
        evidence = _selection(*EVIDENCE[evidence_kind], available, "evidence:" + evidence_kind)
        warnings = []
        if not refs:
            warnings.append("missing_source_refs")
        if not prereqs:
            warnings.append("prerequisites_not_declared")
        if any(c["form"] is None for c in choices):
            warnings.append("unsupported_instructional_form")
        if evidence["form"] is None:
            warnings.append("unsupported_evidence_form")
        if evidence["form"] == "text":
            warnings.append("evidence_delivery_requires_review")
        if any(c["fallback"] for c in choices) or evidence["fallback"]:
            warnings.append("representation_fallback_requires_review")
        plans.append({
            "unit_id": uid, "objective": objective, "content_types": kinds,
            "source_refs": refs, "prerequisites": prereqs,
            "choices": choices, "evidence": {**evidence, "kind": evidence_kind,
                                              "task": task, "criteria": criteria},
            "warnings": warnings, "status": "needs_review" if warnings else "draft",
        })
    return {
        "policy_version": VERSION, "level": level, "discipline": discipline,
        "level_guidance": LEVELS[level], "discipline_checks": list(PROFILES[discipline]),
        "units": plans, "status": "needs_review" if any(p["warnings"] for p in plans) else "draft",
        "scientifically_validated": False, "source_verified": False,
    }
