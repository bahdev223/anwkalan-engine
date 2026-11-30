"""Contrats portables du moteur, sans Django ni LLM."""

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class ActivityCandidate:
    id: int
    capability: str
    difficulty: int = 1

    @classmethod
    def from_payload(cls, payload: dict[str, Any]):
        return cls(
            id=int(payload["id"]),
            capability=str(payload["capability"]),
            difficulty=int(payload.get("difficulty", 1)),
        )


@dataclass(frozen=True)
class LearningDecisionInput:
    outcome: str
    phase: str = "independent_practice"
    mastery: float = 0.0
    confidence: float = 0.0
    consecutive_failures: int = 0
    progression_status: str = "LEARNING"
    last_error: str = ""
    current_activity: int | None = None
    current_capability: str = ""
    available_activities: tuple[ActivityCandidate, ...] = field(default_factory=tuple)
    offline: bool = False

    @classmethod
    def from_payload(cls, payload: dict[str, Any]):
        return cls(
            outcome=str(payload.get("outcome", "failure")).lower(),
            phase=str(payload.get("phase", "independent_practice")),
            mastery=float(payload.get("mastery", 0)),
            confidence=float(payload.get("confidence", 0)),
            consecutive_failures=max(0, int(payload.get("consecutive_failures", 0))),
            progression_status=str(payload.get("progression_status", "LEARNING")).upper(),
            last_error=str(payload.get("last_error", "")).upper(),
            current_activity=(
                int(payload["current_activity"])
                if payload.get("current_activity") is not None
                else None
            ),
            current_capability=str(payload.get("current_capability", "")),
            available_activities=tuple(
                ActivityCandidate.from_payload(item)
                for item in payload.get("available_activities", [])
            ),
            offline=bool(payload.get("offline", False)),
        )


@dataclass(frozen=True)
class LearningDecisionOutput:
    decision: str
    reason_code: str
    reason: str
    target_capability: str | None = None
    target_activity: int | None = None
    reveal_answer: bool = False
    difficulty_delta: int = 0
    hint_id: str | None = None
    session_action: str = "continue"
    policy_version: str = "primary-mali-v1"

    def as_payload(self):
        return asdict(self)
