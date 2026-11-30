"""Évaluateur mathématique V1 sans dépendance LLM.

Il couvre les nombres, fractions, radicaux numériques, expressions polynomiales
simples et équations polynomiales. Les étapes d'une copie sont vérifiées lorsque le
corrigé fournit des expressions contrôlables ; le modèle Vision ne fournit
jamais la note.
"""

from __future__ import annotations

import ast
from fractions import Fraction
import re
from typing import Any

from .assessment import assessment_spec_for
from .evaluation import EvaluationResult
from .numeric_radicals import NumericRadicalError, parse_numeric_radicals


class MathExpressionError(ValueError):
    pass


Polynomial = dict[tuple[tuple[str, int], ...], Fraction]
_MAX_DEGREE = 8
_SUPERSCRIPTS = str.maketrans({"²": "^2", "³": "^3"})


def _clean(value: Any) -> str:
    text = str(value or "").strip().translate(_SUPERSCRIPTS)
    text = (
        text.replace("−", "-")
        .replace("–", "-")
        .replace("×", "*")
        .replace("·", "*")
        .replace("÷", "/")
        .replace("^", "**")
        .replace(",", ".")
    )
    text = re.sub(r"\s+", "", text)
    text = re.sub(r"(?<=\d)(?=[A-Za-z(])", "*", text)
    text = re.sub(r"(?<=[A-Za-z)])(?=\d|[A-Za-z(])", "*", text)
    return text


def _mono(mapping: dict[str, int]) -> tuple[tuple[str, int], ...]:
    return tuple(sorted((name, power) for name, power in mapping.items() if power))


def _add(left: Polynomial, right: Polynomial, sign: int = 1) -> Polynomial:
    result = dict(left)
    for key, value in right.items():
        result[key] = result.get(key, Fraction(0)) + sign * value
        if result[key] == 0:
            result.pop(key)
    return result


def _mul(left: Polynomial, right: Polynomial) -> Polynomial:
    result: Polynomial = {}
    for left_key, left_value in left.items():
        for right_key, right_value in right.items():
            powers: dict[str, int] = {}
            for name, power in left_key + right_key:
                powers[name] = powers.get(name, 0) + power
                if powers[name] > _MAX_DEGREE:
                    raise MathExpressionError("Expression trop complexe.")
            key = _mono(powers)
            result[key] = result.get(key, Fraction(0)) + left_value * right_value
    return {key: value for key, value in result.items() if value}


def _pow(base: Polynomial, exponent: int) -> Polynomial:
    if exponent < 0 or exponent > _MAX_DEGREE:
        raise MathExpressionError("Puissance non prise en charge.")
    result: Polynomial = {(): Fraction(1)}
    for _ in range(exponent):
        result = _mul(result, base)
    return result


def _constant(poly: Polynomial) -> Fraction | None:
    if not poly:
        return Fraction(0)
    if set(poly) == {()}:
        return poly[()]
    return None


def _from_ast(node: ast.AST) -> Polynomial:
    if isinstance(node, ast.Expression):
        return _from_ast(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return {(): Fraction(str(node.value))}
    if isinstance(node, ast.Name) and re.fullmatch(r"[A-Za-z]", node.id):
        return {((node.id.lower(), 1),): Fraction(1)}
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        value = _from_ast(node.operand)
        return value if isinstance(node.op, ast.UAdd) else {k: -v for k, v in value.items()}
    if isinstance(node, ast.BinOp):
        left = _from_ast(node.left)
        right = _from_ast(node.right)
        if isinstance(node.op, ast.Add):
            return _add(left, right)
        if isinstance(node.op, ast.Sub):
            return _add(left, right, -1)
        if isinstance(node.op, ast.Mult):
            return _mul(left, right)
        if isinstance(node.op, ast.Div):
            divisor = _constant(right)
            if divisor in (None, 0):
                raise MathExpressionError("Division symbolique non prise en charge.")
            return {key: value / divisor for key, value in left.items()}
        if isinstance(node.op, ast.Pow):
            exponent = _constant(right)
            if exponent is None or exponent.denominator != 1:
                raise MathExpressionError("Puissance non entière.")
            return _pow(left, int(exponent))
    raise MathExpressionError("Expression mathématique non prise en charge.")


def _parse_expression(value: Any) -> Polynomial:
    text = _clean(value)
    if not text:
        raise MathExpressionError("Expression vide.")
    try:
        tree = ast.parse(text, mode="eval")
    except SyntaxError as exc:
        raise MathExpressionError("Expression illisible.") from exc
    return _from_ast(tree)


def _normalize_equation(poly: Polynomial) -> Polynomial:
    if not poly:
        return {}
    first_key = sorted(poly)[0]
    pivot = poly[first_key]
    if pivot == 0:
        return poly
    normalized = {key: value / pivot for key, value in poly.items()}
    # x-2 et -x+2 décrivent la même équation.
    first = normalized[sorted(normalized)[0]]
    if first < 0:
        normalized = {key: -value for key, value in normalized.items()}
    return normalized


def equivalent_math(left: Any, right: Any, *, allow_text_fallback: bool = True) -> bool:
    """Équivalence mathématique V1. Disable legacy text fallback for strict callers."""

    left_text = "" if left is None else str(left).strip()
    right_text = "" if right is None else str(right).strip()
    if not left_text or not right_text:
        return False

    # Strict callers must not interpret a named function as a product of
    # single-letter variables through the historical implicit multiplication.
    if not allow_text_fallback:
        for text in (left_text, right_text):
            without_radicals = re.sub(r"(?i)(?<![A-Za-z])sqrt\s*\(", "(", text)
            if re.search(r"[A-Za-z]{2,}\s*\(", without_radicals):
                return False

    if any("√" in text or "sqrt" in text.lower() for text in (left_text, right_text)):
        try:
            return parse_numeric_radicals(left_text) == parse_numeric_radicals(right_text)
        except NumericRadicalError:
            # Unsupported domains/oversized inputs are not validated by text equality.
            return False

    try:
        if "=" in left_text or "=" in right_text:
            if left_text.count("=") != 1 or right_text.count("=") != 1:
                return False
            ll, lr = left_text.split("=", 1)
            rl, rr = right_text.split("=", 1)
            left_poly = _add(_parse_expression(ll), _parse_expression(lr), -1)
            right_poly = _add(_parse_expression(rl), _parse_expression(rr), -1)
            return _normalize_equation(left_poly) == _normalize_equation(right_poly)
        return _parse_expression(left_text) == _parse_expression(right_text)
    except MathExpressionError:
        return allow_text_fallback and _clean(left_text).lower() == _clean(right_text).lower()


def _step_expression(step: Any) -> str:
    if isinstance(step, dict):
        for key in ("expression", "answer", "text"):
            value = str(step.get(key) or "").strip()
            if value:
                return value
        return ""
    return str(step or "").strip()


def _is_math_step(text: str) -> bool:
    # Even a prose prefix must not hide a changed operator in a formula.
    if re.search(r"[=+*/^√×÷−-]", text) or "sqrt" in text.lower():
        return True
    # _clean treats adjacent letters as products; exclude prose before parsing.
    if re.search(r"[A-Za-zÀ-ÿ]{3,}", text) or text.count("=") > 1:
        return False
    try:
        for expression in text.split("="):
            _parse_expression(expression)
        return True
    except MathExpressionError:
        return False


def _step_matches(expected: str, observed: str) -> bool:
    if equivalent_math(expected, observed):
        return True
    if _is_math_step(expected) or _is_math_step(observed):
        return False
    expected_words = set(re.findall(r"[a-zà-ÿ0-9]+", expected.lower()))
    observed_words = set(re.findall(r"[a-zà-ÿ0-9]+", observed.lower()))
    if len(expected_words) < 3:
        return False
    return len(expected_words & observed_words) / len(expected_words) >= 0.8


def evaluate_math_work(
    exercise,
    *,
    final_answer: Any,
    observed_steps: tuple[Any, ...] | list[Any] = (),
    observed: Any = None,
    confidence: float = 1.0,
    measured_by: str = "server_math",
) -> EvaluationResult:
    spec = assessment_spec_for(exercise)
    solution = getattr(exercise, "solution", None)
    if solution is None or not str(solution.solution or "").strip():
        return EvaluationResult(
            passed=False,
            score=0,
            max_score=1,
            expected=None,
            observed=observed,
            measured_by=measured_by,
            status="review_needed",
            confidence=confidence,
            feedback="Aucun corrigé mathématique validé n'est disponible.",
            response_mode=spec.response_mode,
            evaluation_mode=spec.evaluation_mode,
        )

    if confidence < float(spec.minimum_confidence):
        return EvaluationResult(
            passed=False,
            score=0,
            max_score=1,
            expected=None,
            observed=observed,
            measured_by=measured_by,
            status="review_needed",
            confidence=confidence,
            detected_steps=tuple(observed_steps),
            feedback="La copie n'est pas assez lisible pour produire une correction fiable.",
            response_mode=spec.response_mode,
            evaluation_mode=spec.evaluation_mode,
        )

    expected_answer = str(solution.solution).strip()
    final_ok = equivalent_math(final_answer, expected_answer)

    expected_steps = list(spec.expected_steps or solution.steps or [])
    observed_texts = [_step_expression(step) for step in observed_steps]
    observed_texts = [text for text in observed_texts if text]

    checkable: list[tuple[str, bool]] = []
    remaining_observed = list(observed_texts)
    for raw in expected_steps:
        expected = _step_expression(raw)
        if not expected:
            continue
        match_index = next((
            index for index, observed_step in enumerate(remaining_observed)
            if _step_matches(expected, observed_step)
        ), None)
        matched = match_index is not None
        if matched:
            remaining_observed.pop(match_index)
        checkable.append((expected, matched))

    if checkable:
        method_ratio = sum(1 for _step, matched in checkable if matched) / len(checkable)
        score = round(0.65 * (1.0 if final_ok else 0.0) + 0.35 * method_ratio, 3)
    else:
        method_ratio = None
        score = 1.0 if final_ok else 0.0

    misconceptions: list[str] = []
    if not final_ok:
        if checkable and any(matched for _step, matched in checkable):
            misconceptions.append("MATH_ARITHMETIC_SLIP")
        else:
            misconceptions.append("MATH_FINAL_ANSWER_WRONG")
    if checkable and any(not matched for _step, matched in checkable):
        misconceptions.append("MATH_METHOD_STEP_MISSING")

    passed = final_ok and score >= float(spec.pass_score_ratio)
    criteria = [
        {
            "id": "final_answer",
            "label": "Résultat final",
            "status": "scored",
            "points": 1.0 if final_ok else 0.0,
            "max_points": 1.0,
        }
    ]
    if method_ratio is not None:
        criteria.append(
            {
                "id": "method",
                "label": "Démarche",
                "status": "scored",
                "points": round(method_ratio, 3),
                "max_points": 1.0,
                "missing_steps": [
                    expected for expected, matched in checkable if not matched
                ],
            }
        )

    if passed:
        feedback = str(solution.explanation or "").strip() or "La démarche et le résultat sont cohérents."
    elif "MATH_ARITHMETIC_SLIP" in misconceptions:
        feedback = "Ta méthode contient des éléments corrects, mais le résultat final diverge. Vérifie le calcul à partir de la dernière étape correcte."
    elif "MATH_METHOD_STEP_MISSING" in misconceptions:
        feedback = "Le résultat ne suffit pas encore à prouver toute la démarche. Reprends les étapes manquantes."
    else:
        feedback = "Reprends la méthode étape par étape avant de recalculer le résultat."

    return EvaluationResult(
        passed=passed,
        score=score,
        max_score=1.0,
        expected={"answer": expected_answer, "steps": expected_steps},
        observed=observed if observed is not None else final_answer,
        measured_by=measured_by,
        status="passed" if passed else "failed",
        confidence=confidence,
        criteria=tuple(criteria),
        detected_steps=tuple(observed_steps),
        misconceptions=tuple(dict.fromkeys(misconceptions)),
        feedback=feedback,
        response_mode=spec.response_mode,
        evaluation_mode=spec.evaluation_mode,
        competency_evidence=(
            (
                {
                    "competency": str(exercise.competency_id),
                    "score": score,
                    "confidence": confidence,
                    "policy": spec.mastery_evidence_policy,
                },
            )
            if getattr(exercise, "competency_id", None)
            else ()
        ),
    )

