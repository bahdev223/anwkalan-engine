"""Portable activity codes, preserving the Django TextChoices values and labels."""
from enum import StrEnum


class ActivityType(StrEnum):
    def __new__(cls, value, label):
        obj = str.__new__(cls, value)
        obj._value_ = value
        obj.label = label
        return obj

    WATCH = "watch", "Regarder"
    LISTEN = "listen", "Écouter"
    REPEAT = "repeat", "Répéter"
    READ = "read", "Lire"
    TRACE = "trace", "Tracer"
    WRITE = "write", "Écrire"
    COUNT = "count", "Compter"
    CHOOSE = "choose", "Choisir"
    MATCH = "match", "Associer"
    CLASSIFY = "classify", "Classer"
    DRAG_DROP = "drag_drop", "Glisser-déposer"
    COMPLETE = "complete", "Compléter"
    ANSWER = "answer", "Répondre"
    SPEAK = "speak", "Parler"
    PHOTOGRAPH = "photograph", "Photographier"
    READ_ALOUD = "read_aloud", "Lire à voix haute"
    LISTEN_REPEAT = "listen_repeat", "Écouter et répéter"
    TRACE_CHARACTER = "trace_character", "Tracer un caractère"
    COPY_WORD = "copy_word", "Copier un mot"
    COPY_SENTENCE = "copy_sentence", "Copier une phrase"
    DICTATION = "dictation", "Dictée"
    NUMBER_WRITING = "number_writing", "Écrire un nombre"
    ADDITION_OBJECTS = "addition_objects", "Additionner des objets"
    SUBTRACTION_OBJECTS = "subtraction_objects", "Soustraire des objets"
    COMPARE_OBJECTS = "compare_objects", "Comparer des objets"
