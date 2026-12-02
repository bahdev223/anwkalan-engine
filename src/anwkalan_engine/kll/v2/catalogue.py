"""Catalogues fermés KLL v0.2."""

INSTRUCTIONS = frozenset({
    "SHOW", "PLAY", "DO", "ASK", "EVALUATE", "BRANCH", "REPEAT",
    "REMEDIATE", "CHECKPOINT", "WAIT", "COMPLETE",
})
PHASES = frozenset({
    "INTRODUCTION", "OBSERVATION", "MODELING", "GUIDED_PRACTICE",
    "INDEPENDENT_PRACTICE", "MASTERY_CHECK", "TRANSFER", "REVIEW",
    "CELEBRATION",
})
EVIDENCE_ROLES = frozenset({"NONE", "PRACTICE", "ASSESSMENT", "TRANSFER", "REVIEW"})
CLIENT_FACTS = frozenset({"attempt.number", "outcome", "score", "error_codes", "hints_used", "duration_ms"})
SERVER_FACTS = frozenset({
    "skill.mastery", "skill.confidence", "skill.status",
    "skill.consecutive_successes", "skill.consecutive_failures",
})
SESSION_FACTS = frozenset({"session.elapsed_minutes", "session.activities_completed", "session.hints_used"})
DEVICE_FACTS = frozenset({
    "device.online", "device.available_capabilities", "device.microphone_available",
    "device.camera_available", "device.local_model_available",
})
FACTS = CLIENT_FACTS | SERVER_FACTS | SESSION_FACTS | DEVICE_FACTS
OPERATORS = frozenset({
    "equals", "not_equals", "greater_than", "greater_or_equal",
    "less_than", "less_or_equal", "contains", "in",
})
REMEDIATION_STRATEGIES = frozenset({
    "GIVE_HINT", "EASIER_ACTIVITY", "SWITCH_ACTIVITY_TYPE",
    "REVIEW_PREREQUISITE", "SHOW_EXAMPLE", "RETRY",
})
POLICIES = frozenset({
    "primary-mali-v1", "secondary-core-v1", "adult-functional-bilingual-v1",
    "higher-education-advisory-v1",
})
NODE_FIELDS = {
    "SHOW": {"message", "next"}, "PLAY": {"asset", "next"},
    "DO": {"capability", "capability_version", "with", "routes"},
    "ASK": {"capability", "capability_version", "with", "routes"},
    "EVALUATE": {"competency", "evidence_role", "evaluator", "next"},
    "BRANCH": {"routes"}, "REPEAT": {"target", "maximum", "next"},
    "REMEDIATE": {"for_errors", "allowed_strategies", "return_to"},
    "CHECKPOINT": {"save", "next"}, "WAIT": {"duration_ms", "next"},
    "COMPLETE": {"result"},
}
# Voix du catalogue universel attachées à un nœud (champ ``audio``).
# ``prompt`` est permis sur tout nœud ; les autres seulement sur ASK/DO.
AUDIO_SLOTS = ("prompt", "stimulus", "feedback_correct", "feedback_incorrect", "hint")
AUDIO_ANSWER_SLOTS = frozenset({"stimulus", "feedback_correct", "feedback_incorrect", "hint"})
AUDIO_REF_FIELDS = frozenset({"corpus", "concept", "locale", "variant"})
