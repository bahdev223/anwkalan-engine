"""Registre des moteurs pédagogiques réellement jouables.

Studio, le runtime et N'kalan n'ont pas le droit d'avoir chacun leur propre
liste de « types d'activité ». Une capacité est une promesse produit : elle
n'est publiée ici que lorsqu'un renderer enfant la prend effectivement en
charge. Les idées P1/P2 restent donc explicitement indisponibles, au lieu de
devenir des formulaires génériques qui donnent l'illusion d'un moteur.
"""

from dataclasses import asdict, dataclass, field

from .activity_types import ActivityType


@dataclass(frozen=True)
class LearningCapability:
    key: str
    label: str
    tier: str
    activity_types: tuple[str, ...]
    studio_mode: str
    description: str
    available: bool = True
    # Adaptateur auteur concret. Une capacité sans chemin Studio canonique
    # reste visible dans le backlog, mais ne peut pas être publiée.
    studio_adapter: str = ""
    # Contrat portable : les applications clientes reçoivent la même
    # description, puis l'adaptent à leur renderer Web ou natif.
    contract: dict = field(default_factory=dict)
    core_engine: str = ""
    evaluator: str = "completion"
    # Valeurs réellement persistées par ``LearningEvent``. Le Registry décrit
    # ainsi le flux observable, pas une seconde taxonomie théorique.
    analytics_events: tuple[str, ...] = (
        "activity_started",
        "activity_completed",
        "activity_abandoned",
        "answer_correct",
        "answer_incorrect",
        "competency_assessed",
    )
    offline_policy: str = "core_offline"
    requirements: dict = field(default_factory=dict)
    fallback: str | None = None
    degradation: str = "none"
    renderers: tuple[str, ...] = ("web",)
    adapters: tuple[str, ...] = ()
    mcp_available: bool = True
    # Une capability peut activer la couche jeu sans devenir un second type
    # d'activité. Ces champs sont transmis tels quels aux cores Web/Native.
    game_mode: bool = False
    mechanic: str | None = None
    machine: str | None = None
    reward_policy: dict = field(default_factory=dict)
    mastery_policy: dict = field(default_factory=dict)
    renderer_key: str | None = None


def _string(*, enum=None, min_words=None, max_words=None):
    schema = {"type": "string", "minLength": 1}
    if enum is not None:
        schema["enum"] = list(enum)
    if min_words is not None:
        schema["minWords"] = min_words
    if max_words is not None:
        schema["maxWords"] = max_words
    return schema


def _integer(minimum=0, maximum=20):
    return {"type": "integer", "minimum": minimum, "maximum": maximum}


def _boolean():
    return {"type": "boolean"}


def _array(items, minimum=1, maximum=20, unique=False):
    return {
        "type": "array",
        "items": items,
        "minItems": minimum,
        "maxItems": maximum,
        **({"uniqueItems": True} if unique else {}),
    }


def _object(properties, required=()):
    return {
        "type": "object",
        "properties": properties,
        "required": list(required),
        "additionalProperties": False,
    }


def _contract(required, properties, invariants=()):
    """Schéma portable conservant les clés historiques required/optional."""
    required = tuple(required)
    return {
        "type": "object",
        "required": list(required),
        "optional": [key for key in properties if key not in required],
        "properties": properties,
        "additionalProperties": False,
        "invariants": list(invariants),
    }


# Les capacités disponibles sont ancrées dans PrimaryActivityRunner. Ajouter
# une ligne ici sans renderer correspondant serait une promesse mensongère à
# Studio et à N'kalan ; le test ``test_toutes_les_capacites_disponibles...``
# protège ce contrat.
CAPABILITIES = (
    LearningCapability(
        "reading_page", "Page de lecture", "P0",
        (ActivityType.READ,), "template",
        "Page guidée composée de texte.",
        studio_adapter="page_template",
        contract=_contract(("text",), {"text": _string(), "audio": _string()}),
        core_engine="reading_page", evaluator="completion",
        adapters=("audio", "storage"),
    ),
    LearningCapability(
        "image_text", "Illustration et texte", "P0",
        (ActivityType.READ,), "template",
        "Page illustrée accompagnée d'un texte court.",
        studio_adapter="page_template",
        contract=_contract(
            ("asset", "text"),
            {"asset": _string(), "text": _string(), "audio": _string()},
        ),
        core_engine="reading_page", evaluator="completion",
        adapters=("audio", "storage"),
    ),
    LearningCapability(
        "image_page", "Illustration seule", "P0",
        (ActivityType.WATCH,), "template",
        "Page d'observation centrée sur une illustration.",
        studio_adapter="page_template",
        contract=_contract(("asset",), {"asset": _string(), "audio": _string()}),
        core_engine="reading_page", evaluator="completion",
        adapters=("audio", "storage"),
    ),
    LearningCapability(
        "choice", "Choix", "P0", (ActivityType.CHOOSE,), "template",
        "Question avec réponses proposées.",
        studio_adapter="activity_builder",
        contract=_contract(
            ("question", "choices", "expected_answer"),
            {
                "question": _string(),
                "choices": _array(_string(), 2, 8, unique=True),
                "expected_answer": _string(),
                # Présentation mélangée de façon déterministe (graine
                # session:nœud), jamais aléatoire côté serveur.
                "shuffle": _boolean(),
            },
            invariants=({"kind": "member_of", "value": "expected_answer", "collection": "choices"},),
        ),
        core_engine="choice", evaluator="exact_match",
        game_mode=True, mechanic="FIND_ITEM", machine="standard_game_v1",
        reward_policy={"max_stars": 3, "participation_star": False},
        mastery_policy={"threshold": 0.8, "minimum_attempts": 1},
        renderer_key="find_item",
    ),
    LearningCapability(
        "listen", "Écouter", "P0", (ActivityType.LISTEN,), "primitive",
        "Écoute d'une consigne ou d'un modèle audio.",
        studio_adapter="activity_builder",
        contract=_contract(("text",), {"text": _string(), "audio": _string()}),
        core_engine="audio_prompt", adapters=("audio", "storage"),
    ),
    LearningCapability(
        "listen_repeat", "Écouter et répéter", "P0",
        (ActivityType.LISTEN_REPEAT, ActivityType.REPEAT), "primitive",
        "L'enfant écoute puis répète avec le microphone.",
        studio_adapter="activity_builder",
        contract=_contract(
            ("text",),
            {
                "text": _string(), "asset": _string(), "audio": _string(),
                "attempts": _integer(1, 10),
            },
        ),
        core_engine="listen_repeat", evaluator="speech_alignment",
        requirements={"microphone": True}, fallback="listen", degradation="automatic",
        adapters=("audio", "storage"),
    ),
    LearningCapability(
        "read_aloud", "Lire à voix haute", "P0", (ActivityType.READ_ALOUD,),
        "primitive", "Lecture avec transcription et feedback mot à mot.",
        studio_adapter="activity_builder",
        contract=_contract(
            ("text",),
            {
                "text": _string(),
                "asset": _string(),
                "attempts": _integer(1, 10),
                "tolerance": _string(enum=("beginner", "standard", "strict")),
            },
        ),
        core_engine="read_aloud", evaluator="speech_alignment",
        offline_policy="intelligent_input", requirements={"microphone": True, "stt": True},
        fallback="listen_repeat", degradation="automatic", adapters=("audio", "stt", "storage"),
    ),
    LearningCapability(
        "sequence_mastery_check", "Défi de maîtrise en série", "P0+",
        (ActivityType.SPEAK,), "primitive",
        "Présente des items un par un, mesure chaque réponse et remonte les confusions.",
        studio_adapter="sequence_mastery_check_form",
        contract=_contract(
            (
                "items", "presentation", "response", "mode", "success_percent",
                "attempts_per_item", "auto_advance", "dimension",
            ),
            {
                "items": _array(_string(), 2, 40, unique=True),
                "presentation": _string(enum=("sequential", "random")),
                "response": _string(enum=("voice",)),
                "mode": _string(enum=("discovery", "challenge", "boss", "difficult")),
                "success_percent": _integer(1, 100),
                "attempts_per_item": _integer(1, 3),
                "auto_advance": _boolean(),
                "dimension": _string(
                    enum=("recognition", "sound_recognition", "pronunciation", "reading")
                ),
                "feedback_sound": _string(enum=("cling", "none")),
                "prompt": _string(),
            },
        ),
        core_engine="sequence_mastery",
        evaluator="sequence_mastery",
        offline_policy="intelligent_input",
        requirements={"microphone": True, "stt": True},
        fallback="listen_repeat",
        degradation="automatic",
        adapters=("audio", "stt", "storage"),
        game_mode=True, mechanic="PRONOUNCE_SEQUENCE", machine="standard_game_v1",
        reward_policy={"max_stars": 3, "participation_star": False},
        mastery_policy={"threshold": 0.8, "minimum_attempts": 3},
        renderer_key="pronounce_sequence",
    ),
    LearningCapability(
        "trace_character", "Tracer un caractère", "P0",
        (ActivityType.TRACE, ActivityType.TRACE_CHARACTER), "primitive",
        "Tracé guidé d'une lettre, d'un chiffre ou d'un symbole.",
        studio_adapter="trace_character_form",
        contract=_contract(
            ("character", "case"),
            {
                "character": _string(enum=tuple("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz")),
                "case": _string(enum=("uppercase", "lowercase")),
                "guidance": _string(enum=("strong", "medium", "free")),
                "attempts": _integer(1, 10),
                "show_demo": _boolean(),
            },
            invariants=({"kind": "character_case", "character": "character", "case": "case"},),
        ),
        core_engine="alphabet_tracing", evaluator="stroke_completion",
        adapters=("storage",),
        game_mode=True, mechanic="TRACE", machine="standard_game_v1",
        reward_policy={"max_stars": 3, "participation_star": False},
        mastery_policy={"threshold": 0.8, "minimum_attempts": 1},
        renderer_key="trace",
    ),
    LearningCapability(
        "trace_number", "Tracer un nombre", "P0",
        (ActivityType.NUMBER_WRITING,), "primitive",
        "Tracé guidé d'un chiffre avec le même moteur de gestes.",
        studio_adapter="trace_number_form",
        contract=_contract(
            ("number",),
            {
                "number": _string(enum=tuple("0123456789")),
                "guidance": _string(enum=("strong", "medium", "free")),
                "attempts": _integer(1, 10),
                "show_demo": _boolean(),
            },
        ),
        core_engine="alphabet_tracing", evaluator="stroke_completion",
        adapters=("storage",),
        game_mode=True, mechanic="TRACE", machine="standard_game_v1",
        reward_policy={"max_stars": 3, "participation_star": False},
        mastery_policy={"threshold": 0.8, "minimum_attempts": 1},
        renderer_key="trace",
    ),
    LearningCapability(
        "trace_sequence", "Tracer une lettre, un mot ou un nombre", "P0",
        (ActivityType.TRACE, ActivityType.NUMBER_WRITING, ActivityType.COPY_WORD),
        "primitive",
        "Composer une séquence de caractères choisie par l'auteur et en capturer chaque tracé.",
        studio_adapter="trace_sequence_form",
        contract=_contract(
            ("target",),
            {
                "target": {"type": "string", "minLength": 1, "maxLength": 24},
                "guidance": _string(enum=("strong", "medium", "free")),
                "show_demo": _boolean(),
            },
        ),
        core_engine="handwriting_sequence",
        evaluator="stroke_completion",
        offline_policy="core_offline",
        adapters=("storage",),
        renderers=("web", "mobile"),
        game_mode=False,
        renderer_key="trace_sequence",
        # Les traces du client ne sont pas reconnues comme preuve serveur.
        # Le moteur peut attester une pratique, jamais une maîtrise.
    ),
    LearningCapability(
        "writing_board", "Tableau d'écriture libre", "P0",
        (ActivityType.WRITE,), "primitive",
        "Écriture libre au doigt ou au stylet.",
        studio_adapter="writing_board_form",
        contract=_contract(
            ("text",),
            {"text": _string(), "board_command": {"type": "object"}},
        ),
        core_engine="writing_board", evaluator="completion",
    ),
    LearningCapability(
        "copy_word", "Copier un mot", "P0", (ActivityType.COPY_WORD,), "primitive",
        "Copie guidée d'un mot court.",
        studio_adapter="copy_text_form",
        contract=_contract(("text",), {"text": _string(min_words=1, max_words=1)}),
        core_engine="writing_board", evaluator="exact_match",
    ),
    LearningCapability(
        "copy_sentence", "Copier une phrase", "P0", (ActivityType.COPY_SENTENCE,), "primitive",
        "Copie guidée d'une phrase courte.",
        studio_adapter="copy_text_form",
        contract=_contract(("text",), {"text": _string(min_words=2, max_words=15)}),
        core_engine="writing_board", evaluator="exact_match",
    ),
    LearningCapability(
        "dictation", "Dictée", "P0", (ActivityType.DICTATION,), "primitive",
        "Écouter une consigne puis écrire sa réponse.",
        studio_adapter="activity_builder",
        contract=_contract(("text",), {"text": _string(), "audio": _string()}),
        core_engine="dictation", evaluator="exact_match", adapters=("audio", "storage"),
    ),
    LearningCapability(
        "match", "Associer", "P0", (ActivityType.MATCH,), "primitive",
        "Relier deux éléments en touchant chaque paire.",
        studio_adapter="interaction_form",
        contract=_contract(
            ("pairs",),
            {
                "presentation": _string(enum=("association", "memory")),
                "pairs": _array(
                    _object(
                        {"left": _string(), "right": _string(), "illustration": _string()},
                        required=("left", "right"),
                    ),
                    2,
                    8,
                )
            },
            invariants=(
                {"kind": "unique_object_field", "collection": "pairs", "field": "left"},
                {"kind": "unique_object_field", "collection": "pairs", "field": "right"},
            ),
        ),
        core_engine="match", evaluator="exact_match",
        game_mode=True, mechanic="MATCH", machine="standard_game_v1",
        reward_policy={"max_stars": 3, "participation_star": False},
        mastery_policy={"threshold": 0.8, "minimum_attempts": 2},
        renderer_key="match",
    ),
    LearningCapability(
        "classify", "Classer", "P0", (ActivityType.CLASSIFY,), "primitive",
        "Ranger un élément dans la bonne catégorie.",
        studio_adapter="interaction_form",
        contract=_contract(
            ("objects", "categories"),
            {
                "objects": _array(
                    _object(
                        {"name": _string(), "category": _string(), "illustration": _string()},
                        required=("name", "category"),
                    ),
                    2,
                    12,
                ),
                "categories": _array(_string(), 2, 6, unique=True),
            },
            invariants=(
                {"kind": "unique_object_field", "collection": "objects", "field": "name"},
                {"kind": "object_field_member_of", "collection": "objects", "field": "category", "allowed": "categories"},
            ),
        ),
        core_engine="classify", evaluator="exact_match",
    ),
    LearningCapability(
        "order_words", "Remettre en ordre", "P0", (ActivityType.DRAG_DROP,),
        "primitive", "Recomposer une phrase ou une séquence de mots.",
        studio_adapter="interaction_form",
        contract=_contract(
            ("words",), {"words": _array(_string(), 2, 12)}
        ),
        core_engine="order_words", evaluator="exact_match",
        # Pas de mécanique de jeu : game-core ne connaît pas encore de
        # mécanique « ordre ». Le renderer KLL dédié porte la clé ``order``.
        mastery_policy={"threshold": 0.8, "minimum_attempts": 1},
        renderer_key="order",
    ),
    LearningCapability(
        "photograph", "Photo du cahier", "P0", (ActivityType.PHOTOGRAPH,),
        "primitive", "Prendre une photo et l'envoyer pour le mode de revue choisi.",
        studio_adapter="photograph_form",
        contract=_contract(
            ("instructions",),
            {
                "instructions": _string(),
                "review_mode": _string(
                    enum=("completion_only", "ai_feedback", "human_review", "ai_then_human")
                ),
            },
        ),
        core_engine="photograph",
        evaluator="submission", requirements={"camera": True},
        fallback=None, degradation="none", adapters=("camera", "storage"),
    ),
    # La liste rend les besoins visibles, sans les exposer dans Studio. Le
    # booléen est aussi ce que N'kalan utilisera pour demander un moteur au
    # lieu d'essayer de le simuler en HTML.
    LearningCapability(
        "count_objects", "Compter des objets", "P0", (ActivityType.COUNT,),
        "primitive", "Moteur visuel de comptage.",
        studio_adapter="count_objects_form",
        contract=_contract(
            ("quantity",),
            {
                "quantity": _integer(0, 20),
                "object_label": _string(),
                "asset": _string(),
                # Réponses proposées par l'auteur ; sans elles, le client
                # applique la règle commune (quantité ±1 bornée à 0..20).
                "choices": _array(_integer(0, 20), 2, 8, unique=True),
            },
            # ``member_of`` ne s'applique que si la collection est fournie.
            invariants=({"kind": "member_of", "value": "quantity", "collection": "choices"},),
        ),
        core_engine="count_objects", evaluator="exact_match",
        game_mode=True, mechanic="COUNT", machine="standard_game_v1",
        reward_policy={"max_stars": 3, "participation_star": False},
        mastery_policy={"threshold": 0.8, "minimum_attempts": 3},
        renderer_key="count",
    ),
    LearningCapability(
        "addition_objects", "Addition illustrée", "P0", (ActivityType.ADDITION_OBJECTS,),
        "primitive", "Addition de deux groupes d'objets.",
        studio_adapter="object_math_form",
        contract=_contract(
            ("left", "right"),
            {
                "left": _integer(0, 20), "right": _integer(0, 20),
                "object_label": _string(), "asset": _string(),
            },
        ),
        core_engine="object_arithmetic", evaluator="exact_match",
        game_mode=True, mechanic="OBJECT_ADDITION", machine="standard_game_v1",
        reward_policy={"max_stars": 3, "participation_star": False},
        mastery_policy={"threshold": 0.8, "minimum_attempts": 3},
        renderer_key="object_addition",
    ),
    LearningCapability(
        "subtraction_objects", "Soustraction illustrée", "P0", (ActivityType.SUBTRACTION_OBJECTS,),
        "primitive", "Soustraction avec objets retirés mais encore visibles.",
        studio_adapter="object_math_form",
        contract=_contract(
            ("total", "remove"),
            {
                "total": _integer(0, 20), "remove": _integer(0, 20),
                "object_label": _string(), "asset": _string(),
            },
            invariants=({"kind": "less_or_equal", "value": "remove", "limit": "total"},),
        ),
        core_engine="object_arithmetic", evaluator="exact_match",
    ),
    LearningCapability(
        "compare_objects", "Comparer des objets", "P0", (ActivityType.COMPARE_OBJECTS,),
        "primitive", "Comparaison visuelle de deux groupes.",
        studio_adapter="object_math_form",
        contract=_contract(
            ("left", "right"),
            {
                "left": _integer(0, 20), "right": _integer(0, 20),
                "object_label": _string(), "asset": _string(),
            },
        ),
        core_engine="object_comparison", evaluator="exact_match",
    ),
    LearningCapability("clock_activity", "Horloge", "P2", (), "game", "Moteur d'horloge manipulable.", available=False),
    LearningCapability("money_activity", "Monnaie", "P2", (), "game", "Moteur de monnaie manipulable.", available=False),
)

# Les gabarits ne sont que des raccourcis d'auteur. Cette table appartient au
# registre afin que Studio ne puisse jamais décider seul qu'un écran est une
# nouvelle capacité. Plusieurs gabarits peuvent naturellement instancier le
# même moteur.
TEMPLATE_CAPABILITIES = {
    "IMAGE_TEXTE": "image_text",
    "IMAGE_SEULE": "image_page",
    "TEXTE_SEUL": "reading_page",
    "IMAGE_MOT": "read_aloud",
    "IMAGE_PHRASE": "read_aloud",
    "ECOUTER_REPETER": "listen_repeat",
    "LIRE_A_VOIX_HAUTE": "read_aloud",
    "CHOIX_TEXTE": "choice",
    "CHOIX_IMAGES": "choice",
    "COMPTER": "count_objects",
    "ADDITIONNER": "addition_objects",
    "COMPARER": "compare_objects",
}

# Le noyau annoncé au pilote. Ce tuple est un contrat de livraison : le test
# de complétude échoue dès qu'une de ces capacités perd Studio, Web ou son
# statut exécutable.
P0_CATALOG = (
    "reading_page", "image_text", "image_page", "listen",
    "listen_repeat", "read_aloud", "sequence_mastery_check", "choice", "match", "classify",
    "order_words", "dictation", "trace_character", "trace_number", "trace_sequence",
    "writing_board", "copy_word", "copy_sentence", "count_objects",
    "addition_objects", "subtraction_objects", "compare_objects", "photograph",
)

def list_learning_capabilities(include_unavailable=False):
    """Décrit les capacités que Studio et N'kalan peuvent utiliser.

    La structure ne dépend ni de Django REST Framework ni de MCP pour être
    importable par les deux transports et vérifiable sans base de données.
    """
    items = [item for item in CAPABILITIES if include_unavailable or item.available]
    return [asdict(item) for item in items]


def available_capability_keys():
    """Les clés autorisées à être instanciées par un auteur ou un agent."""
    return [item.key for item in CAPABILITIES if item.available]


def capability_for_template(template_name):
    """La capacité instanciée par un gabarit, ou ``None`` s'il est inconnu."""
    key = TEMPLATE_CAPABILITIES.get(template_name)
    return next((item for item in CAPABILITIES if item.key == key), None)


def resolve_learning_capabilities(device=None, offline=False):
    """Réduit l'espace d'action aux moteurs exécutables dans ce contexte.

    ``device`` est une liste de capacités de l'appareil (``microphone``,
    ``stt``, ``camera``…). Le resolver ne rend jamais un moteur indisponible :
    s'il possède un repli automatique, celui-ci est proposé à sa place.
    """
    device = set(device or ())
    by_key = {item.key: item for item in CAPABILITIES}

    def executable_fallback(item):
        """Suit la chaîne de repli jusqu'au premier moteur réellement jouable."""
        seen = {item.key}
        candidate = by_key.get(item.fallback or "")
        while candidate and candidate.key not in seen:
            seen.add(candidate.key)
            missing = [
                name
                for name, needed in candidate.requirements.items()
                if needed and name not in device
            ]
            if candidate.available and not missing:
                return candidate
            candidate = by_key.get(candidate.fallback or "")
        return None

    resolved = []
    for item in CAPABILITIES:
        if not item.available or (offline and item.offline_policy == "requires_network"):
            continue
        missing = [name for name, needed in item.requirements.items() if needed and name not in device]
        if missing:
            fallback = executable_fallback(item)
            if item.degradation == "automatic" and fallback:
                resolved.append({"key": item.key, "executable": False, "fallback": fallback.key, "missing": missing})
            continue
        resolved.append({"key": item.key, "executable": True, "fallback": None, "missing": []})
    return resolved
