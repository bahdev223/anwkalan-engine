"""Catalogue fermé des politiques de parcours.

Un parcours choisit une politique par son code.  Les règles ne dépendent jamais
du nom d'un parcours concret (par exemple ``market_autonomy``).
"""
import json
from dataclasses import dataclass
from pathlib import Path
from .shared_paths import SHARED_ROOT


@dataclass(frozen=True)
class PathwayPolicy:
    code: str
    education_system: str
    allowed_audiences: frozenset[str]
    requires_functional_goal: bool = False
    requires_context: bool = False
    requires_language_policy: bool = False


_CATALOGUE = SHARED_ROOT / "education" / "pathway-policies.v1.json"


def _load_policies():
    document = json.loads(_CATALOGUE.read_text(encoding="utf-8"))
    return {
        item["code"]: PathwayPolicy(
            code=item["code"], education_system=item["education_system"],
            allowed_audiences=frozenset(item["allowed_audiences"]),
            requires_functional_goal=item.get("requires_functional_goal", False),
            requires_context=item.get("requires_context", False),
            requires_language_policy=item.get("requires_language_policy", False),
        )
        for item in document["policies"]
    }


PATHWAY_POLICIES = _load_policies()


def get_pathway_policy(code: str) -> PathwayPolicy | None:
    return PATHWAY_POLICIES.get(code)
