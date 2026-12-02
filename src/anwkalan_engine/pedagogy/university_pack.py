"""Higher-education draft adapter to the existing KLL 0.2 compiler.

No generated answer key, no automatic mastery, no new runtime or executable HTML.
Caller supplies reviewed-for-format lesson text and optional formative questions.
"""
from html import escape
from .composition import VERSION, LEVELS
from ..kll.v2 import compile_lesson

POLICY = "higher-education-advisory-v1"
PATHWAY = "formal_higher_education_draft_v1"


def _text(v, field):
    if not isinstance(v, str) or not v.strip() or len(v) > 12000:
        raise ValueError("invalid " + field)
    return v.strip()


def build_university_pack(plan, materials, *, lesson_code, country, curriculum,
                          subject, competency, pathway, minutes=30):
    """Compile one draft lesson from supplied materials keyed by unit_id.

    Evidence tasks remain manual submissions; optional MCQs are practice only.
    The output is not a publishable lesson or proof of mastery.
    """
    if plan.get("policy_version") != VERSION or plan.get("level") not in LEVELS:
        raise ValueError("invalid composition version or level")
    units = plan.get("units")
    if not isinstance(units, list) or not 1 <= len(units) <= 100:
        raise ValueError("invalid units")
    ids = [u["unit_id"] for u in units]
    if len(set(ids)) != len(ids) or set(materials) != set(ids):
        raise ValueError("materials must match all units exactly")
    messages, nodes, preview = {}, [], []
    def show(key, text, phase):
        messages[key] = {"text_key": key, "fallback_text": text,
                         "human_validated": False, "allow_ai_rephrase": False}
        nodes.append({"id": key, "instruction": "SHOW", "phase": phase, "message": key})
    for i, u in enumerate(units, 1):
        key = f"unit-{i}"
        item = materials[u["unit_id"]]
        if not isinstance(item, dict) or set(item) - {"explanation", "practice_question"}:
            raise ValueError("invalid material fields")
        objective = _text(u["objective"], "objective")
        explanation = _text(item.get("explanation"), "explanation")
        task = _text(u["evidence"]["task"], "evidence task")
        criteria = [_text(x, "criterion") for x in u["evidence"]["criteria"]]
        if not criteria:
            raise ValueError("missing criteria")
        show(key + "-intro", objective + "\n\n" + explanation, "MODELING")
        practice = item.get("practice_question")
        if practice is not None:
            if not isinstance(practice, dict) or set(practice) != {"question", "choices", "expected_answer"}:
                raise ValueError("invalid practice question")
            nodes.append({"id": key + "-practice", "instruction": "ASK",
                          "phase": "GUIDED_PRACTICE", "capability": "choice",
                          "capability_version": 1, "with": practice,
                          "competency": competency, "evidence_role": "PRACTICE"})
        show(key + "-task", task + "\nCritères :\n" + "\n".join(criteria), "INDEPENDENT_PRACTICE")
        preview.append("<section><h2>" + escape(objective) + "</h2><p>" +
                       escape(explanation) + "</p><h3>Activité à réaliser</h3><p>" +
                       escape(task) + "</p><ul>" +
                       "".join("<li>" + escape(c) + "</li>" for c in criteria) + "</ul></section>")
    nodes.append({"id": "finish", "instruction": "COMPLETE", "phase": "CELEBRATION",
                  "result": "lesson_complete"})
    for node, successor in zip(nodes, nodes[1:]):
        if node["instruction"] == "ASK":
            node["routes"] = [{"otherwise": {"goto": successor["id"]}}]
        else:
            node["next"] = successor["id"]
    level = plan["level"]
    source = {
        "language": "kalan.lesson", "language_version": "0.2",
        "lesson": {"code": lesson_code, "version": 1, "title_key": "unit-1-intro",
                   "estimated_minutes": minutes},
        "curriculum": {"country_pack": country, "grade": level, "program_subject": subject,
                       "primary_competency": competency, "prerequisites": []},
        "pedagogy": {"decision_engine": "learning", "policy_version": POLICY,
                     "objectives": [u["objective"] for u in units]},
        "education": {"system": "formal", "country": country, "curriculum": curriculum,
                      "grade": level, "subject": subject, "competency": competency,
                      "pathway": pathway, "pathway_version": 1, "policy_code": PATHWAY},
        "audience": {"profiles": ["adult", "adolescent"]},
        "messages": messages, "assets": {}, "flow": {"entry": nodes[0]["id"], "nodes": nodes},
        "completion": {"required_competencies": [competency], "evidence_policy": "server_verified",
                       "on_success": "lesson_complete", "on_incomplete": "resume_later"},
        "offline": {"required": True, "maximum_bytes": 0},
    }
    ir = compile_lesson(source)
    return {"status": "needs_review", "publication_allowed": False,
            "mastery_certified": False, "manual_evidence_required": True,
            "source": source, "ir": ir, "preview_html": "".join(preview)}
