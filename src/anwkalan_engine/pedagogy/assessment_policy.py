"""Politique centrale de choix de modalité d'évaluation.

Le moteur ne crée jamais une modalité qui n'existe pas dans la banque. Il
classe uniquement des exercices/activités déjà validés, à partir du contexte
pédagogique et des capacités réelles de l'appareil.
"""

from dataclasses import asdict, dataclass
from typing import Any, Iterable

from .assessment import (
    AssessmentSpec,
    EvaluationMode,
    EvidenceKind,
    MasteryEvidencePolicy,
    ResponseMode,
    assessment_spec_for,
    requires_process_evidence,
)


_NETWORK_EVALUATORS = {
    EvaluationMode.VISION,
    EvaluationMode.RUBRIC,
    EvaluationMode.SPEECH,
    EvaluationMode.AI_ASSISTED,
    EvaluationMode.AI_THEN_HUMAN,
}
_ASSESSMENT_PHASES = {"mini_assessment", "exam"}
_PRACTICE_PHASES = {"practice", "guided_practice", "independent_practice"}


@dataclass(frozen=True)
class AssessmentCandidate:
    source_id: int
    spec: AssessmentSpec

    @classmethod
    def from_source(cls, source: Any) -> "AssessmentCandidate":
        source_id = getattr(source, "pk", None)
        if source_id is None:
            source_id = getattr(source, "id", None)
        if source_id is None:
            raise ValueError("Une modalité candidate doit avoir un identifiant stable.")
        return cls(source_id=int(source_id), spec=assessment_spec_for(source))


@dataclass(frozen=True)
class AssessmentContext:
    phase: str = "practice"
    required_evidence_kind: str = ""
    mastery: float = 0.0
    confidence: float = 0.0
    consecutive_failures: int = 0
    current_response_mode: str = ""
    available_seconds: int | None = None
    offline: bool = False
    camera_available: bool = True
    microphone_available: bool = True
    allow_deferred_correction: bool = True

    def __post_init__(self):
        phase = str(self.phase).strip().lower()
        if phase not in _PRACTICE_PHASES | _ASSESSMENT_PHASES:
            raise ValueError(f"Phase d'évaluation inconnue : {self.phase}.")
        object.__setattr__(self, "phase", phase)
        if self.required_evidence_kind:
            EvidenceKind(self.required_evidence_kind)
        if not 0 <= float(self.mastery) <= 1:
            raise ValueError("La maîtrise doit rester comprise entre 0 et 1.")
        if not 0 <= float(self.confidence) <= 1:
            raise ValueError("La confiance doit rester comprise entre 0 et 1.")
        if int(self.consecutive_failures) < 0:
            raise ValueError("Le nombre d'échecs consécutifs ne peut pas être négatif.")
        if self.available_seconds is not None and int(self.available_seconds) <= 0:
            raise ValueError("Le temps disponible doit être strictement positif.")


@dataclass(frozen=True)
class AssessmentDecision:
    source_id: int
    response_mode: str
    evaluation_mode: str
    evidence_kind: str
    reason_code: str
    reason: str
    deferred_correction: bool = False

    def as_payload(self):
        return asdict(self)


class AssessmentPolicyEngine:
    """Choisit une modalité déjà publiée sans dégrader la preuve exigée."""

    @staticmethod
    def _requires_network(spec: AssessmentSpec) -> bool:
        return spec.evaluation_mode in _NETWORK_EVALUATORS

    @staticmethod
    def _device_allows(spec: AssessmentSpec, context: AssessmentContext) -> bool:
        if spec.response_mode == ResponseMode.PHOTO and not context.camera_available:
            return False
        if spec.response_mode == ResponseMode.AUDIO and not context.microphone_available:
            return False
        return True

    def _eligible(
        self,
        candidate: AssessmentCandidate,
        context: AssessmentContext,
    ) -> tuple[bool, bool]:
        spec = candidate.spec

        if (
            context.required_evidence_kind
            and spec.evidence_kind != context.required_evidence_kind
        ):
            return False, False

        if not self._device_allows(spec, context):
            return False, False

        if (
            context.phase in _ASSESSMENT_PHASES
            and spec.mastery_evidence_policy == MasteryEvidencePolicy.NONE
        ):
            return False, False

        deferred = context.offline and self._requires_network(spec)
        if deferred and not context.allow_deferred_correction:
            return False, False

        return True, deferred

    @staticmethod
    def _target_difficulty(context: AssessmentContext) -> int:
        if context.mastery < 0.4:
            return 1
        if context.mastery < 0.75:
            return 2
        return 3

    def _score(
        self,
        candidate: AssessmentCandidate,
        context: AssessmentContext,
        deferred: bool,
    ) -> float:
        spec = candidate.spec
        score = 0.0

        if context.required_evidence_kind:
            score += 100.0

        target_difficulty = self._target_difficulty(context)
        score += 12.0 - abs(spec.difficulty - target_difficulty) * 5.0

        if context.phase in _ASSESSMENT_PHASES:
            if spec.mastery_evidence_policy == MasteryEvidencePolicy.VERIFIED:
                score += 35.0
            elif spec.mastery_evidence_policy == MasteryEvidencePolicy.PROVISIONAL:
                score += 10.0
            if requires_process_evidence(spec):
                score += 20.0
        else:
            if (
                context.consecutive_failures == 0
                and context.confidence < 0.5
                and spec.evaluation_mode
                in {EvaluationMode.DETERMINISTIC, EvaluationMode.NUMERIC}
            ):
                score += 16.0
            if context.mastery >= 0.7 and requires_process_evidence(spec):
                score += 16.0

        if (
            context.consecutive_failures >= 2
            and context.current_response_mode
            and spec.response_mode != context.current_response_mode
        ):
            score += 30.0

        if context.available_seconds is not None:
            duration = spec.expected_duration_seconds
            if duration is None:
                score += 1.0
            elif duration <= context.available_seconds:
                score += 12.0
                remaining = context.available_seconds - duration
                score += max(0.0, 4.0 - remaining / max(60.0, context.available_seconds))
            else:
                score -= 25.0 + (duration - context.available_seconds) / 60.0

        if deferred:
            score -= 8.0

        return score

    @staticmethod
    def _reason(
        candidate: AssessmentCandidate,
        context: AssessmentContext,
    ) -> tuple[str, str]:
        spec = candidate.spec
        if context.required_evidence_kind:
            return (
                "REQUIRED_EVIDENCE_KIND",
                (
                    "La compétence exige une preuve de type "
                    f"{spec.evidence_kind}; une réponse plus faible ne suffit pas."
                ),
            )
        if (
            context.consecutive_failures >= 2
            and context.current_response_mode
            and spec.response_mode != context.current_response_mode
        ):
            return (
                "SWITCH_MODALITY_AFTER_FAILURES",
                "Des échecs répétés justifient un changement de modalité.",
            )
        if context.phase in _ASSESSMENT_PHASES:
            return (
                "STRONGER_MASTERY_EVIDENCE",
                "L'évaluation de maîtrise privilégie la preuve la plus robuste disponible.",
            )
        if spec.evaluation_mode in {
            EvaluationMode.DETERMINISTIC,
            EvaluationMode.NUMERIC,
        }:
            return (
                "LOW_FRICTION_CHECK",
                "Un contrôle rapide et vérifiable suffit à ce stade de la pratique.",
            )
        return (
            "BEST_AVAILABLE_ASSESSMENT",
            "Cette modalité est la meilleure preuve disponible dans le contexte courant.",
        )

    def choose(
        self,
        context: AssessmentContext,
        candidates: Iterable[AssessmentCandidate],
    ) -> AssessmentDecision | None:
        ranked: list[tuple[float, int, AssessmentCandidate, bool]] = []
        for candidate in candidates:
            eligible, deferred = self._eligible(candidate, context)
            if not eligible:
                continue
            ranked.append(
                (
                    self._score(candidate, context, deferred),
                    -candidate.source_id,
                    candidate,
                    deferred,
                )
            )

        if not ranked:
            return None

        _score, _tie, candidate, deferred = max(ranked, key=lambda item: (item[0], item[1]))
        reason_code, reason = self._reason(candidate, context)
        spec = candidate.spec
        return AssessmentDecision(
            source_id=candidate.source_id,
            response_mode=spec.response_mode,
            evaluation_mode=spec.evaluation_mode,
            evidence_kind=spec.evidence_kind,
            reason_code=reason_code,
            reason=reason,
            deferred_correction=deferred,
        )


def assessment_candidates(sources: Iterable[Any]) -> tuple[AssessmentCandidate, ...]:
    return tuple(AssessmentCandidate.from_source(source) for source in sources)
