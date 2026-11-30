"""Point d'entrée explicite de validation KLL v0.1."""

from .compiler import KLLCompiler
from .contracts import CompileTarget
from .integrity import sha256_payload


def validate_source(source, *, renderer="web", online=False, device_features=()):
    """Valide complètement une source et retourne son identité stable.

    La validation sémantique de référence est volontairement la même que celle
    du compilateur : un document déclaré valide est donc toujours compilable
    pour la cible demandée.
    """

    target = CompileTarget.from_values(renderer, online, device_features)
    compiled = KLLCompiler().compile(source, target)
    return {
        "valid": True,
        "source_sha256": sha256_payload(source),
        "lesson_id": compiled["lesson"]["id"],
        "required_capabilities": compiled["required_capabilities"],
    }
