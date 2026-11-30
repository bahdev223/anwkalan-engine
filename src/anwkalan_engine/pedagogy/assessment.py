"""Contrat central d'évaluation, indépendant de Django et des fournisseurs IA.

Une activité décrit d'abord la preuve pédagogique attendue. Le canal de réponse
(photo, texte, QCM...) et le mécanisme de correction (déterministe, rubrique,
vision...) sont volontairement séparés : une photo n'est jamais, à elle seule,
une méthode de notation.
"""

from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import Any


class ResponseMode(StrEnum):
    SINGLE_CHOICE = "single_choice"
    MULTIPLE_CHOICE = "multiple_choice"
    TRUE_FALSE = "true_false"
    SHORT_TEXT = "short_text"
    LONG_TEXT = "long_text"
    NUMERIC = "numeric"
    MATH_EXPRESSION = "math_expression"
    MATCHING = "matching"
    ORDERING = "ordering"
    CLASSIFICATION = "classification"
    PHOTO = "photo"
    AUDIO = "audio"
    DRAWING = "drawing"
    DOCUMENT_ANALYSIS = "document_analysis"


class EvaluationMode(StrEnum):
    DETERMINISTIC = "deterministic"
    NUMERIC = "numeric"
    SYMBOLIC_MATH = "symbolic_math"
    STRUCTURED = "structured"
    RUBRIC = "rubric"
    VISION = "vision"
    SPEECH = "speech"
    AI_ASSISTED = "ai_assisted"
    HUMAN_REVIEW = "human_review"
    AI_THEN_HUMAN = "ai_then_human"
    COMPLETION_ONLY = "completion_only"


class EvidenceKind(StrEnum):
    ANSWER = "answer"
    REASONING = "reasoning"
    WRITING = "writing"
    ORAL = "oral"
    ARTIFACT = "artifact"


class MasteryEvidencePolicy(StrEnum):
    VERIFIED = "verified"
    PROVISIONAL = "provisional"
    NONE = "none"


@dataclass(frozen=True)
class AssessmentSpec:
    """Ce qu'une activité exige réellement pour produire une preuve.

    Le moteur peut faire évoluer l'interface tant que cette exigence reste
    respectée. Une compétence qui exige une démarche ne peut donc pas être
    silencieusement réduite à un QCM.
    """

    response_mode: str
    evaluation_mode: str
    evidence_kind: str = EvidenceKind.ANSWER
    difficulty: int = 1
    expected_duration_seconds: int | None = None
    mastery_evidence_policy: str = MasteryEvidencePolicy.VERIFIED
    pass_score_ratio: float = 0.5
    minimum_confidence: float = 0.0
    rubric: tuple[dict[str, Any], ...] = field(default_factory=tuple)
    expected_steps: tuple[Any, ...] = field(default_factory=tuple)
    common_errors: tuple[Any, ...] = field(default_factory=tuple)
    hints: tuple[Any, ...] = field(default_factory=tuple)
    allowed_response_modes: tuple[str, ...] = field(default_factory=tuple)

    def __post_init__(self):
        ResponseMode(self.response_mode)
        EvaluationMode(self.evaluation_mode)
        EvidenceKind(self.evidence_kind)
        MasteryEvidencePolicy(self.mastery_evidence_policy)
        if not self.allowed_response_modes:
            object.__setattr__(self, "allowed_response_modes", (str(self.response_mode),))
        modes = self.allowed_response_modes
        if self.response_mode not in modes or len(set(modes)) != len(modes):
            raise ValueError("Les canaux doivent inclure le mode principal, sans doublon.")
        for mode in modes:
            ResponseMode(mode)
        if len(modes) > 1:
            writing = (self.evaluation_mode == EvaluationMode.RUBRIC
                       and self.evidence_kind == EvidenceKind.WRITING
                       and set(modes) <= {"short_text", "long_text", "document_analysis", "photo"})
            reasoning = (self.evaluation_mode in {EvaluationMode.NUMERIC, EvaluationMode.SYMBOLIC_MATH}
                         and self.evidence_kind == EvidenceKind.REASONING
                         and set(modes) <= {"numeric", "math_expression", "photo"})
            if not writing and not reasoning:
                raise ValueError("Les alternatives doivent conserver la même preuve écrite ou mathématique.")
        if not 1 <= int(self.difficulty) <= 3:
            raise ValueError("La difficulté d'une évaluation doit être comprise entre 1 et 3.")
        if self.expected_duration_seconds is not None and int(self.expected_duration_seconds) <= 0:
            raise ValueError("La durée cible doit être strictement positive.")
        if not 0 <= float(self.pass_score_ratio) <= 1:
            raise ValueError("Le seuil de réussite doit rester compris entre 0 et 1.")
        if not 0 <= float(self.minimum_confidence) <= 1:
            raise ValueError("La confiance minimale doit rester comprise entre 0 et 1.")
        if self.evaluation_mode == EvaluationMode.RUBRIC:
            from .rubric import validate_rubric

            if not self.rubric:
                raise ValueError("Une évaluation par rubrique exige au moins un critère.")
            validate_rubric(self.rubric)
        elif self.rubric:
            from .rubric import validate_rubric

            validate_rubric(self.rubric)
        if (
            self.evaluation_mode == EvaluationMode.COMPLETION_ONLY
            and self.mastery_evidence_policy != MasteryEvidencePolicy.NONE
        ):
            raise ValueError(
                "Une simple preuve de dépôt ne peut pas devenir une preuve de maîtrise."
            )

    def as_payload(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> "AssessmentSpec":
        if not isinstance(payload, dict):
            raise ValueError("Le contrat d'évaluation doit être un objet.")
        modes = payload.get("allowed_response_modes")
        if "allowed_response_modes" in payload and (
            not isinstance(modes, (list, tuple)) or not modes or any(not isinstance(m, str) for m in modes)
        ):
            raise ValueError("Les canaux autorisés doivent être une liste non vide.")
        return cls(
            response_mode=str(payload.get("response_mode") or ""),
            evaluation_mode=str(payload.get("evaluation_mode") or ""),
            evidence_kind=str(payload.get("evidence_kind") or EvidenceKind.ANSWER),
            difficulty=int(payload.get("difficulty", 1)),
            expected_duration_seconds=(
                int(payload["expected_duration_seconds"])
                if payload.get("expected_duration_seconds") is not None
                else None
            ),
            mastery_evidence_policy=str(
                payload.get("mastery_evidence_policy")
                or MasteryEvidencePolicy.VERIFIED
            ),
            pass_score_ratio=float(payload.get("pass_score_ratio", 0.5)),
            minimum_confidence=float(payload.get("minimum_confidence", 0.0)),
            rubric=tuple(payload.get("rubric") or ()),
            expected_steps=tuple(payload.get("expected_steps") or ()),
            common_errors=tuple(payload.get("common_errors") or ()),
            hints=tuple(payload.get("hints") or ()),
            allowed_response_modes=tuple(modes or ()),
        )


def _exercise_defaults(exercise_type: str, difficulty: int) -> AssessmentSpec:
    mapping = {
        "multiple_choice": AssessmentSpec(
            ResponseMode.SINGLE_CHOICE,
            EvaluationMode.DETERMINISTIC,
            difficulty=difficulty,
        ),
        "true_false": AssessmentSpec(
            ResponseMode.TRUE_FALSE,
            EvaluationMode.DETERMINISTIC,
            difficulty=difficulty,
        ),
        "calculation": AssessmentSpec(
            ResponseMode.MATH_EXPRESSION,
            EvaluationMode.NUMERIC,
            EvidenceKind.REASONING,
            difficulty,
        ),
        "matching": AssessmentSpec(
            ResponseMode.MATCHING,
            EvaluationMode.DETERMINISTIC,
            difficulty=difficulty,
        ),
        "free_response": AssessmentSpec(
            ResponseMode.LONG_TEXT,
            EvaluationMode.STRUCTURED,
            EvidenceKind.WRITING,
            difficulty,
            mastery_evidence_policy=MasteryEvidencePolicy.PROVISIONAL,
        ),
    }
    return mapping.get(
        exercise_type,
        AssessmentSpec(
            ResponseMode.SHORT_TEXT,
            EvaluationMode.STRUCTURED,
            difficulty=difficulty,
            mastery_evidence_policy=MasteryEvidencePolicy.PROVISIONAL,
        ),
    )


def _activity_defaults(source: Any, activity_type: str, difficulty: int) -> AssessmentSpec:
    content = getattr(source, "content", None) or {}
    config = content.get("config") if isinstance(content.get("config"), dict) else {}
    capability = str(content.get("capability") or "").strip().lower()

    if activity_type == "photograph" or capability == "photograph":
        review_mode = str(
            config.get("review_mode")
            or content.get("review_mode")
            or EvaluationMode.COMPLETION_ONLY
        )
        review_modes = {
            "completion_only": (
                EvaluationMode.COMPLETION_ONLY,
                MasteryEvidencePolicy.NONE,
            ),
            "ai_feedback": (
                EvaluationMode.VISION,
                MasteryEvidencePolicy.PROVISIONAL,
            ),
            "human_review": (
                EvaluationMode.HUMAN_REVIEW,
                MasteryEvidencePolicy.VERIFIED,
            ),
            "ai_then_human": (
                EvaluationMode.AI_THEN_HUMAN,
                MasteryEvidencePolicy.VERIFIED,
            ),
        }
        evaluation_mode, evidence_policy = review_modes.get(
            review_mode,
            (EvaluationMode.COMPLETION_ONLY, MasteryEvidencePolicy.NONE),
        )
        return AssessmentSpec(
            ResponseMode.PHOTO,
            evaluation_mode,
            EvidenceKind.ARTIFACT,
            difficulty,
            mastery_evidence_policy=evidence_policy,
        )

    if capability in {"choice"} or activity_type == "choose":
        return AssessmentSpec(
            ResponseMode.SINGLE_CHOICE,
            EvaluationMode.DETERMINISTIC,
            difficulty=difficulty,
        )
    if capability in {"match"} or activity_type == "match":
        return AssessmentSpec(
            ResponseMode.MATCHING,
            EvaluationMode.DETERMINISTIC,
            difficulty=difficulty,
        )
    if capability in {"count_objects"} or activity_type == "count":
        return AssessmentSpec(
            ResponseMode.NUMERIC,
            EvaluationMode.DETERMINISTIC,
            EvidenceKind.REASONING,
            difficulty,
        )
    if capability in {"math", "math_object", "compare"}:
        return AssessmentSpec(
            ResponseMode.MATH_EXPRESSION,
            EvaluationMode.SYMBOLIC_MATH,
            EvidenceKind.REASONING,
            difficulty,
        )
    if activity_type in {"speak", "read_aloud", "listen_repeat"}:
        return AssessmentSpec(
            ResponseMode.AUDIO,
            EvaluationMode.SPEECH,
            EvidenceKind.ORAL,
            difficulty,
            mastery_evidence_policy=MasteryEvidencePolicy.PROVISIONAL,
        )
    if activity_type in {"trace", "trace_character"}:
        return AssessmentSpec(
            ResponseMode.DRAWING,
            EvaluationMode.STRUCTURED,
            EvidenceKind.ARTIFACT,
            difficulty,
            mastery_evidence_policy=MasteryEvidencePolicy.PROVISIONAL,
        )
    if activity_type in {"write", "answer", "copy_word", "copy_sentence", "dictation"}:
        return AssessmentSpec(
            ResponseMode.LONG_TEXT,
            EvaluationMode.STRUCTURED,
            EvidenceKind.WRITING,
            difficulty,
            mastery_evidence_policy=MasteryEvidencePolicy.PROVISIONAL,
        )
    return AssessmentSpec(
        ResponseMode.SHORT_TEXT,
        EvaluationMode.STRUCTURED,
        difficulty=difficulty,
        mastery_evidence_policy=MasteryEvidencePolicy.PROVISIONAL,
    )


def assessment_spec_for(source: Any) -> AssessmentSpec:
    """Résout le contrat d'une activité ou d'un exercice existant.

    Les contenus historiques continuent à fonctionner grâce aux valeurs
    dérivées. Dès qu'un Exercise.assessment_spec ou un bloc content.assessment est déclaré, il devient
    l'autorité et peut préciser la durée, la rubrique, les étapes ou les
    erreurs fréquentes sans créer un nouveau moteur.
    """

    difficulty = int(getattr(source, "difficulty", 1) or 1)
    exercise_type = str(getattr(source, "exercise_type", "") or "").strip().lower()
    activity_type = str(getattr(source, "activity_type", "") or "").strip().lower()

    base = (
        _exercise_defaults(exercise_type, difficulty)
        if exercise_type
        else _activity_defaults(source, activity_type, difficulty)
    )

    content = getattr(source, "content", None) or {}
    declared = getattr(source, "assessment_spec", None)
    if not isinstance(declared, dict) or not declared:
        declared = content.get("assessment") if isinstance(content, dict) else None
    if not isinstance(declared, dict) or not declared:
        return base

    payload = base.as_payload()
    if 'allowed_response_modes' not in declared:
        payload.pop('allowed_response_modes', None)
    payload.update(declared)
    payload["difficulty"] = int(payload.get("difficulty", difficulty))
    return AssessmentSpec.from_payload(payload)


def requires_process_evidence(spec: AssessmentSpec) -> bool:
    """Vrai quand une simple case cochée ne peut pas prouver la compétence."""

    return spec.evidence_kind in {
        EvidenceKind.REASONING,
        EvidenceKind.WRITING,
        EvidenceKind.ORAL,
        EvidenceKind.ARTIFACT,
    }
