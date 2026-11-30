"""Frontière métier des politiques de parcours.

Le système à points v1 vise uniquement le premier cycle fondamental malien
(1re à 6e). Les futures politiques collège/lycée et bulletin/orientation
pourront être ajoutées ici sans faire croire qu'elles sont déjà définies.
"""

PRIMARY_LEVEL_CODES = frozenset({"1ere", "2eme", "3eme", "4eme", "5eme", "6eme"})


def supports_primary_points(program_subject) -> bool:
    if program_subject is None or program_subject.level_id is None:
        return False
    return program_subject.level.code in PRIMARY_LEVEL_CODES
