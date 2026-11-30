# KLL v0.2 — candidat enrichi

KLL v0.2 conserve les garanties de v0.1 et ajoute les phases pédagogiques,
les rôles de preuve, les conditions composées, `PLAY`, `CHECKPOINT`, les
messages validés et le budget offline.

Python reste l'autorité de publication. TypeScript compile pour l'aperçu et
exécute la même Lesson IR. Les deux jouent exactement les mêmes fixtures.

Les faits `skill.*` sont privilégiés : une activité ne peut pas les fournir.
Ils arrivent par un snapshot serveur séparé. Le runtime peut afficher une
branche locale, mais seule la synchronisation serveur modifie la maîtrise.

## Capacités universelles (contrats 1.3.0)

`choice`, `count_objects` (0 à 20, `choices` facultatif) et `order_words`
sont corrigés par le serveur à partir de la réponse brute ; `trace_number`
et `trace_sequence` restent formatifs. Un nœud peut référencer des voix du catalogue universel
(champ `audio`). Les règles communes de présentation (choix de comptage,
mélange déterministe) sont fixées par `fixtures/count-choices-vectors.json`
et `fixtures/shuffle-vectors.json`, la correction par
`fixtures/evaluation-scenarios.json`. Référence complète :
`docs/KLL_CAPACITES_UNIVERSELLES.md` du dépôt API.
