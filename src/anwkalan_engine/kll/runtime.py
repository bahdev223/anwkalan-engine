"""Runtime Python de référence de la Lesson IR KLL."""

from copy import deepcopy
from dataclasses import dataclass, field

from .integrity import verify_ir_integrity


class KLLRuntimeError(ValueError):
    pass


def _compare(actual, operator, expected):
    if operator == "eq":
        return actual == expected
    if operator == "ne":
        return actual != expected
    if operator == "gt":
        return float(actual) > float(expected)
    if operator == "gte":
        return float(actual) >= float(expected)
    if operator == "lt":
        return float(actual) < float(expected)
    if operator == "lte":
        return float(actual) <= float(expected)
    if operator == "in":
        return isinstance(expected, list) and actual in expected
    raise KLLRuntimeError(f"Opérateur KLL interdit : {operator}")


def next_node(ir, current_id, event=None, state=None):
    """Résout une transition sans modifier l'IR ni attribuer de maîtrise."""

    event = event or {}
    state = state or {}
    node = ir.get("nodes", {}).get(current_id)
    if node is None:
        raise KLLRuntimeError(f"Nœud KLL inconnu : {current_id}")
    if node.get("op") == "COMPLETE":
        return None
    error = event.get("error")
    if error and node.get("on_error"):
        return node["on_error"].get(error, node["on_error"].get("default"))
    status = event.get("status")
    if status and node.get("evaluate", {}).get(status):
        return node["evaluate"][status]
    for branch in node.get("branch", []):
        if "else" in branch:
            return branch["else"]
        if _compare(state.get(branch["variable"]), branch["operator"], branch.get("value")):
            return branch["goto"]
    return node.get("next")


@dataclass
class KLLRuntime:
    """Petit automate de référence utilisé pour la parité Web/offline."""

    ir: dict
    state: dict = field(default_factory=dict)

    def __post_init__(self):
        if not verify_ir_integrity(self.ir):
            raise KLLRuntimeError("Empreinte Lesson IR invalide.")
        self.ir = deepcopy(self.ir)
        self.current = self.ir["entry"]

    @property
    def node(self):
        return deepcopy(self.ir["nodes"][self.current])

    def advance(self, event=None, state=None):
        merged = {**self.state, **(state or {})}
        destination = next_node(self.ir, self.current, event, merged)
        if destination is not None:
            self.current = destination
        self.state = merged
        return destination
