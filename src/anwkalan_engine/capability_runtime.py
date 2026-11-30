"""Le noyau portable du Learning Capability Runtime.

Ce module ne connaît ni React ni Django REST Framework. Il valide une
instance, résout ce que l'appareil peut jouer, puis donne au renderer le plan
d'exécution. Les transports (Studio, MCP, API) restent donc interchangeables.
"""

from dataclasses import dataclass, field
from typing import Any

from .capabilities import CAPABILITIES, LearningCapability


class CapabilityContractError(ValueError):
    """Une instance ne respecte pas le contrat de sa capacité."""


def _contract_error(path, message):
    raise CapabilityContractError(f"{path} : {message}")


def _validate_value(value, schema, path):
    expected = schema.get("type")
    if expected == "string":
        if not isinstance(value, str):
            _contract_error(path, "doit être un texte.")
        if len(value.strip()) < schema.get("minLength", 0):
            _contract_error(path, "ne peut pas être vide.")
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            _contract_error(path, f"ne peut pas dépasser {schema['maxLength']} caractères.")
        words = value.split()
        if len(words) < schema.get("minWords", 0):
            _contract_error(path, f"doit contenir au moins {schema['minWords']} mot(s).")
        if "maxWords" in schema and len(words) > schema["maxWords"]:
            _contract_error(path, f"ne peut pas dépasser {schema['maxWords']} mot(s).")
        if "enum" in schema and value not in schema["enum"]:
            _contract_error(path, "valeur non autorisée.")
        return

    if expected == "integer":
        if type(value) is not int:
            _contract_error(path, "doit être un nombre entier.")
        if value < schema.get("minimum", value):
            _contract_error(path, f"doit être supérieur ou égal à {schema['minimum']}.")
        if value > schema.get("maximum", value):
            _contract_error(path, f"doit être inférieur ou égal à {schema['maximum']}.")
        return

    if expected == "boolean":
        if type(value) is not bool:
            _contract_error(path, "doit être vrai ou faux.")
        return

    if expected == "array":
        if not isinstance(value, list):
            _contract_error(path, "doit être une liste.")
        if len(value) < schema.get("minItems", 0):
            _contract_error(path, f"doit contenir au moins {schema['minItems']} élément(s).")
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            _contract_error(path, f"ne peut pas dépasser {schema['maxItems']} élément(s).")
        if schema.get("uniqueItems") and len({repr(item) for item in value}) != len(value):
            _contract_error(path, "ne peut pas contenir de doublons.")
        for index, item in enumerate(value):
            _validate_value(item, schema.get("items", {}), f"{path}[{index}]")
        return

    if expected == "object":
        if not isinstance(value, dict):
            _contract_error(path, "doit être un objet.")
        properties = schema.get("properties", {})
        for key in schema.get("required", ()):
            if key not in value:
                _contract_error(f"{path}.{key}", "est obligatoire.")
        if schema.get("additionalProperties") is False:
            unknown = sorted(set(value) - set(properties))
            if unknown:
                _contract_error(path, "champs inconnus : " + ", ".join(unknown) + ".")
        for key, item in value.items():
            if key in properties:
                _validate_value(item, properties[key], f"{path}.{key}")


def _validate_invariants(config, invariants):
    for invariant in invariants:
        kind = invariant.get("kind")
        if kind == "member_of":
            # Une collection facultative absente n'impose rien (ex. les
            # ``choices`` d'un comptage). Une collection obligatoire est déjà
            # exigée par le schéma avant d'arriver ici.
            if invariant["collection"] not in config:
                continue
            if config.get(invariant["value"]) not in config.get(invariant["collection"], []):
                _contract_error(
                    f"config.{invariant['value']}",
                    f"doit appartenir à {invariant['collection']}.",
                )
        elif kind == "character_case":
            character = str(config.get(invariant["character"], ""))
            letter_case = config.get(invariant["case"])
            if bool(character.isupper()) != (letter_case == "uppercase"):
                _contract_error("config.case", "ne correspond pas au caractère choisi.")
        elif kind == "unique_object_field":
            items = config.get(invariant["collection"], [])
            values = [item.get(invariant["field"]) for item in items]
            if len(set(values)) != len(values):
                _contract_error(
                    f"config.{invariant['collection']}",
                    f"le champ {invariant['field']} doit être unique.",
                )
        elif kind == "object_field_member_of":
            allowed = set(config.get(invariant["allowed"], []))
            for index, item in enumerate(config.get(invariant["collection"], [])):
                if item.get(invariant["field"]) not in allowed:
                    _contract_error(
                        f"config.{invariant['collection']}[{index}].{invariant['field']}",
                        f"doit appartenir à {invariant['allowed']}.",
                    )
        elif kind == "less_or_equal":
            if config.get(invariant["value"], 0) > config.get(invariant["limit"], 0):
                _contract_error(
                    f"config.{invariant['value']}",
                    f"ne peut pas dépasser {invariant['limit']}.",
                )


@dataclass(frozen=True)
class DeviceCapabilities:
    """Ce qu'un appareil sait réellement faire, pas ce que le Web espère."""

    features: frozenset[str] = field(default_factory=frozenset)
    online: bool = True

    @classmethod
    def from_values(cls, features=None, online=True):
        return cls(frozenset(features or ()), bool(online))

    def supports(self, requirements):
        return all(not required or name in self.features for name, required in requirements.items())


@dataclass(frozen=True)
class CapabilityInstance:
    """Une capacité versionnée, configurée pour une étape précise."""

    capability: str
    version: int
    config: dict[str, Any]

    @classmethod
    def from_content(cls, content):
        content = content or {}
        return cls(
            capability=str(content.get("capability", "")),
            version=int(content.get("capability_version", 1)),
            config=dict(content.get("config") or {}),
        )

    def to_content(self):
        return {
            "capability": self.capability,
            "capability_version": self.version,
            "config": self.config,
        }


class CapabilityRegistry:
    """Unique source de vérité des capacités exécutables."""

    def __init__(self, capabilities=CAPABILITIES):
        self._items = {item.key: item for item in capabilities}

    def get(self, key):
        return self._items.get(key)

    def validate(self, instance, require_available=True):
        capability = self.get(instance.capability)
        if capability is None:
            raise CapabilityContractError(f"Capacité inconnue : {instance.capability}.")
        if require_available and not capability.available:
            raise CapabilityContractError(f"Capacité indisponible : {instance.capability}.")
        if instance.version != 1:
            raise CapabilityContractError("Version de capacité non prise en charge.")
        _validate_value(instance.config, capability.contract, "config")
        _validate_invariants(instance.config, capability.contract.get("invariants", ()))
        return capability


@dataclass(frozen=True)
class ResolvedCapability:
    requested: str
    executable: str | None
    reason: str | None = None


class CapabilityResolver:
    """Réduit les actions à ce que le contexte et l'appareil autorisent."""

    def __init__(self, registry=None):
        self.registry = registry or CapabilityRegistry()

    def resolve(self, device, allowed_keys=None, limit=6):
        allowed = set(allowed_keys) if allowed_keys is not None else None
        resolved = []
        for item in self.registry._items.values():
            if not item.available or not item.mcp_available or (allowed is not None and item.key not in allowed):
                continue
            if not device.online and item.offline_policy == "requires_network":
                continue
            executable = self._fallback(item, device)
            if executable:
                resolved.append(ResolvedCapability(item.key, executable.key))
            elif item.fallback:
                resolved.append(ResolvedCapability(item.key, None, "Pré-requis appareil indisponibles."))
            if len(resolved) >= limit:
                break
        return resolved

    def _fallback(self, item, device):
        seen = set()
        while item and item.key not in seen:
            seen.add(item.key)
            if device.supports(item.requirements):
                return item
            item = self.registry.get(item.fallback) if item.fallback else None
        return None


class LearningRuntime:
    """Valide et prépare une instance pour le renderer choisi."""

    def __init__(self, registry=None, resolver=None):
        self.registry = registry or CapabilityRegistry()
        self.resolver = resolver or CapabilityResolver(self.registry)

    def execution_plan(self, instance, device, renderer="web"):
        capability = self.registry.validate(instance)
        if renderer not in capability.renderers:
            raise CapabilityContractError(f"Renderer {renderer} indisponible pour {capability.key}.")
        resolved = self.resolver.resolve(device, allowed_keys=[capability.key], limit=1)
        if not resolved or not resolved[0].executable:
            raise CapabilityContractError("Cette capacité ne peut pas être exécutée sur cet appareil.")
        return {
            "requested": capability.key,
            "executable": resolved[0].executable,
            "core_engine": capability.core_engine,
            "evaluator": capability.evaluator,
            "renderer": renderer,
            "config": instance.config,
            "game_mode": capability.game_mode,
            "mechanic": capability.mechanic,
            "machine": capability.machine,
            "reward_policy": capability.reward_policy,
            "mastery_policy": capability.mastery_policy,
            "renderer_key": capability.renderer_key,
        }

    def descriptor(self, instance):
        """Contrat portable transmis aux renderers Web, offline et natifs."""
        capability = self.registry.validate(instance)
        return self._describe(capability, instance.version)

    def capability_descriptor(self, key, *, version=1):
        """Le même descriptor, sans instance : source de vérité des contrats
        partagés (``shared/kll/v0.2/fixtures/capabilities-reference.json``).

        Une capacité indisponible est décrite telle quelle ; elle reste
        refusée par ``validate`` partout où elle serait instanciée.
        """
        capability = self.registry.get(key)
        if capability is None:
            raise CapabilityContractError(f"Capacité inconnue : {key}.")
        return self._describe(capability, version)

    @staticmethod
    def _describe(capability, version):
        return {
            "capability": capability.key,
            "version": version,
            "contract": capability.contract,
            "core_engine": capability.core_engine,
            "evaluator": capability.evaluator,
            "analytics_events": list(capability.analytics_events),
            "offline_policy": capability.offline_policy,
            "requirements": capability.requirements,
            "fallback": capability.fallback,
            "degradation": capability.degradation,
            "renderers": list(capability.renderers),
            "game_mode": capability.game_mode,
            "mechanic": capability.mechanic,
            "machine": capability.machine,
            "reward_policy": capability.reward_policy,
            "mastery_policy": capability.mastery_policy,
            "renderer_key": capability.renderer_key,
        }


def describe_content(content):
    """Décrit une instance canonique, ou rien pour une activité historique."""
    if not (content or {}).get("capability"):
        return None
    return LearningRuntime().descriptor(CapabilityInstance.from_content(content))
