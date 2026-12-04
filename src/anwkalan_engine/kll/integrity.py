"""Contrat d'intégrité KLL : une seule forme canonique, partout.

Toutes les empreintes KLL (source, Lesson IR, manifeste hors ligne, révision
d'un paquet) sont le SHA-256 de la forme canonique JCS (RFC 8785) du document :

* clés d'objet triées par unités de code UTF-16, comme ``Array.prototype.sort`` ;
* nombres écrits comme ``Number.prototype.toString`` en JavaScript (``1.0`` → ``1``,
  ``1e-7`` → ``1e-7``, ``1e21`` → ``1e+21``) ;
* aucun espace, chaînes en UTF-8 sans échappement ASCII.

C'est exactement ce que produisent ``JSON.stringify`` et un tri des clés côté
Web et mobile : un runtime TypeScript recalcule donc la même empreinte que le
compilateur Python, octet pour octet. Les vecteurs de conformité
``data/kll/integrity/v1/vectors.json`` le prouvent pour chaque implémentation.

Avant cette version, l'Engine hachait ``json.dumps(sort_keys=True)``, qui écrit
``1.0`` là où JavaScript écrit ``1``. Une IR signée ainsi reste vérifiable
(``allow_legacy=True``) mais toute nouvelle compilation signe en JCS.
"""

import hashlib
import json
import math
from copy import deepcopy
from decimal import Decimal

CANONICALIZATION = "jcs-rfc8785"
LEGACY_CANONICALIZATION = "python-sort-keys"
# Au-delà, un entier n'a plus de représentation exacte en double IEEE 754 :
# un runtime JavaScript lirait une autre valeur que celle qui a été signée.
MAX_SAFE_INTEGER = 2**53 - 1


def _number(value: float) -> str:
    if not math.isfinite(value):
        raise ValueError("Un nombre non fini ne peut pas être signé.")
    if value == 0:
        return "0"
    magnitude = abs(value)
    if 1e-6 <= magnitude < 1e21:
        text = format(Decimal(repr(value)), "f")
        return text.rstrip("0").rstrip(".") if "." in text else text
    mantissa, exponent = repr(value).lower().split("e")
    if mantissa.endswith(".0"):
        mantissa = mantissa[:-2]
    power = int(exponent)
    return f"{mantissa}e{'+' if power >= 0 else '-'}{abs(power)}"


def _utf16_key(key: str) -> bytes:
    return key.encode("utf-16-be", "surrogatepass")


def canonical_json(value) -> str:
    """Forme canonique JCS (RFC 8785) d'un document JSON."""
    if isinstance(value, dict):
        for key in value:
            if not isinstance(key, str):
                raise TypeError("Les clés d'un document signé doivent être des chaînes.")
        return "{" + ",".join(
            json.dumps(key, ensure_ascii=False) + ":" + canonical_json(value[key])
            for key in sorted(value, key=_utf16_key)
        ) + "}"
    if isinstance(value, (list, tuple)):
        return "[" + ",".join(canonical_json(item) for item in value) + "]"
    if isinstance(value, bool) or value is None or isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, int):
        if abs(value) > MAX_SAFE_INTEGER:
            raise ValueError("Entier hors de la plage portable (±2^53-1).")
        return str(value)
    if isinstance(value, float):
        return _number(value)
    raise TypeError(f"Type non signable : {type(value).__name__}.")


def legacy_canonical_json(value) -> str:
    """Ancienne forme Python, conservée uniquement pour vérifier l'existant."""
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"), sort_keys=True)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_payload(value) -> str:
    return sha256_text(canonical_json(value))


def _matches(expected, value, allow_legacy: bool) -> bool:
    if not isinstance(expected, str):
        return False
    try:
        if expected == sha256_payload(value):
            return True
        return allow_legacy and expected == sha256_text(legacy_canonical_json(value))
    except (TypeError, ValueError):
        return False


def unsigned_ir(value):
    payload = deepcopy(value)
    payload.pop("integrity", None)
    return payload


def verify_ir_integrity(value, *, allow_legacy: bool = True) -> bool:
    """Vérifie ``integrity.payload_sha256`` d'une Lesson IR (v1 ou v2)."""
    integrity = value.get("integrity") if isinstance(value, dict) else None
    if not isinstance(integrity, dict):
        return False
    return _matches(integrity.get("payload_sha256"), unsigned_ir(value), allow_legacy)


def verify_offline_manifest(manifest, *, allow_legacy: bool = True) -> bool:
    """Vérifie ``manifest_sha256`` d'un manifeste hors ligne KLL."""
    if not isinstance(manifest, dict):
        return False
    unsigned = {key: item for key, item in manifest.items() if key != "manifest_sha256"}
    return _matches(manifest.get("manifest_sha256"), unsigned, allow_legacy)


def verify_source_digest(ir, source, *, allow_legacy: bool = True) -> bool:
    """Vérifie que ``integrity.source_sha256`` désigne bien cette source."""
    integrity = ir.get("integrity") if isinstance(ir, dict) else None
    if not isinstance(integrity, dict):
        return False
    return _matches(integrity.get("source_sha256"), source, allow_legacy)
