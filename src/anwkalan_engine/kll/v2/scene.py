"""Closed, portable static scene contract. No event or animation engine."""
import math

SCENE_INSTRUCTIONS = {"SHOW", "ASK", "DO", "REMEDIATE", "EVALUATE", "COMPLETE"}
IMAGE_MIMES = {"image/png", "image/jpeg", "image/webp", "image/svg+xml"}
FIELDS = {"asset", "label", "role", "x", "y", "width", "height", "scale", "rotation", "z_index"}


def validate_scene(scene, instruction, assets):
    def invalid():
        raise ValueError("Scène KLL invalide : version, calques statiques ou médias incompatibles.")
    if instruction not in SCENE_INSTRUCTIONS or not isinstance(scene, dict) or set(scene) != {"schema", "id", "version", "title", "items"}:
        invalid()
    if scene["schema"] != "studio.scene.v1" or any(type(scene[key]) is not int or not 1 <= scene[key] <= 9007199254740991 for key in ("id", "version")):
        invalid()
    if not isinstance(scene["title"], str) or not scene["title"].strip() or len(scene["title"]) > 200:
        invalid()
    if not isinstance(scene["items"], list) or not 1 <= len(scene["items"]) <= 100:
        invalid()
    for item in scene["items"]:
        if not isinstance(item, dict) or set(item) != FIELDS:
            invalid()
        asset = assets.get(item["asset"]) if isinstance(item["asset"], str) else None
        if not isinstance(asset, dict) or asset.get("mime_type") not in IMAGE_MIMES:
            invalid()
        if not isinstance(item["label"], str) or len(item["label"]) > 300 or not isinstance(item["role"], str) or item["role"] not in {"character", "object", "location", "prop", "action", "decor"}:
            invalid()
        for key, low, high in (("x", 0, 100), ("y", 0, 100), ("width", .1, 20), ("height", .1, 20), ("scale", .1, 5), ("rotation", -360, 360), ("z_index", 0, 10000)):
            value = item[key]
            if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high:
                invalid()
        if type(item["z_index"]) is not int:
            invalid()


def scene_asset_ids(node):
    return [item["asset"] for item in node.get("scene", {}).get("items", [])]
