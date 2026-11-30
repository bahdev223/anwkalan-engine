"""Contrats fermés de KLL v0.1, indépendants de Django et du LLM."""

from dataclasses import asdict, dataclass
from typing import Any


KLL_LANGUAGE = "kalan.lesson"
KLL_VERSION = "0.1"
IR_SCHEMA_VERSION = "kalan.lesson.ir.v1"

PRIMITIVES = frozenset(
    {"SHOW", "DO", "ASK", "EVALUATE", "BRANCH", "REPEAT", "REMEDIATE", "WAIT", "COMPLETE"}
)
PEDAGOGICAL_VARIABLES = frozenset(
    {
        "attempts", "correct_attempts", "incorrect_attempts", "success_rate",
        "mastery", "elapsed_time", "hints_used", "streak", "last_error",
        "current_difficulty", "learner.age_group", "learner.grade",
        "learner.language",
    }
)
DEVICE_VARIABLE_PREFIX = "device.capabilities."
CONDITION_OPERATORS = frozenset({"eq", "ne", "gt", "gte", "lt", "lte", "in"})
TRANSITION_KEYS = frozenset({"next", "correct", "incorrect", "timeout"})
FORBIDDEN_KEYS = frozenset(
    {"javascript", "script", "html", "sql", "query", "fetch", "api", "url", "component", "jsx"}
)


@dataclass(frozen=True)
class CompileTarget:
    renderer: str = "web"
    online: bool = False
    device_features: frozenset[str] = frozenset()

    @classmethod
    def from_values(cls, renderer="web", online=False, device_features=()):
        return cls(str(renderer), bool(online), frozenset(device_features or ()))


@dataclass(frozen=True)
class CompiledLesson:
    schema_version: str
    language_version: str
    lesson: dict[str, Any]
    curriculum: dict[str, Any]
    objectives: list[str]
    prerequisites: list[str]
    entry: str
    nodes: dict[str, dict[str, Any]]
    required_capabilities: list[str]
    completion: dict[str, Any]
    policy: dict[str, Any]
    offline_manifest: dict[str, Any]

    def as_payload(self):
        return asdict(self)
