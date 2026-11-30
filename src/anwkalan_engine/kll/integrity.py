"""Empreintes canoniques des sources KLL et Lesson IR."""

import hashlib
import json
from copy import deepcopy


def canonical_json(value) -> str:
    return json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
        sort_keys=True,
    )


def sha256_payload(value) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def unsigned_ir(value):
    payload = deepcopy(value)
    payload.pop("integrity", None)
    return payload


def verify_ir_integrity(value) -> bool:
    integrity = value.get("integrity") if isinstance(value, dict) else None
    if not isinstance(integrity, dict):
        return False
    expected = integrity.get("payload_sha256")
    return isinstance(expected, str) and expected == sha256_payload(unsigned_ir(value))
