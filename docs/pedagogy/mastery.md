# Maîtrise, rétention et révision — politique existante

Le calcul déterministe original est extrait dans `pedagogy/maitrise.py`, avec ses tests. Il sépare le score stocké, le score affiché après décroissance de rétention, et la confiance. Les coefficients de difficulté et de nouveauté, le plancher de rétention de 0,400, la demi-vie par défaut de 14 jours et les seuils d'état sont des paramètres de la politique existante, pas des constantes universelles de la mémoire humaine.

Le bonus de nouveauté exige un historique propre à l'activité. Une nouveauté inconnue reste neutre. La fonction existe dans le code d'origine mais son branchement complet au suivi officiel n'est pas établi. La réussite sur des formulations différentes n'est pas mesurée par ce module. La confiance est un indicateur heuristique, non une probabilité calibrée. Les dates de révision peuvent être rapprochées selon le score, sans dépasser l'intervalle configuré.

Le catalogue original de trois modèles (histoire illustrée, récitation, lecture) est extrait séparément des accès ORM. Le modèle histoire commence par un brouillon à composer dans l'atelier ; le catalogue n'autorise pas à fabriquer automatiquement des activités existantes. Les autres modèles utilisent seulement les ressources publiées appropriées et signalent les manques. La création des séquences et la persistance des preuves restent dans Django.

Le système à points v1 ne concerne que le premier cycle fondamental malien (1re–6e). Il ne définit pas une politique pour le secondaire ou le non-formel.

Voir [provenance](mastery-provenance.json). La validation logicielle ne démontre ni l'efficacité pédagogique, ni la validité psychométrique.
