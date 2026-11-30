"""Validation sémantique et compilation KLL vers une Lesson IR fermée."""

import re
from collections import deque
from copy import deepcopy
from typing import Any

from ..capability_runtime import (
    CapabilityContractError,
    CapabilityInstance,
    CapabilityRegistry,
    DeviceCapabilities,
)
from ..pedagogy.decisions import LearningDecisionEngine

from .contracts import (
    CONDITION_OPERATORS,
    DEVICE_VARIABLE_PREFIX,
    FORBIDDEN_KEYS,
    IR_SCHEMA_VERSION,
    KLL_LANGUAGE,
    KLL_VERSION,
    PEDAGOGICAL_VARIABLES,
    PRIMITIVES,
    TRANSITION_KEYS,
    CompileTarget,
    CompiledLesson,
)
from .integrity import sha256_payload


IDENTIFIER = re.compile(r"^[a-z0-9][a-z0-9._-]{1,119}$")
ERROR_CODE = re.compile(r"^[A-Z][A-Z0-9_]*(?:\.[A-Z0-9_]+)+$")


class KLLValidationError(ValueError):
    def __init__(self, code: str, path: str, message: str):
        self.code = code
        self.path = path
        super().__init__(f"{code} {path}: {message}")


def _fail(code, path, message):
    raise KLLValidationError(code, path, message)


def _mapping(value, path):
    if not isinstance(value, dict):
        _fail("KLL-E001", path, "doit être un objet.")
    return value


def _list(value, path):
    if not isinstance(value, list):
        _fail("KLL-E001", path, "doit être une liste.")
    return value


def _closed(value, allowed, path):
    unknown = sorted(set(value) - set(allowed))
    if unknown:
        _fail("KLL-E003", path, "champs inconnus : " + ", ".join(unknown))


def _identifier(value, path):
    if not isinstance(value, str) or not IDENTIFIER.fullmatch(value):
        _fail("KLL-E004", path, "identifiant invalide.")
    return value


def _scan_forbidden(value, path="$"):
    if isinstance(value, dict):
        for key, item in value.items():
            if str(key).lower() in FORBIDDEN_KEYS:
                _fail("KLL-E090", f"{path}.{key}", "instruction arbitraire interdite.")
            _scan_forbidden(item, f"{path}.{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            _scan_forbidden(item, f"{path}[{index}]")


class KLLCompiler:
    """Compile une source KLL déjà désérialisée (JSON/YAML) en JSON IR."""

    def __init__(self, registry=None):
        self.registry = registry or CapabilityRegistry()

    def compile(self, source: dict[str, Any], target: CompileTarget | None = None):
        target = target or CompileTarget()
        source = deepcopy(_mapping(source, "$"))
        _scan_forbidden(source)
        _closed(
            source,
            {"language", "version", "lesson", "curriculum", "objectives", "prerequisites", "resources", "variables", "flow", "completion", "policy"},
            "$",
        )
        if source.get("language") != KLL_LANGUAGE or str(source.get("version")) != KLL_VERSION:
            _fail("KLL-E002", "$.language", f"KLL {KLL_VERSION} est requis.")

        lesson = self._lesson(source.get("lesson"))
        curriculum = self._curriculum(source.get("curriculum"))
        objectives = self._identifiers(source.get("objectives"), "$.objectives", minimum=1)
        prerequisites = self._identifiers(source.get("prerequisites", []), "$.prerequisites")
        resources = self._resources(source.get("resources", {}))
        variables = source.get("variables", {})
        self._variables(variables)
        completion = self._completion(source.get("completion"))
        policy = self._policy(source.get("policy"))
        unknown_objectives = sorted(set(completion["required_objectives"]) - set(objectives))
        if unknown_objectives:
            _fail("KLL-E073", "$.completion.required_objectives", "objectifs inconnus : " + ", ".join(unknown_objectives))
        source_ids = {item["id"] for item in resources.get("sources", [])}
        if curriculum.get("course") and curriculum["course"] not in source_ids:
            _fail("KLL-E051", "$.curriculum.course", "source de cours non déclarée.")
        nodes, capabilities = self._flow(source.get("flow"), target, resources)
        entry = next(iter(nodes))
        self._graph(nodes, entry)

        assets = list(resources.get("assets", []))
        manifest = {
            "lesson": lesson["id"],
            "language_version": KLL_VERSION,
            "capabilities": [f"{key}@1" for key in sorted(capabilities)],
            "assets": [
                {key: item[key] for key in ("id", "path", "sha256", "bytes") if key in item}
                for item in assets
            ],
            "estimated_storage": sum(int(item.get("bytes", 0)) for item in assets),
            "network_required": any(node.get("offline_policy") == "requires_network" for node in nodes.values()),
        }
        payload = CompiledLesson(
            schema_version=IR_SCHEMA_VERSION,
            language_version=KLL_VERSION,
            lesson=lesson,
            curriculum=curriculum,
            objectives=objectives,
            prerequisites=prerequisites,
            entry=entry,
            nodes=nodes,
            required_capabilities=sorted(capabilities),
            completion=completion,
            policy=policy,
            offline_manifest=manifest,
        ).as_payload()
        payload["offline_manifest"]["manifest_sha256"] = sha256_payload(payload["offline_manifest"])
        payload["integrity"] = {
            "algorithm": "sha256",
            "source_sha256": sha256_payload(source),
            "payload_sha256": sha256_payload(payload),
        }
        return payload

    def _lesson(self, value):
        value = _mapping(value, "$.lesson")
        _closed(value, {"id", "title", "description"}, "$.lesson")
        _identifier(value.get("id"), "$.lesson.id")
        if not isinstance(value.get("title"), str) or not value["title"].strip():
            _fail("KLL-E005", "$.lesson.title", "titre obligatoire.")
        return value

    def _curriculum(self, value):
        value = _mapping(value, "$.curriculum")
        _closed(value, {"country", "grade", "subject", "competency", "course"}, "$.curriculum")
        for key in ("country", "grade", "subject", "competency"):
            if not isinstance(value.get(key), str) or not value[key].strip():
                _fail("KLL-E005", f"$.curriculum.{key}", "valeur obligatoire.")
        return value

    def _identifiers(self, value, path, minimum=0):
        value = _list(value, path)
        if len(value) < minimum:
            _fail("KLL-E005", path, "au moins une valeur est obligatoire.")
        return [_identifier(item, f"{path}[{index}]") for index, item in enumerate(value)]

    def _resources(self, value):
        value = _mapping(value, "$.resources")
        _closed(value, {"assets", "sources", "locales"}, "$.resources")
        seen = set()
        for group in ("assets", "sources"):
            items = _list(value.get(group, []), f"$.resources.{group}")
            for index, item in enumerate(items):
                item = _mapping(item, f"$.resources.{group}[{index}]")
                allowed = {"id", "path", "sha256", "bytes", "kind", "course_ref"}
                _closed(item, allowed, f"$.resources.{group}[{index}]")
                item_id = _identifier(item.get("id"), f"$.resources.{group}[{index}].id")
                if item_id in seen:
                    _fail("KLL-E012", f"$.resources.{group}[{index}].id", "ressource en double.")
                seen.add(item_id)
                if group == "assets" and not isinstance(item.get("path"), str):
                    _fail("KLL-E005", f"$.resources.{group}[{index}].path", "chemin obligatoire.")
                if group == "assets":
                    path_value = item["path"]
                    if "://" in path_value or path_value.startswith(("/", "\\")) or ".." in path_value.split("/"):
                        _fail("KLL-E013", f"$.resources.{group}[{index}].path", "le chemin doit rester relatif au pack.")
                    checksum = item.get("sha256")
                    if not isinstance(checksum, str) or not re.fullmatch(r"[a-fA-F0-9]{64}", checksum):
                        _fail("KLL-E014", f"$.resources.{group}[{index}].sha256", "empreinte SHA-256 obligatoire.")
                if "bytes" in item and (type(item["bytes"]) is not int or item["bytes"] < 0):
                    _fail("KLL-E006", f"$.resources.{group}[{index}].bytes", "taille invalide.")
        locales = value.get("locales", [])
        if not isinstance(locales, list) or not all(isinstance(item, str) for item in locales):
            _fail("KLL-E001", "$.resources.locales", "liste de langues invalide.")
        return value

    def _variables(self, value):
        value = _mapping(value, "$.variables")
        for key in value:
            if key not in PEDAGOGICAL_VARIABLES and not key.startswith(DEVICE_VARIABLE_PREFIX):
                _fail("KLL-E021", f"$.variables.{key}", "variable non autorisée.")

    def _completion(self, value):
        value = _mapping(value, "$.completion")
        _closed(value, {"minimum_successes", "required_objectives", "evidence_policy"}, "$.completion")
        successes = value.get("minimum_successes", 1)
        if type(successes) is not int or not 1 <= successes <= 20:
            _fail("KLL-E006", "$.completion.minimum_successes", "doit être entre 1 et 20.")
        value["minimum_successes"] = successes
        value.setdefault("required_objectives", [])
        value.setdefault("evidence_policy", "server_verified")
        if value["evidence_policy"] != "server_verified":
            _fail("KLL-E071", "$.completion.evidence_policy", "la preuve officielle doit être vérifiée par le serveur.")
        return value

    def _policy(self, value):
        value = _mapping(value, "$.policy")
        _closed(value, {"decision_engine", "profile", "version"}, "$.policy")
        if value.get("decision_engine") != "learning":
            _fail("KLL-E072", "$.policy.decision_engine", "learning doit rester l'autorité de décision.")
        if not isinstance(value.get("version"), str) or not value["version"]:
            _fail("KLL-E005", "$.policy.version", "version de politique obligatoire.")
        value.setdefault("profile", "standard")
        if value["version"] != LearningDecisionEngine.policy_version:
            _fail("KLL-E074", "$.policy.version", "version de politique non prise en charge.")
        return value

    def _flow(self, value, target, resources):
        items = _list(value, "$.flow")
        if not items:
            _fail("KLL-E005", "$.flow", "au moins une étape est obligatoire.")
        nodes = {}
        capabilities = set()
        resource_ids = {
            item["id"] for group in ("assets", "sources") for item in resources.get(group, [])
        }
        for index, raw in enumerate(items):
            path = f"$.flow[{index}]"
            raw = _mapping(raw, path)
            _closed(raw, {"id", "op", "use", "with", "next", "evaluate", "branch", "on_error", "max_repeats", "duration_ms"}, path)
            node_id = _identifier(raw.get("id"), f"{path}.id")
            if node_id in nodes:
                _fail("KLL-E011", f"{path}.id", "étape en double.")
            op = str(raw.get("op", "")).upper()
            if op not in PRIMITIVES:
                _fail("KLL-E031", f"{path}.op", "primitive inconnue.")
            node = {"id": node_id, "op": op}
            capability_key = raw.get("use")
            if capability_key is not None:
                if op not in {"SHOW", "DO", "ASK", "EVALUATE", "REMEDIATE"}:
                    _fail("KLL-E032", f"{path}.use", "cette primitive ne peut pas exécuter une capacité.")
                node.update(self._compile_capability(capability_key, raw.get("with", {}), target, path))
                capabilities.add(node["capability"])
                self._resource_references(node["config"], resource_ids, f"{path}.with")
            elif op in {"SHOW", "DO", "ASK", "EVALUATE", "REMEDIATE"}:
                _fail("KLL-E033", f"{path}.use", "capacité obligatoire.")
            elif "with" in raw:
                _fail("KLL-E003", f"{path}.with", "configuration sans capacité interdite.")

            if "next" in raw:
                node["next"] = _identifier(raw["next"], f"{path}.next")
            if "evaluate" in raw:
                evaluation = _mapping(raw["evaluate"], f"{path}.evaluate")
                _closed(evaluation, TRANSITION_KEYS, f"{path}.evaluate")
                node["evaluate"] = {
                    key: _identifier(destination, f"{path}.evaluate.{key}")
                    for key, destination in evaluation.items()
                }
            if "branch" in raw:
                node["branch"] = self._branches(raw["branch"], f"{path}.branch")
            if "on_error" in raw:
                errors = _mapping(raw["on_error"], f"{path}.on_error")
                node["on_error"] = {}
                for code, destination in errors.items():
                    if code != "default" and not ERROR_CODE.fullmatch(code):
                        _fail("KLL-E061", f"{path}.on_error.{code}", "code d'erreur invalide.")
                    node["on_error"][code] = _identifier(destination, f"{path}.on_error.{code}")
            if op == "REPEAT":
                repeats = raw.get("max_repeats")
                if type(repeats) is not int or not 1 <= repeats <= 5:
                    _fail("KLL-E062", f"{path}.max_repeats", "borne 1..5 obligatoire.")
                node["max_repeats"] = repeats
            if op == "WAIT":
                duration = raw.get("duration_ms")
                if type(duration) is not int or not 0 <= duration <= 30_000:
                    _fail("KLL-E063", f"{path}.duration_ms", "durée 0..30000 ms obligatoire.")
                node["duration_ms"] = duration
            if op == "COMPLETE" and self._destinations(node):
                _fail("KLL-E064", path, "COMPLETE ne peut pas avoir de transition.")
            nodes[node_id] = node
        return nodes, capabilities

    def _compile_capability(self, key, config, target, path):
        instance = CapabilityInstance(str(key), 1, _mapping(config, f"{path}.with"))
        try:
            requested = self.registry.validate(instance)
        except CapabilityContractError as error:
            code = "KLL-E041" if "indisponible" in str(error) or "inconnue" in str(error) else "KLL-E042"
            _fail(code, f"{path}.use", str(error))
        executable = requested
        device = DeviceCapabilities.from_values(target.device_features, target.online)
        seen = set()
        while executable and executable.key not in seen:
            seen.add(executable.key)
            renderer_ok = target.renderer in executable.renderers
            network_ok = target.online or executable.offline_policy != "requires_network"
            if renderer_ok and network_ok and device.supports(executable.requirements):
                break
            executable = self.registry.get(executable.fallback) if executable.fallback else None
        if executable is None:
            _fail("KLL-E043", f"{path}.use", "capacité inexécutable sur la cible et sans repli.")
        if executable.key != requested.key:
            fallback_config = self._fallback_config(executable.key, instance.config)
            try:
                self.registry.validate(CapabilityInstance(executable.key, 1, fallback_config))
            except CapabilityContractError as error:
                _fail("KLL-E044", f"{path}.use", f"repli invalide : {error}")
        else:
            fallback_config = instance.config
        return {
            "requested_capability": requested.key,
            "capability": executable.key,
            "capability_version": 1,
            "config": fallback_config,
            "evaluator": executable.evaluator,
            "offline_policy": executable.offline_policy,
            "renderer": target.renderer,
        }

    @staticmethod
    def _fallback_config(capability, config):
        if capability == "listen":
            return {key: config[key] for key in ("text", "audio") if key in config}
        if capability == "listen_repeat":
            return {
                key: config[key]
                for key in ("text", "asset", "audio", "attempts")
                if key in config
            }
        return dict(config)

    @staticmethod
    def _resource_references(config, resource_ids, path):
        for key in ("asset", "audio", "source"):
            reference = config.get(key)
            if reference and reference not in resource_ids and not str(reference).startswith("instruction."):
                _fail("KLL-E051", f"{path}.{key}", "ressource non déclarée.")

    def _branches(self, value, path):
        items = _list(value, path)
        if not items:
            _fail("KLL-E005", path, "branche vide.")
        compiled = []
        has_else = False
        for index, item in enumerate(items):
            item_path = f"{path}[{index}]"
            item = _mapping(item, item_path)
            if "else" in item:
                _closed(item, {"else"}, item_path)
                if index != len(items) - 1:
                    _fail("KLL-E023", item_path, "else doit être la dernière branche.")
                has_else = True
                compiled.append({"else": _identifier(item["else"], f"{item_path}.else")})
                continue
            _closed(item, {"variable", "operator", "value", "goto"}, item_path)
            variable = item.get("variable")
            if variable not in PEDAGOGICAL_VARIABLES and not str(variable).startswith(DEVICE_VARIABLE_PREFIX):
                _fail("KLL-E021", f"{item_path}.variable", "variable non autorisée.")
            operator = item.get("operator")
            if operator not in CONDITION_OPERATORS:
                _fail("KLL-E022", f"{item_path}.operator", "opérateur non autorisé.")
            compiled.append({
                "variable": variable,
                "operator": operator,
                "value": item.get("value"),
                "goto": _identifier(item.get("goto"), f"{item_path}.goto"),
            })
        if not has_else:
            _fail("KLL-E023", path, "une branche else est obligatoire.")
        return compiled

    def _graph(self, nodes, entry):
        destinations = {node_id: self._destinations(node) for node_id, node in nodes.items()}
        for node_id, targets in destinations.items():
            for target in targets:
                if target not in nodes:
                    _fail("KLL-E052", f"$.flow.{node_id}", f"cible inconnue : {target}.")
        reachable = set()
        queue = deque([entry])
        while queue:
            current = queue.popleft()
            if current in reachable:
                continue
            reachable.add(current)
            queue.extend(destinations[current])
        unreachable = sorted(set(nodes) - reachable)
        if unreachable:
            _fail("KLL-E053", "$.flow", "étapes inaccessibles : " + ", ".join(unreachable))
        complete = {node_id for node_id, node in nodes.items() if node["op"] == "COMPLETE"}
        if not complete:
            _fail("KLL-E054", "$.flow", "une étape COMPLETE est obligatoire.")
        can_finish = set(complete)
        changed = True
        while changed:
            before = len(can_finish)
            can_finish.update(source for source, targets in destinations.items() if any(target in can_finish for target in targets))
            changed = len(can_finish) != before
        trapped = sorted(reachable - can_finish)
        if trapped:
            _fail("KLL-E055", "$.flow", "aucun chemin vers COMPLETE : " + ", ".join(trapped))

    @staticmethod
    def _destinations(node):
        targets = []
        if node.get("next"):
            targets.append(node["next"])
        targets.extend(node.get("evaluate", {}).values())
        targets.extend(item.get("goto") or item.get("else") for item in node.get("branch", []))
        targets.extend(node.get("on_error", {}).values())
        return [target for target in targets if target]


def compile_lesson(source, *, renderer="web", online=False, device_features=()):
    target = CompileTarget.from_values(renderer, online, device_features)
    return KLLCompiler().compile(source, target)
