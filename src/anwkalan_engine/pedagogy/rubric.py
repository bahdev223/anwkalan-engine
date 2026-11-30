"""Moteur de rubriques pondérées pour réponses ouvertes.

Le modèle IA ne choisit jamais une note libre. Il sélectionne uniquement un
niveau prévalidé pour chaque critère et fournit l'extrait de réponse qui
justifie ce choix. Le moteur transforme ensuite ces niveaux en points.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from decimal import Decimal, InvalidOperation
import re
from typing import Any, Iterable


_ID = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,63}$")
_ALLOWED_CRITERION_KEYS = {
    "id", "label", "max_points", "required", "competency", "levels",
}
_ALLOWED_LEVEL_KEYS = {
    "id", "label", "description", "points", "feedback", "misconception_code",
}
_ALLOWED_JUDGMENT_KEYS = {
    "criterion_id", "level_id", "evidence", "confidence",
}


def _decimal(value: Any, label: str) -> Decimal:
    if isinstance(value, bool):
        raise ValueError(f"{label} invalide.")
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError(f"{label} invalide.") from exc


def _identifier(value: Any, label: str) -> str:
    normalized = str(value or "").strip().lower()
    if not _ID.fullmatch(normalized):
        raise ValueError(f"{label} doit être un identifiant stable en minuscules.")
    return normalized


def _text(value: Any, label: str, *, max_length: int = 500) -> str:
    text = str(value or "").strip()
    if not text:
        raise ValueError(f"{label} est obligatoire.")
    if len(text) > max_length:
        raise ValueError(f"{label} dépasse {max_length} caractères.")
    return text


@dataclass(frozen=True)
class RubricLevel:
    id: str
    label: str
    points: Decimal
    description: str = ""
    feedback: str = ""
    misconception_code: str = ""

    def as_payload(self) -> dict[str, Any]:
        data = asdict(self)
        data["points"] = float(self.points)
        return data


@dataclass(frozen=True)
class RubricCriterion:
    id: str
    label: str
    max_points: Decimal
    levels: tuple[RubricLevel, ...]
    required: bool = True
    competency: str = ""

    def as_payload(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "label": self.label,
            "max_points": float(self.max_points),
            "required": self.required,
            "competency": self.competency,
            "levels": [level.as_payload() for level in self.levels],
        }


@dataclass(frozen=True)
class RubricJudgment:
    criterion_id: str
    level_id: str
    evidence: str
    confidence: float

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> "RubricJudgment":
        if not isinstance(payload, dict):
            raise ValueError("Chaque jugement de rubrique doit être un objet.")
        extras = set(payload) - _ALLOWED_JUDGMENT_KEYS
        if extras:
            raise ValueError(
                "Un jugement ne peut pas attribuer directement une note ou un feedback : "
                + ", ".join(sorted(extras))
            )
        confidence = float(payload.get("confidence", 0))
        if not 0 <= confidence <= 1:
            raise ValueError("La confiance d'un jugement doit être comprise entre 0 et 1.")
        evidence = _text(
            payload.get("evidence"),
            "La preuve textuelle du critère",
            max_length=2000,
        )
        return cls(
            criterion_id=_identifier(payload.get("criterion_id"), "criterion_id"),
            level_id=_identifier(payload.get("level_id"), "level_id"),
            evidence=evidence,
            confidence=confidence,
        )


def normalize_rubric(raw: Iterable[dict[str, Any]]) -> tuple[RubricCriterion, ...]:
    rows = list(raw or ())
    if not 1 <= len(rows) <= 20:
        raise ValueError("Une rubrique doit contenir entre 1 et 20 critères.")

    criteria: list[RubricCriterion] = []
    seen_criteria: set[str] = set()
    total = Decimal("0")

    for raw_criterion in rows:
        if not isinstance(raw_criterion, dict):
            raise ValueError("Chaque critère de rubrique doit être un objet.")
        extras = set(raw_criterion) - _ALLOWED_CRITERION_KEYS
        if extras:
            raise ValueError(
                "Champs de critère inconnus : " + ", ".join(sorted(extras))
            )

        criterion_id = _identifier(raw_criterion.get("id"), "id du critère")
        if criterion_id in seen_criteria:
            raise ValueError(f"Critère dupliqué : {criterion_id}.")
        seen_criteria.add(criterion_id)

        label = _text(raw_criterion.get("label"), "Libellé du critère", max_length=200)
        max_points = _decimal(raw_criterion.get("max_points"), "Maximum du critère")
        if max_points <= 0 or max_points > 100:
            raise ValueError("Le maximum d'un critère doit être > 0 et <= 100.")

        raw_levels = raw_criterion.get("levels")
        if not isinstance(raw_levels, list) or not 2 <= len(raw_levels) <= 8:
            raise ValueError(
                f"Le critère {criterion_id} doit définir entre 2 et 8 niveaux."
            )

        levels: list[RubricLevel] = []
        seen_levels: set[str] = set()
        point_values: set[Decimal] = set()
        for raw_level in raw_levels:
            if not isinstance(raw_level, dict):
                raise ValueError(f"Niveau invalide pour {criterion_id}.")
            extras = set(raw_level) - _ALLOWED_LEVEL_KEYS
            if extras:
                raise ValueError(
                    f"Champs de niveau inconnus pour {criterion_id} : "
                    + ", ".join(sorted(extras))
                )
            level_id = _identifier(raw_level.get("id"), "id du niveau")
            if level_id in seen_levels:
                raise ValueError(f"Niveau dupliqué {criterion_id}.{level_id}.")
            seen_levels.add(level_id)

            points = _decimal(raw_level.get("points"), "Points du niveau")
            if points < 0 or points > max_points:
                raise ValueError(
                    f"Les points de {criterion_id}.{level_id} dépassent le barème."
                )
            if points in point_values:
                raise ValueError(
                    f"Deux niveaux de {criterion_id} ne peuvent pas avoir les mêmes points."
                )
            point_values.add(points)

            misconception = str(raw_level.get("misconception_code") or "").strip().upper()
            if misconception and (
                len(misconception) > 96
                or not re.fullmatch(r"[A-Z0-9_.-]+", misconception)
            ):
                raise ValueError(
                    f"Code d'erreur invalide pour {criterion_id}.{level_id}."
                )

            levels.append(
                RubricLevel(
                    id=level_id,
                    label=_text(raw_level.get("label"), "Libellé du niveau", max_length=160),
                    points=points,
                    description=str(raw_level.get("description") or "").strip()[:1000],
                    feedback=str(raw_level.get("feedback") or "").strip()[:1000],
                    misconception_code=misconception,
                )
            )

        if Decimal("0") not in point_values or max_points not in point_values:
            raise ValueError(
                f"Le critère {criterion_id} doit contenir un niveau à 0 et un niveau à {max_points}."
            )

        criteria.append(
            RubricCriterion(
                id=criterion_id,
                label=label,
                max_points=max_points,
                levels=tuple(sorted(levels, key=lambda level: level.points)),
                required=bool(raw_criterion.get("required", True)),
                competency=str(raw_criterion.get("competency") or "").strip()[:128],
            )
        )
        total += max_points

    if total > 1000:
        raise ValueError("Le total d'une rubrique ne peut pas dépasser 1000 points.")
    return tuple(criteria)


def validate_rubric(raw: Iterable[dict[str, Any]]) -> None:
    normalize_rubric(raw)


class RubricEngine:
    """Transforme des niveaux observés en EvaluationResult canonique."""

    def evaluate(
        self,
        *,
        spec,
        judgments: Iterable[dict[str, Any] | RubricJudgment],
        observed: Any = None,
        measured_by: str = "rubric",
    ):
        from .evaluation import EvaluationResult

        criteria = normalize_rubric(spec.rubric)
        by_id = {criterion.id: criterion for criterion in criteria}
        parsed: dict[str, RubricJudgment] = {}

        for raw in judgments:
            judgment = raw if isinstance(raw, RubricJudgment) else RubricJudgment.from_payload(raw)
            if judgment.criterion_id not in by_id:
                raise ValueError(
                    f"Le jugement cible un critère absent : {judgment.criterion_id}."
                )
            if judgment.criterion_id in parsed:
                raise ValueError(
                    f"Le critère {judgment.criterion_id} a été évalué deux fois."
                )
            parsed[judgment.criterion_id] = judgment

        details: list[dict[str, Any]] = []
        misconceptions: list[str] = []
        competency_evidence: list[dict[str, Any]] = []
        total_points = Decimal("0")
        max_points = sum((criterion.max_points for criterion in criteria), Decimal("0"))
        confidence_values: list[float] = []
        missing_required: list[str] = []

        for criterion in criteria:
            judgment = parsed.get(criterion.id)
            if judgment is None:
                if criterion.required:
                    missing_required.append(criterion.id)
                details.append(
                    {
                        "id": criterion.id,
                        "label": criterion.label,
                        "status": "missing",
                        "points": 0.0,
                        "max_points": float(criterion.max_points),
                        "competency": criterion.competency,
                    }
                )
                continue

            level = next(
                (item for item in criterion.levels if item.id == judgment.level_id),
                None,
            )
            if level is None:
                raise ValueError(
                    f"Niveau {judgment.level_id} absent du critère {criterion.id}."
                )

            total_points += level.points
            confidence_values.append(judgment.confidence)
            if level.misconception_code:
                misconceptions.append(level.misconception_code)

            detail = {
                "id": criterion.id,
                "label": criterion.label,
                "status": "scored",
                "level_id": level.id,
                "level_label": level.label,
                "points": float(level.points),
                "max_points": float(criterion.max_points),
                "evidence": judgment.evidence,
                "confidence": judgment.confidence,
                "feedback": level.feedback,
                "misconception_code": level.misconception_code,
                "competency": criterion.competency,
            }
            details.append(detail)

            if criterion.competency:
                competency_evidence.append(
                    {
                        "competency": criterion.competency,
                        "criterion_id": criterion.id,
                        "score": float(level.points / criterion.max_points),
                        "confidence": judgment.confidence,
                        "policy": spec.mastery_evidence_policy,
                    }
                )

        complete = not missing_required
        confidence = min(confidence_values) if confidence_values else 0.0
        confidence_ok = (
            measured_by in {"human", "human_review"}
            or confidence >= float(spec.minimum_confidence)
        )
        ratio = float(total_points / max_points) if max_points else 0.0
        passed = complete and confidence_ok and ratio >= float(spec.pass_score_ratio)

        if not complete or not confidence_ok:
            status = "review_needed"
            competency_evidence = []
        else:
            status = "passed" if passed else "failed"

        weakest = sorted(
            (
                item for item in details
                if item.get("status") == "scored" and item.get("max_points")
            ),
            key=lambda item: item["points"] / item["max_points"],
        )
        feedback = ""
        if weakest:
            feedback = weakest[0].get("feedback") or (
                f"Critère à retravailler : {weakest[0]['label']}."
            )

        return EvaluationResult(
            passed=passed,
            score=float(total_points),
            max_score=float(max_points),
            expected={
                "rubric": [criterion.as_payload() for criterion in criteria],
                "pass_score_ratio": float(spec.pass_score_ratio),
            },
            observed=observed,
            measured_by=measured_by,
            status=status,
            confidence=confidence,
            criteria=tuple(details),
            misconceptions=tuple(dict.fromkeys(misconceptions)),
            competency_evidence=tuple(competency_evidence),
            feedback=feedback,
            response_mode=spec.response_mode,
            evaluation_mode=spec.evaluation_mode,
        )
