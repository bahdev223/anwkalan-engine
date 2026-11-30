"""Évaluation serveur des preuves fines et codes d'erreur stables."""

from dataclasses import asdict, dataclass
from enum import StrEnum
from typing import Any

from .assessment import assessment_spec_for


class MisconceptionCode(StrEnum):
    COUNT_SKIPPED_OBJECT = "COUNT_SKIPPED_OBJECT"
    COUNT_DUPLICATED_OBJECT = "COUNT_DUPLICATED_OBJECT"
    WRONG_COUNT = "WRONG_COUNT"


@dataclass(frozen=True)
class EvaluationResult:
    """Résultat canonique produit par tous les évaluateurs.

    Les six premiers champs restent compatibles avec le moteur existant.
    Les champs V2 portent la preuve détaillée nécessaire aux rubriques,
    copies photographiées et futures évaluations multimodales.
    """

    passed: bool
    score: float
    expected: Any
    observed: Any
    misconception_code: str = ""
    measured_by: str = "server"
    status: str = ""
    max_score: float = 1.0
    confidence: float = 1.0
    criteria: tuple[dict[str, Any], ...] = ()
    detected_steps: tuple[Any, ...] = ()
    misconceptions: tuple[str, ...] = ()
    competency_evidence: tuple[dict[str, Any], ...] = ()
    feedback: str = ""
    response_mode: str = ""
    evaluation_mode: str = ""

    def __post_init__(self):
        if not 0 <= float(self.score) <= float(self.max_score):
            raise ValueError("Le score doit rester compris entre 0 et le score maximal.")
        if not 0 <= float(self.confidence) <= 1:
            raise ValueError("La confiance d'évaluation doit rester comprise entre 0 et 1.")
        if not self.status:
            object.__setattr__(self, "status", "passed" if self.passed else "failed")
        if self.misconception_code and not self.misconceptions:
            object.__setattr__(
                self,
                "misconceptions",
                (str(self.misconception_code),),
            )

    @property
    def score_ratio(self) -> float:
        if float(self.max_score) <= 0:
            return 0.0
        return round(float(self.score) / float(self.max_score), 6)

    def as_payload(self):
        payload = asdict(self)
        payload["score_ratio"] = self.score_ratio
        return payload


def _integer(value: Any):
    words = {
        "zéro": 0, "zero": 0, "un": 1, "une": 1, "deux": 2,
        "trois": 3, "quatre": 4, "cinq": 5, "six": 6,
        "sept": 7, "huit": 8, "neuf": 9, "dix": 10,
    }
    normalized = str(value).strip().lower()
    if normalized in words:
        return words[normalized]
    try:
        return int(normalized)
    except (TypeError, ValueError):
        return None


def evaluate_activity_attempt(activity, input_data):
    """Évalue les capabilities que le serveur sait vérifier sans ambiguïté.

    None signifie que l'évaluateur spécialisé ne s'applique pas ; le
    chemin historique reste alors responsable de cette activité.
    """

    content = activity.content or {}
    assessment = assessment_spec_for(activity)

    if content.get("capability") == "match":
        config = content.get("config") or {}
        pairs = config.get("pairs")
        if not isinstance(pairs, list) or not 2 <= len(pairs) <= 8 or any(
            not isinstance(pair, dict)
            or not isinstance(pair.get("left"), str)
            or not isinstance(pair.get("right"), str)
            for pair in pairs
        ):
            raise ValueError("Contrat d’association incomplet.")
        mapping = {pair["left"]: pair["right"] for pair in pairs}
        expected = "|".join(f"{left}>{mapping[left]}" for left in sorted(mapping))
        observed = (
            (input_data or {}).get("answer")
            if isinstance(input_data, dict)
            else None
        )
        if isinstance(observed, dict) and all(
            isinstance(k, str) and isinstance(v, str)
            for k, v in observed.items()
        ):
            observed = "|".join(
                f"{left}>{observed[left]}" for left in sorted(observed)
            )
        passed = (
            isinstance(observed, str)
            and observed.strip().lower() == expected.strip().lower()
        )
        return EvaluationResult(
            passed=passed,
            score=1.0 if passed else 0.0,
            expected=expected,
            observed=observed,
            misconception_code="" if passed else "WRONG_ASSOCIATION",
            response_mode=assessment.response_mode,
            evaluation_mode=assessment.evaluation_mode,
        )

    if content.get("capability") != "count_objects":
        return None

    config = content.get("config") or {}
    expected = _integer(config.get("quantity", content.get("expected_answer")))
    if expected is None:
        return None

    evidence = input_data or {}
    observed = _integer(evidence.get("answer", evidence.get("text")))
    touched = evidence.get("counted_object_ids")
    touched = [str(item) for item in touched] if isinstance(touched, list) else []
    unique = len(set(touched))
    duplicated = len(touched) != unique

    misconception = ""
    if duplicated:
        misconception = MisconceptionCode.COUNT_DUPLICATED_OBJECT.value
    elif touched and unique < expected:
        misconception = MisconceptionCode.COUNT_SKIPPED_OBJECT.value
    elif observed != expected:
        misconception = MisconceptionCode.WRONG_COUNT.value

    touched_valid = not touched or (not duplicated and unique == expected)
    passed = observed == expected and touched_valid
    if touched:
        score = min(1.0, unique / max(1, expected)) if not passed else 1.0
    else:
        score = 1.0 if passed else 0.0

    detected_steps = tuple(
        {"object_id": object_id, "position": index + 1}
        for index, object_id in enumerate(touched)
    )
    return EvaluationResult(
        passed=passed,
        score=round(score, 3),
        expected=expected,
        observed=observed,
        misconception_code=misconception,
        detected_steps=detected_steps,
        response_mode=assessment.response_mode,
        evaluation_mode=assessment.evaluation_mode,
    )
