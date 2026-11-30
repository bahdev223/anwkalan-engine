"""Runtime pur KLL v0.2 ; aucune décision de maîtrise n'y est prise."""

from copy import deepcopy

from ..integrity import verify_ir_integrity
from .catalogue import CLIENT_FACTS, DEVICE_FACTS, SERVER_FACTS, SESSION_FACTS
from .condition import evaluate_condition


class KLLV2RuntimeError(ValueError):
    pass


TRUSTED_FACTS = SERVER_FACTS | SESSION_FACTS | DEVICE_FACTS


def _trusted(values):
    values = values or {}
    unknown = set(values) - TRUSTED_FACTS
    if unknown:
        raise KLLV2RuntimeError("Faits privilégiés inconnus : " + ", ".join(sorted(unknown)))
    return deepcopy(values)


def initial_state(ir, *, trusted_facts=None):
    if ir.get("schema_version") != "kalan.lesson.ir.v2" or not verify_ir_integrity(ir):
        raise KLLV2RuntimeError("Lesson IR v2 absente, incompatible ou altérée.")
    return {
        "current_node": ir["entry"], "completed": False, "checkpoint": None,
        "repeat_counts": {}, "history": [], "trusted_facts": _trusted(trusted_facts),
    }


def refresh_trusted_facts(state, facts):
    updated = deepcopy(state)
    updated["trusted_facts"].update(_trusted(facts))
    return updated


def _event_facts(event):
    facts = event.get("facts", {})
    if not isinstance(facts, dict):
        raise KLLV2RuntimeError("Les faits d'activité doivent être un objet.")
    protected = set(facts) - CLIENT_FACTS
    if protected:
        raise KLLV2RuntimeError(
            "Une activité ne peut pas fournir de faits privilégiés : "
            + ", ".join(sorted(protected))
        )
    return facts


def _route(node, facts):
    fallback = None
    for route in node.get("routes", []):
        if "when" in route and evaluate_condition(route["when"], facts):
            return route["goto"]
        if "otherwise" in route:
            fallback = route["otherwise"]["goto"]
    return fallback or node.get("next")


def step_runtime(ir, state, event):
    if not verify_ir_integrity(ir):
        raise KLLV2RuntimeError("Lesson IR altérée.")
    if state["completed"]:
        return {"state": deepcopy(state), "effect": {"kind": "already_completed"}}
    next_state = deepcopy(state)
    node = ir["nodes"].get(state["current_node"])
    if node is None:
        raise KLLV2RuntimeError("Nœud courant introuvable.")
    instruction, event_type = node["instruction"], event.get("type")
    client_facts = _event_facts(event)
    facts = {**state.get("trusted_facts", {}), **client_facts}
    effect = {"kind": instruction.lower(), "node": node["id"]}
    destination = None

    if instruction in {"SHOW", "PLAY", "CHECKPOINT", "WAIT"}:
        if event_type != "CONTINUE":
            raise KLLV2RuntimeError(f"{instruction} attend CONTINUE.")
        if instruction == "CHECKPOINT":
            next_state["checkpoint"] = deepcopy(node["save"])
        destination = node["next"]
    elif instruction in {"DO", "ASK"}:
        if event_type != "RESULT":
            raise KLLV2RuntimeError(f"{instruction} attend RESULT.")
        effect["facts"] = deepcopy(client_facts)
        destination = _route(node, facts)
    elif instruction == "EVALUATE":
        if event_type != "RESULT":
            raise KLLV2RuntimeError("EVALUATE attend RESULT.")
        effect.update({
            "kind": "decision_required", "delegate": "learning",
            "competency": node["competency"], "evidence_role": node["evidence_role"],
            "facts": deepcopy(client_facts),
        })
        destination = node["next"]
    elif instruction == "BRANCH":
        if event_type != "CONTINUE":
            raise KLLV2RuntimeError("BRANCH attend CONTINUE.")
        destination = _route(node, facts)
    elif instruction == "REMEDIATE":
        if event_type not in {"CONTINUE", "DECISION"}:
            raise KLLV2RuntimeError("REMEDIATE attend CONTINUE ou DECISION.")
        strategy = event.get("strategy")
        if strategy is not None and strategy not in node["allowed_strategies"]:
            raise KLLV2RuntimeError("Stratégie de remédiation non autorisée.")
        effect["allowed_strategies"] = deepcopy(node["allowed_strategies"])
        if strategy is not None:
            effect["strategy"] = strategy
        destination = node["return_to"]
    elif instruction == "REPEAT":
        if event_type != "CONTINUE":
            raise KLLV2RuntimeError("REPEAT attend CONTINUE.")
        count = next_state["repeat_counts"].get(node["id"], 0) + 1
        next_state["repeat_counts"][node["id"]] = count
        destination = node["target"] if count <= node["maximum"] else node["next"]
    elif instruction == "COMPLETE":
        if event_type != "CONTINUE":
            raise KLLV2RuntimeError("COMPLETE attend CONTINUE.")
        next_state["completed"] = True
        effect["result"] = node["result"]
    else:
        raise KLLV2RuntimeError(f"Instruction non exécutable : {instruction}.")

    if destination:
        next_state["current_node"] = destination
    next_state["history"].append({
        "node": node["id"], "event": event_type, "destination": destination,
    })
    return {"state": next_state, "effect": effect}
