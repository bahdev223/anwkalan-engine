"""Compilation KLL Source v0.2 vers Lesson IR v2 vérifiable."""

from copy import deepcopy

from ...capability_runtime import CapabilityInstance, CapabilityRegistry, DeviceCapabilities

from ..integrity import sha256_payload
from .validator import targets, validate_source
from .scene import scene_asset_ids
from .composition import composition_assets
from .science import FEATURE, CONTRACT, compiled_blocks, storage_bytes
from .errors import fail


def _fallback_config(capability, config):
    if capability == "listen":
        return {key: config[key] for key in ("text", "audio") if key in config}
    if capability == "listen_repeat":
        return {key: config[key] for key in ("text", "asset", "audio", "attempts") if key in config}
    return deepcopy(config)


def _resolve(registry, node, device, renderer):
    requested = registry.get(node["capability"])
    executable = requested
    seen = set()
    while executable and executable.key not in seen:
        seen.add(executable.key)
        renderer_ok = renderer in executable.renderers
        network_ok = device.online or executable.offline_policy != "requires_network"
        if renderer_ok and network_ok and device.supports(executable.requirements):
            break
        executable = registry.get(executable.fallback) if executable.fallback else None
    if executable is None:
        from .errors import fail
        fail("KLL2-E043", f"$.flow.nodes.{node['id']}.capability", "Capacité inexécutable sans repli.")
    config = _fallback_config(executable.key, node["with"])
    registry.validate(CapabilityInstance(executable.key, 1, config))
    return requested, executable, config


def _edges(nodes):
    edges = []
    for node in nodes:
        for key, kind in (("next", "next"), ("target", "repeat"), ("return_to", "return")):
            if node.get(key): edges.append({"from": node["id"], "kind": kind, "to": node[key]})
        for route in node.get("routes", []):
            if "when" in route:
                edges.append({"from": node["id"], "kind": "conditional", "condition": route["when"], "to": route["goto"]})
            else:
                edges.append({"from": node["id"], "kind": "otherwise", "to": route["otherwise"]["goto"]})
    return edges


def compile_lesson(
    source, *, registry=None, renderer="web", online=False, device_features=(),
    asset_root=None, require_physical_assets=False,
):
    registry = registry or CapabilityRegistry()
    source = deepcopy(source)
    validate_source(
        source, registry=registry, asset_root=asset_root,
        require_physical_assets=require_physical_assets,
    )
    device = DeviceCapabilities.from_values(device_features, online)
    compiled_nodes = {}
    capabilities = set()
    required_messages = set()
    required_assets = set()
    science_bytes = 0
    science_required = False

    for raw in source["flow"]["nodes"]:
        node = deepcopy(raw)
        required_assets.update(scene_asset_ids(node))
        if "composition" in node: required_assets.update(composition_assets(node["composition"]))
        if "science" in node:
            if renderer != "web" or FEATURE not in device.features:
                fail("KLL2-SCI004", f"$.flow.nodes.{node['id']}.science", "Renderer scientifique v1 non déclaré.")
            node["science_ir"] = compiled_blocks(node["science"])
            science_bytes += storage_bytes(node["science"], node["science_ir"])
            science_required = True
        if node["instruction"] in {"DO", "ASK"}:
            requested, executable, config = _resolve(registry, node, device, renderer)
            node["requested_capability"] = requested.key
            node["capability"] = executable.key
            node["capability_version"] = 1
            node["with"] = config
            node["runtime"] = {
                "evaluator": executable.evaluator,
                "offline_policy": executable.offline_policy,
                "renderer": renderer,
            }
            capabilities.add(f"{executable.key}@1")
        if node.get("message"):
            required_messages.add(node["message"])
        if node.get("asset"):
            required_assets.add(node["asset"])
        config = node.get("with", {})
        for key in ("asset", "audio", "source"):
            if isinstance(config, dict) and config.get(key) in source["assets"]:
                required_assets.add(config[key])
        compiled_nodes[node["id"]] = node

    for message_id in required_messages:
        audio = source["messages"][message_id].get("audio_asset")
        if audio:
            required_assets.add(audio)
    capability_list = sorted(capabilities)
    asset_ids = sorted(required_assets)
    manifest_base = {
        "lesson": source["lesson"]["code"],
        "lesson_version": source["lesson"]["version"],
        "education": {
            "system": source["education"]["system"],
            "pathway": source["education"]["pathway"],
            "pathway_version": source["education"]["pathway_version"],
        },
        "required": source["offline"]["required"],
        "capabilities": capability_list,
        "assets": [
            {"id": asset_id, **source["assets"][asset_id]}
            for asset_id in asset_ids
        ],
        "estimated_storage": sum(source["assets"][asset_id]["bytes"] for asset_id in asset_ids) + science_bytes,
    }
    if science_required:
        manifest_base["science_contracts"] = [CONTRACT]
        manifest_base["required_features"] = [FEATURE]
    offline_manifest = {**manifest_base, "manifest_sha256": sha256_payload(manifest_base)}
    unsigned = {
        "schema_version": "kalan.lesson.ir.v2",
        "language_version": "0.2",
        "source": {
            "lesson_code": source["lesson"]["code"],
            "lesson_version": source["lesson"]["version"],
        },
        "policy": {
            "decision_engine": "learning",
            "version": source["pedagogy"]["policy_version"],
        },
        "curriculum": source["curriculum"],
        "education": source["education"],
        "audience": source["audience"],
        "objectives": source["pedagogy"]["objectives"],
        "entry": source["flow"]["entry"],
        "nodes": compiled_nodes,
        "edges": _edges(list(compiled_nodes.values())),
        "required_capabilities": capability_list,
        "required_messages": sorted(required_messages),
        "required_assets": asset_ids,
        "messages": source["messages"],
        "assets": source["assets"],
        "completion": source["completion"],
        "offline_manifest": offline_manifest,
    }
    if science_required:
        unsigned["required_science_contracts"] = [CONTRACT]
    if source.get("context") is not None:
        unsigned["context"] = source["context"]
    if source.get("language_policy") is not None:
        unsigned["language_policy"] = source["language_policy"]
    return {
        **unsigned,
        "integrity": {
            "algorithm": "sha256",
            "source_sha256": sha256_payload(source),
            "payload_sha256": sha256_payload(unsigned),
        },
    }
