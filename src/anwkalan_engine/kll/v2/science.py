"""Versioned scientific stimuli embedded in ordinary KLL nodes.

The existing ASK/DO capability remains the answer contract. A science block is
not itself a source of mastery evidence until a trusted grading adapter exists.
"""
from ...science import ScienceContractError, compile_component, validate
from ..integrity import canonical_json
from .errors import fail

FEATURE = "science_component_v1"
CONTRACT = "kll.science.component.v1"
VISIBLE = frozenset({"SHOW", "ASK", "DO", "REMEDIATE"})
MAX_BLOCKS_PER_NODE = 4
MAX_BLOCKS_PER_LESSON = 32


def validate_science_blocks(blocks, instruction, path):
    if instruction not in VISIBLE:
        fail("KLL2-SCI001", path, "Bloc scientifique interdit sur cette instruction.")
    if not isinstance(blocks, list) or not 1 <= len(blocks) <= MAX_BLOCKS_PER_NODE:
        fail("KLL2-SCI001", path, "Liste de 1 à 4 composants attendue.")
    ids = set()
    for index, component in enumerate(blocks):
        item_path = f"{path}[{index}]"
        try:
            validate(component)
        except ScienceContractError as error:
            fail("KLL2-SCI002", item_path, str(error))
        if component["id"] in ids:
            fail("KLL2-SCI002", item_path, "Identifiant dupliqué dans le nœud.")
        ids.add(component["id"])
        if component["mode"] not in ("demonstration", "exploration"):
            fail("KLL2-SCI003", item_path, "Notation de paramètres non raccordée : utiliser un stimulus demonstration/exploration et la capacité ASK/DO existante.")
    return ids


def compiled_blocks(blocks):
    return [compile_component(component) for component in blocks]


def storage_bytes(blocks, compiled=None):
    if compiled is None:
        compiled = compiled_blocks(blocks)
    return len(canonical_json({"science": blocks, "science_ir": compiled}).encode("utf-8"))
