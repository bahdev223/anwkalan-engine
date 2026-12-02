"""Validation structurelle, pédagogique et offline de KLL v0.2."""

import hashlib
import re
from pathlib import Path
from collections import deque

from ...capability_runtime import CapabilityContractError, CapabilityInstance, CapabilityRegistry
from ...pathway_policies import PATHWAY_POLICIES

from .catalogue import (
    AUDIO_ANSWER_SLOTS, AUDIO_REF_FIELDS, AUDIO_SLOTS,
    EVIDENCE_ROLES, INSTRUCTIONS, NODE_FIELDS, PHASES, POLICIES,
    REMEDIATION_STRATEGIES,
)
from .condition import validate_condition
from .errors import fail
from .composition import validate_composition, composition_assets
from .scene import validate_scene, scene_asset_ids
from .science import validate_science_blocks, storage_bytes, MAX_BLOCKS_PER_LESSON


ROOT_FIELDS = {"language", "language_version", "lesson", "curriculum", "pedagogy", "education", "audience", "context", "language_policy", "messages", "assets", "flow", "completion", "offline"}
NODE_ALLOWED = {"composition", "id", "instruction", "phase", "evidence_role", "message", "asset", "next", "capability", "capability_version", "with", "competency", "routes", "evaluator", "target", "maximum", "for_errors", "allowed_strategies", "return_to", "save", "duration_ms", "result", "audio", "scene", "science"}
ID = re.compile(r"^[a-z0-9][a-z0-9._-]{1,159}$")
ERROR = re.compile(r"^ERROR\.[A-Z0-9_]+(?:\.[A-Z0-9_]+)+$")
SHA256 = re.compile(r"^[a-f0-9]{64}$")
LOCALE = re.compile(r"^[a-z]{2,8}-(?:[A-Z]{2}|\d{3})$")
CORPUS_CODE = re.compile(r"^[-a-zA-Z0-9_]{1,160}$")
AUDIO_CONCEPT = re.compile(r"^[\w.:-]{1,240}$")
LANGUAGE_ROLES = frozenset({"guidance", "literacy", "target"})
MESSAGE_PURPOSES = frozenset({
    "intro_context", "instruction", "explanation", "target_content",
    "feedback_correct", "feedback_retry", "assessment_prompt", "summary",
    "encouragement",
})
AUDIENCES = frozenset({"child", "adolescent", "adult"})


def _closed(value, allowed, path):
    if not isinstance(value, dict):
        fail("KLL2-E002", path, "Objet attendu.")
    unknown = sorted(set(value) - set(allowed))
    if unknown:
        fail("KLL2-E002", path, "Champs inconnus : " + ", ".join(unknown))


def _id(value, path):
    if not isinstance(value, str) or not ID.fullmatch(value):
        fail("KLL2-E002", path, "Identifiant invalide.")
    return value


def targets(node):
    result = []
    for key in ("next", "target", "return_to"):
        if isinstance(node.get(key), str):
            result.append(node[key])
    for route in node.get("routes", []):
        if isinstance(route, dict):
            destination = route.get("goto") or (route.get("otherwise") or {}).get("goto")
            if destination:
                result.append(destination)
    return result


def _assert_bounded_cycles(by_id):
    """Refuse un cycle dont le runtime ne possède aucune sortie bornée.

    Un chemin théorique vers COMPLETE ne suffit pas : un élève peut rester
    indéfiniment dans ASK → ASK. Un cycle doit donc contenir un REPEAT, dont
    le maximum est validé plus haut, et dont la sortie ``next`` quitte ce
    composant fortement connexe.
    """
    graph = {key: [target for target in targets(node) if target in by_id] for key, node in by_id.items()}
    order, seen = [], set()
    def visit(node):
        if node in seen:
            return
        seen.add(node)
        for target in graph[node]:
            visit(target)
        order.append(node)
    for node in graph:
        visit(node)
    reverse = {key: [] for key in graph}
    for node, targets_ in graph.items():
        for target in targets_:
            reverse[target].append(node)
    seen.clear()
    for node in reversed(order):
        if node in seen:
            continue
        component, stack = set(), [node]
        seen.add(node)
        while stack:
            current = stack.pop()
            component.add(current)
            for target in reverse[current]:
                if target not in seen:
                    seen.add(target)
                    stack.append(target)
        cyclic = len(component) > 1 or any(target == node for target in graph[node])
        if not cyclic:
            continue
        bounded = any(
            by_id[item].get("instruction") == "REPEAT"
            and by_id[item].get("next") not in component
            for item in component
        )
        if not bounded:
            fail("KLL2-E015", "$.flow.nodes", "Cycle non borné : utilisez REPEAT avec une sortie hors boucle.")


def _validate_node_audio(audio, instruction, path):
    """Références aux voix du catalogue universel : structure seulement.

    L'existence et la publication de la voix sont vérifiées à la
    publication (``learning.kll.v2.audio_refs``), pas à la compilation : une
    leçon peut être compilée avant que l'équipe n'ait enregistré ses voix.
    """
    if not isinstance(audio, dict) or not audio:
        fail("KLL2-E053", path, "Objet audio non vide attendu.")
    unknown = sorted(set(audio) - set(AUDIO_SLOTS))
    if unknown:
        fail("KLL2-E053", path, "Voix inconnues : " + ", ".join(unknown))
    for slot, ref in audio.items():
        slot_path = f"{path}.{slot}"
        if slot in AUDIO_ANSWER_SLOTS and instruction not in {"ASK", "DO"}:
            fail("KLL2-E053", slot_path, "Cette voix n'est permise que sur ASK ou DO.")
        if not isinstance(ref, dict):
            fail("KLL2-E053", slot_path, "Référence objet attendue.")
        if set(ref) != AUDIO_REF_FIELDS:
            fail("KLL2-E053", slot_path, "Champs corpus, concept, locale et variant obligatoires, et seulement eux.")
        if not isinstance(ref["corpus"], str) or not CORPUS_CODE.fullmatch(ref["corpus"]):
            fail("KLL2-E053", f"{slot_path}.corpus", "Code de corpus invalide.")
        if not isinstance(ref["concept"], str) or not AUDIO_CONCEPT.fullmatch(ref["concept"]):
            fail("KLL2-E053", f"{slot_path}.concept", "Concept invalide.")
        if not isinstance(ref["locale"], str) or not LOCALE.fullmatch(ref["locale"]):
            fail("KLL2-E053", f"{slot_path}.locale", "Locale BCP 47 explicite obligatoire.")
        variant = ref["variant"]
        if not isinstance(variant, str) or len(variant) > 120 or variant != variant.strip():
            fail("KLL2-E053", f"{slot_path}.variant", "Variante de 120 caractères au plus, sans espace de bord.")


def _validate_route(route, path):
    if not isinstance(route, dict):
        fail("KLL2-E080", path, "Route objet attendue.")
    if set(route) == {"when", "goto"}:
        validate_condition(route["when"], f"{path}.when")
        _id(route["goto"], f"{path}.goto")
        return
    if set(route) == {"otherwise"} and isinstance(route["otherwise"], dict) and set(route["otherwise"]) == {"goto"}:
        _id(route["otherwise"]["goto"], f"{path}.otherwise.goto")
        return
    fail("KLL2-E080", path, "Route when/goto ou otherwise/goto attendue.")


def _validate_language_policy(source):
    """La leçon adulte déclare ses rôles linguistiques; le runtime ne les invente jamais."""
    policy = source.get("language_policy")
    if policy is None:
        return None

    mode = policy.get("mode") if isinstance(policy, dict) else None
    adult = source.get("pedagogy", {}).get("policy_version") == "adult-functional-bilingual-v1"

    if adult or mode == "bilingual_transition":
        _closed(policy, {"mode", "guidance", "literacy", "target", "fallback"}, "$.language_policy")
        if policy.get("mode") != "bilingual_transition":
            fail("KLL2-E090", "$.language_policy.mode", "Mode bilingual_transition obligatoire.")
        for role in LANGUAGE_ROLES:
            value = policy.get(role)
            _closed(value, {"locale", "required_modalities"}, f"$.language_policy.{role}")
            if not isinstance(value.get("locale"), str) or not LOCALE.fullmatch(value["locale"]):
                fail("KLL2-E090", f"$.language_policy.{role}.locale", "Locale BCP 47 explicite obligatoire.")
            modalities = value.get("required_modalities")
            if not isinstance(modalities, list) or not modalities or set(modalities) - {"text", "audio"}:
                fail("KLL2-E090", f"$.language_policy.{role}.required_modalities", "Modalités text/audio obligatoires.")
        _closed(policy.get("fallback"), {"allow_silent_language_change"}, "$.language_policy.fallback")
        if policy["fallback"].get("allow_silent_language_change") is not False:
            fail("KLL2-E090", "$.language_policy.fallback", "Le changement silencieux de langue est interdit.")
        if "audio" not in policy["guidance"]["required_modalities"]:
            fail("KLL2-E091", "$.language_policy.guidance.required_modalities", "Le guidage adulte doit exiger un audio validé.")
        return policy

    # Mode unilingue ou formel (ex: formal_instruction ou monolingual)
    _closed(policy, {"mode", "guidance", "literacy", "target", "fallback"}, "$.language_policy")
    if mode not in {"monolingual", "formal_instruction"}:
        fail("KLL2-E090", "$.language_policy.mode", "Mode monolingual, formal_instruction ou bilingual_transition attendu.")

    guidance = policy.get("guidance")
    if not isinstance(guidance, dict):
        fail("KLL2-E090", "$.language_policy.guidance", "Guidance obligatoire dans la politique linguistique.")
    _closed(guidance, {"locale", "required_modalities"}, "$.language_policy.guidance")
    if not isinstance(guidance.get("locale"), str) or not LOCALE.fullmatch(guidance["locale"]):
        fail("KLL2-E090", "$.language_policy.guidance.locale", "Locale BCP 47 explicite obligatoire.")
    modalities = guidance.get("required_modalities", ["text"])
    if not isinstance(modalities, list) or set(modalities) - {"text", "audio"}:
        fail("KLL2-E090", "$.language_policy.guidance.required_modalities", "Modalités text/audio valides attendues.")

    for optional_role in ("literacy", "target"):
        if optional_role in policy:
            val = policy[optional_role]
            _closed(val, {"locale", "required_modalities"}, f"$.language_policy.{optional_role}")
            if not isinstance(val.get("locale"), str) or not LOCALE.fullmatch(val["locale"]):
                fail("KLL2-E090", f"$.language_policy.{optional_role}.locale", "Locale BCP 47 explicite obligatoire.")
    return policy


def _validate_education_contract(source, language_policy):
    education = source.get("education")
    audience = source.get("audience")
    _closed(audience, {"profiles"}, "$.audience")
    profiles = audience.get("profiles")
    if not isinstance(profiles, list) or not profiles or set(profiles) - AUDIENCES:
        fail("EDU-S001", "$.audience", "Public child, adolescent ou adult obligatoire.")
    if len(profiles) != len(set(profiles)):
        fail("EDU-S001", "$.audience.profiles", "Un public ne peut être déclaré qu'une fois.")
    if not isinstance(education, dict):
        fail("EDU-S001", "$.education", "Contrat éducatif obligatoire.")
    system = education.get("system")
    policy_code = education.get("policy_code")
    policy = PATHWAY_POLICIES.get(policy_code)
    if policy is None or policy.education_system != system:
        fail("EDU-S002", "$.education.policy_code", "Politique éducative inconnue ou incompatible.")
    if not set(profiles).issubset(policy.allowed_audiences):
        fail("EDU-S001", "$.audience", "Public incompatible avec la politique éducative.")
    if system == "formal":
        _closed(education, {"system", "country", "curriculum", "grade", "subject", "competency", "pathway", "pathway_version", "policy_code"}, "$.education")
        for key in ("country", "curriculum", "grade", "subject", "competency", "pathway"):
            if not isinstance(education.get(key), str) or not education[key].strip():
                fail("EDU-F001", f"$.education.{key}", "Contexte formel obligatoire.")
        if type(education.get("pathway_version")) is not int or education["pathway_version"] < 1:
            fail("EDU-F004", "$.education.pathway_version", "Version positive du parcours obligatoire.")
        if curriculum := source.get("curriculum"):
            pairs = (("country_pack", "country"), ("grade", "grade"), ("program_subject", "subject"), ("primary_competency", "competency"))
            for curriculum_key, education_key in pairs:
                if curriculum.get(curriculum_key) != education.get(education_key):
                    fail("EDU-F003", f"$.education.{education_key}", "Le curriculum et le contrat formel doivent être identiques.")
        if language_policy is not None and language_policy.get("mode") == "bilingual_transition":
            fail("EDU-F002", "$.language_policy", "La politique bilingue adulte ne peut pas accompagner une leçon formelle.")
        return
    if system != "non_formal":
        fail("EDU-S002", "$.education.system", "Système formal ou non_formal obligatoire.")
    _closed(education, {"system", "pathway", "pathway_version", "policy_code", "functional_goal", "competency"}, "$.education")
    for key in ("pathway", "competency"):
        if not isinstance(education.get(key), str) or not education[key].strip():
            fail("EDU-N001", f"$.education.{key}", "Parcours et compétence non formels obligatoires.")
    if type(education.get("pathway_version")) is not int or education["pathway_version"] < 1:
        fail("EDU-N004", "$.education.pathway_version", "Version positive du parcours obligatoire.")
    if policy.requires_functional_goal and (not isinstance(education.get("functional_goal"), str) or not education["functional_goal"].strip()):
        fail("EDU-N001", "$.education.functional_goal", "Objectif fonctionnel obligatoire.")
    context = source.get("context")
    if policy.requires_context:
        _closed(context, {"domain"}, "$.context")
        if not isinstance(context.get("domain"), str) or not context["domain"].strip():
            fail("EDU-N002", "$.context.domain", "Contexte fonctionnel obligatoire.")
    elif context is not None:
        _closed(context, {"domain"}, "$.context")
    if policy.requires_language_policy and language_policy is None:
        fail("EDU-N003", "$.language_policy", "Politique linguistique obligatoire pour ce parcours.")
    if not policy.requires_language_policy and language_policy is not None:
        fail("EDU-N003", "$.language_policy", "Politique linguistique incompatible avec ce parcours.")


def validate_source(source, *, registry=None, asset_root=None, require_physical_assets=False):
    registry = registry or CapabilityRegistry()
    _closed(source, ROOT_FIELDS, "$")
    if source.get("language") != "kalan.lesson" or source.get("language_version") != "0.2":
        fail("KLL2-E001", "$", "Document kalan.lesson v0.2 attendu.")

    lesson = source.get("lesson")
    _closed(lesson, {"code", "version", "title_key", "estimated_minutes"}, "$.lesson")
    _id(lesson.get("code"), "$.lesson.code")
    if type(lesson.get("version")) is not int or lesson["version"] < 1:
        fail("KLL2-E002", "$.lesson.version", "Version entière positive attendue.")
    _id(lesson.get("title_key"), "$.lesson.title_key")
    if type(lesson.get("estimated_minutes")) is not int or not 1 <= lesson["estimated_minutes"] <= 240:
        fail("KLL2-E002", "$.lesson.estimated_minutes", "Durée 1..240 attendue.")

    curriculum = source.get("curriculum")
    _closed(curriculum, {"country_pack", "grade", "program_subject", "primary_competency", "prerequisites"}, "$.curriculum")
    for key in ("country_pack", "grade", "program_subject", "primary_competency"):
        if not isinstance(curriculum.get(key), str) or not curriculum[key]:
            fail("KLL2-E002", f"$.curriculum.{key}", "Valeur obligatoire.")
    if not isinstance(curriculum.get("prerequisites"), list):
        fail("KLL2-E002", "$.curriculum.prerequisites", "Liste attendue.")

    pedagogy = source.get("pedagogy")
    _closed(pedagogy, {"decision_engine", "policy_version", "objectives"}, "$.pedagogy")
    if pedagogy.get("decision_engine") != "learning":
        fail("KLL2-E070", "$.pedagogy.decision_engine", "learning doit rester l'autorité.")
    if pedagogy.get("policy_version") not in POLICIES:
        fail("KLL2-E070", "$.pedagogy.policy_version", "Politique inconnue.")
    if not isinstance(pedagogy.get("objectives"), list) or not pedagogy["objectives"]:
        fail("KLL2-E030", "$.pedagogy.objectives", "Objectifs obligatoires.")

    language_policy = _validate_language_policy(source)
    _validate_education_contract(source, language_policy)

    messages = source.get("messages")
    if not isinstance(messages, dict):
        fail("KLL2-E002", "$.messages", "Catalogue objet attendu.")
    for key, message in messages.items():
        _id(key, f"$.messages.{key}")
        if language_policy:
            _closed(message, {"text_key", "language_role", "purpose", "allow_ai_rephrase"}, f"$.messages.{key}")
            if message.get("language_role") not in LANGUAGE_ROLES:
                fail("KLL2-E090", f"$.messages.{key}.language_role", "Rôle guidance, literacy ou target obligatoire.")
            if type(message.get("allow_ai_rephrase")) is not bool:
                fail("KLL2-E002", f"$.messages.{key}.allow_ai_rephrase", "Drapeau de reformulation obligatoire.")
        else:
            _closed(message, {"text_key", "fallback_text", "audio_asset", "human_validated", "purpose", "allow_ai_rephrase"}, f"$.messages.{key}")
        _id(message.get("text_key"), f"$.messages.{key}.text_key")
        purpose = message.get("purpose")
        if purpose is not None and purpose not in MESSAGE_PURPOSES:
            fail("KLL2-E093", f"$.messages.{key}.purpose", "Intention narrative inconnue.")
        if not language_policy:
            if not isinstance(message.get("fallback_text"), str) or not message["fallback_text"].strip():
                fail("KLL2-E002", f"$.messages.{key}.fallback_text", "Texte de repli obligatoire.")
            if type(message.get("human_validated")) is not bool or type(message.get("allow_ai_rephrase")) is not bool:
                fail("KLL2-E002", f"$.messages.{key}", "Drapeaux de validation obligatoires.")

    assets = source.get("assets")
    if not isinstance(assets, dict):
        fail("KLL2-E002", "$.assets", "Catalogue objet attendu.")
    for key, asset in assets.items():
        _id(key, f"$.assets.{key}")
        _closed(asset, {"path", "mime_type", "offline_ready", "bytes", "sha256", "human_validated"}, f"$.assets.{key}")
        path = asset.get("path")
        if not isinstance(path, str) or not path or "://" in path or path.startswith(("/", "\\")) or ".." in path.split("/"):
            fail("KLL2-E050", f"$.assets.{key}.path", "Chemin relatif au pack obligatoire.")
        if not isinstance(asset.get("mime_type"), str) or "/" not in asset["mime_type"]:
            fail("KLL2-E002", f"$.assets.{key}.mime_type", "Type MIME invalide.")
        if type(asset.get("offline_ready")) is not bool or type(asset.get("bytes")) is not int or asset["bytes"] < 0:
            fail("KLL2-E002", f"$.assets.{key}", "Métadonnées offline invalides.")
        if not isinstance(asset.get("sha256"), str) or not SHA256.fullmatch(asset["sha256"]):
            fail("KLL2-E050", f"$.assets.{key}.sha256", "SHA-256 obligatoire.")
        if asset["mime_type"].startswith("audio/") and asset.get("human_validated") is not True:
            fail("KLL2-E051", f"$.assets.{key}.human_validated", "Audio validé humainement obligatoire.")
        if require_physical_assets:
            if asset_root is None:
                fail("KLL2-E052", "$.assets", "Racine physique des assets obligatoire.")
            racine = Path(asset_root).resolve()
            fichier = (racine / path).resolve()
            try:
                fichier.relative_to(racine)
            except ValueError:
                fail("KLL2-E052", f"$.assets.{key}.path", "Asset extérieur à la racine.")
            if not fichier.is_file():
                fail("KLL2-E052", f"$.assets.{key}.path", "Fichier physique absent.")
            contenu = fichier.read_bytes()
            if len(contenu) != asset["bytes"]:
                fail("KLL2-E052", f"$.assets.{key}.bytes", "Taille physique différente.")
            if hashlib.sha256(contenu).hexdigest() != asset["sha256"]:
                fail("KLL2-E052", f"$.assets.{key}.sha256", "Empreinte physique différente.")

    flow = source.get("flow")
    _closed(flow, {"entry", "nodes"}, "$.flow")
    nodes = flow.get("nodes")
    if not isinstance(nodes, list) or not nodes:
        fail("KLL2-E002", "$.flow.nodes", "Liste non vide obligatoire.")
    by_id = {}
    science_count = 0
    science_bytes = 0
    for index, node in enumerate(nodes):
        path = f"$.flow.nodes[{index}]"
        _closed(node, NODE_ALLOWED, path)
        node_id = _id(node.get("id"), f"{path}.id")
        if node_id in by_id:
            fail("KLL2-E010", f"{path}.id", "Nœud dupliqué.")
        by_id[node_id] = node
        instruction = node.get("instruction")
        if instruction not in INSTRUCTIONS:
            fail("KLL2-E002", f"{path}.instruction", "Instruction inconnue.")
        if node.get("phase") not in PHASES:
            fail("KLL2-E002", f"{path}.phase", "Phase inconnue.")
        missing = NODE_FIELDS[instruction] - set(node)
        if missing:
            fail("KLL2-E002", path, "Champs obligatoires absents : " + ", ".join(sorted(missing)))
        # Une leçon adulte ne doit jamais tomber sur une instruction
        # technique non localisée. Les nœuds de contrôle purs (BRANCH, WAIT,
        # PLAY) peuvent rester silencieux ; chaque écran qui attend une
        # action ou marque une étape porte une intention linguistique.
        if language_policy and instruction in {
            "SHOW", "DO", "ASK", "REMEDIATE", "REPEAT", "EVALUATE", "CHECKPOINT", "COMPLETE"
        } and not isinstance(node.get("message"), str):
            fail(
                "KLL2-E092", f"{path}.message",
                "Chaque étape adulte visible doit référencer un message localisé.",
            )
        if "composition" in node:
            if "scene" in node: fail("KLL2-E002", path, "scene and composition are mutually exclusive.")
            validate_composition(node["composition"], instruction, assets)
        if "scene" in node:
            validate_scene(node["scene"], instruction, assets)
        if "science" in node:
            ids = validate_science_blocks(node["science"], instruction, f"{path}.science")
            science_count += len(ids)
            if science_count > MAX_BLOCKS_PER_LESSON:
                fail("KLL2-SCI001", path, "Trop de composants scientifiques dans la leçon.")
            science_bytes += storage_bytes(node["science"])
        if "audio" in node:
            _validate_node_audio(node["audio"], instruction, f"{path}.audio")
        role = node.get("evidence_role", "NONE")
        if role not in EVIDENCE_ROLES:
            fail("KLL2-E030", f"{path}.evidence_role", "Rôle de preuve inconnu.")
        if instruction in {"DO", "ASK"}:
            capability = registry.get(node.get("capability", ""))
            if capability is None:
                fail("KLL2-E040", f"{path}.capability", "Capacité inconnue.")
            if not capability.available:
                fail("KLL2-E041", f"{path}.capability", "Capacité indisponible.")
            try:
                registry.validate(CapabilityInstance(node["capability"], node["capability_version"], node["with"]))
            except (CapabilityContractError, TypeError, ValueError) as error:
                fail("KLL2-E042", f"{path}.with", str(error))
        if instruction == "EVALUATE" and node.get("evaluator") != "learning":
            fail("KLL2-E070", f"{path}.evaluator", "L'évaluation officielle appartient à learning.")
        if instruction == "REPEAT" and (type(node.get("maximum")) is not int or not 1 <= node["maximum"] <= 10):
            fail("KLL2-E013", f"{path}.maximum", "Répétition bornée entre 1 et 10.")
        if instruction == "WAIT" and (type(node.get("duration_ms")) is not int or not 0 <= node["duration_ms"] <= 30_000):
            fail("KLL2-E002", f"{path}.duration_ms", "Durée 0..30000 ms attendue.")
        if instruction == "REMEDIATE":
            errors = node.get("for_errors")
            if not isinstance(errors, list) or not errors or any(not isinstance(item, str) or not ERROR.fullmatch(item) for item in errors):
                fail("KLL2-E030", f"{path}.for_errors", "Codes d'erreur structurés obligatoires.")
            strategies = node.get("allowed_strategies")
            if not isinstance(strategies, list) or not strategies or set(strategies) - REMEDIATION_STRATEGIES:
                fail("KLL2-E070", f"{path}.allowed_strategies", "Stratégie inconnue.")
        routes = node.get("routes", [])
        if routes and (not isinstance(routes, list) or not routes):
            fail("KLL2-E080", f"{path}.routes", "Liste de routes attendue.")
        for route_index, route in enumerate(routes):
            _validate_route(route, f"{path}.routes[{route_index}]")
        if routes and not any("otherwise" in route for route in routes):
            fail("KLL2-E080", f"{path}.routes", "Route otherwise obligatoire.")
        if instruction == "COMPLETE" and targets(node):
            fail("KLL2-E012", path, "COMPLETE doit être terminal.")

    entry = _id(flow.get("entry"), "$.flow.entry")
    if entry not in by_id:
        fail("KLL2-E012", "$.flow.entry", "Entrée inexistante.")
    for node_id, node in by_id.items():
        for target in targets(node):
            if target not in by_id:
                fail("KLL2-E012", f"$.flow.nodes.{node_id}", f"Cible inexistante : {target}.")
        if node.get("message") and node["message"] not in messages:
            fail("KLL2-E050", f"$.flow.nodes.{node_id}.message", "Message introuvable.")
        if node.get("asset") and node["asset"] not in assets:
            fail("KLL2-E050", f"$.flow.nodes.{node_id}.asset", "Asset introuvable.")
        config = node.get("with", {})
        for key in ("asset", "audio", "source"):
            reference = config.get(key) if isinstance(config, dict) else None
            if reference and reference not in assets:
                fail("KLL2-E050", f"$.flow.nodes.{node_id}.with.{key}", "Ressource non déclarée.")

    for key, message in messages.items():
        audio = message.get("audio_asset")
        if audio and audio not in assets:
            fail("KLL2-E050", f"$.messages.{key}.audio_asset", "Audio introuvable.")
        if audio and message.get("human_validated") is not True:
            fail("KLL2-E051", f"$.messages.{key}", "Audio non validé humainement.")

    completion = source.get("completion")
    _closed(completion, {"required_competencies", "evidence_policy", "on_success", "on_incomplete"}, "$.completion")
    if not isinstance(completion.get("required_competencies"), list) or not completion["required_competencies"]:
        fail("KLL2-E030", "$.completion.required_competencies", "Compétence obligatoire.")
    if completion.get("evidence_policy") != "server_verified":
        fail("KLL2-E070", "$.completion.evidence_policy", "Preuve serveur obligatoire.")

    offline = source.get("offline")
    _closed(offline, {"required", "maximum_bytes"}, "$.offline")
    if type(offline.get("required")) is not bool or type(offline.get("maximum_bytes")) is not int or offline["maximum_bytes"] < 0:
        fail("KLL2-E060", "$.offline", "Contrat offline invalide.")
    required_assets = set()
    for node in nodes:
        required_assets.update(scene_asset_ids(node))
        if "composition" in node: required_assets.update(composition_assets(node["composition"]))
        if node.get("asset"): required_assets.add(node["asset"])
        config = node.get("with", {})
        for key in ("asset", "audio", "source"):
            if isinstance(config, dict) and config.get(key) in assets: required_assets.add(config[key])
        if node.get("message"):
            audio = messages[node["message"]].get("audio_asset")
            if audio: required_assets.add(audio)
    if offline["required"]:
        for key in required_assets:
            if not assets[key]["offline_ready"]:
                fail("KLL2-E060", f"$.assets.{key}", "Ressource non disponible offline.")
        total = sum(assets[key]["bytes"] for key in required_assets) + science_bytes
        if total > offline["maximum_bytes"]:
            fail("KLL2-E060", "$.offline.maximum_bytes", f"Budget dépassé : {total} octets.")

    visited, queue = set(), deque([entry])
    while queue:
        current = queue.popleft()
        if current in visited: continue
        visited.add(current)
        queue.extend(target for target in targets(by_id[current]) if target in by_id)
    unreachable = sorted(set(by_id) - visited)
    if unreachable:
        fail("KLL2-E011", "$.flow.nodes", "Nœuds inaccessibles : " + ", ".join(unreachable))
    can_finish = {key for key, node in by_id.items() if node["instruction"] == "COMPLETE"}
    if not can_finish:
        fail("KLL2-E014", "$.flow.nodes", "COMPLETE obligatoire.")
    changed = True
    while changed:
        before = len(can_finish)
        can_finish.update(key for key, node in by_id.items() if any(target in can_finish for target in targets(node)))
        changed = len(can_finish) != before
    trapped = sorted(visited - can_finish)
    if trapped:
        fail("KLL2-E014", "$.flow.nodes", "Aucun chemin vers COMPLETE : " + ", ".join(trapped))
    _assert_bounded_cycles(by_id)
    return source
