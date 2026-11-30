"""Original lesson skeleton catalogue, independent of Django persistence."""
from ..activity_types import ActivityType

MODELES = {
    "histoire": {
        "titre": "Histoire illustrée",
        "resume": "Compose les pages illustrées, leur narration, puis la compréhension.",
        "etapes": [
            ("Pages illustrées", (ActivityType.READ,), "Lis l'histoire."),
            ("Comprendre", (ActivityType.CHOOSE, ActivityType.ANSWER), "Réponds à la question."),
        ],
    },
    "recitation": {
        "titre": "Nouvelle récitation",
        "resume": "Écouter, répéter, puis dire seul.",
        "etapes": [
            ("Écouter", (ActivityType.LISTEN, ActivityType.LISTEN_REPEAT), "Écoute bien."),
            ("Répéter", (ActivityType.LISTEN_REPEAT, ActivityType.REPEAT), "Répète après moi."),
            ("Dire seul", (ActivityType.READ_ALOUD, ActivityType.SPEAK), "À toi, tout seul."),
        ],
    },
    "lecture": {
        "titre": "Nouvelle leçon de lecture",
        "resume": "Écouter le son, le lire, l'écrire.",
        "etapes": [
            ("Écouter", (ActivityType.LISTEN_REPEAT, ActivityType.LISTEN), "Écoute le son."),
            ("Lire", (ActivityType.READ_ALOUD,), "Lis à voix haute."),
            ("Écrire", (ActivityType.TRACE_CHARACTER, ActivityType.COPY_WORD), "Maintenant, écris."),
        ],
    },
}
