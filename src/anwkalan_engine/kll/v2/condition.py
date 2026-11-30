"""Sous-langage sûr des conditions KLL v0.2."""

from .catalogue import FACTS, OPERATORS
from .errors import fail


def validate_condition(condition, path="$.condition"):
    if not isinstance(condition, dict):
        fail("KLL2-E080", path, "Une condition doit être un objet.")
    compounds = [key for key in ("all", "any", "not") if key in condition]
    if compounds:
        if len(compounds) != 1 or len(condition) != 1:
            fail("KLL2-E080", path, "Un seul opérateur logique est autorisé.")
        operator = compounds[0]
        children = condition[operator]
        if operator == "not":
            validate_condition(children, f"{path}.not")
            return
        if not isinstance(children, list) or not children:
            fail("KLL2-E080", path, f"{operator} attend une liste non vide.")
        for index, child in enumerate(children):
            validate_condition(child, f"{path}.{operator}[{index}]")
        return
    if set(condition) != {"fact", "operator", "value"}:
        fail("KLL2-E080", path, "Condition fact/operator/value attendue.")
    if condition["fact"] not in FACTS:
        fail("KLL2-E080", f"{path}.fact", "Fait KLL non autorisé.")
    if condition["operator"] not in OPERATORS:
        fail("KLL2-E080", f"{path}.operator", "Opérateur KLL non autorisé.")


def evaluate_condition(condition, facts):
    if "all" in condition:
        return all(evaluate_condition(item, facts) for item in condition["all"])
    if "any" in condition:
        return any(evaluate_condition(item, facts) for item in condition["any"])
    if "not" in condition:
        return not evaluate_condition(condition["not"], facts)
    actual, expected = facts.get(condition["fact"]), condition["value"]
    operator = condition["operator"]
    if operator == "equals": return actual == expected
    if operator == "not_equals": return actual != expected
    if operator == "greater_than": return actual is not None and actual > expected
    if operator == "greater_or_equal": return actual is not None and actual >= expected
    if operator == "less_than": return actual is not None and actual < expected
    if operator == "less_or_equal": return actual is not None and actual <= expected
    if operator == "contains": return isinstance(actual, (list, tuple, set, str)) and expected in actual
    if operator == "in": return isinstance(expected, (list, tuple, set, str)) and actual in expected
    return False
