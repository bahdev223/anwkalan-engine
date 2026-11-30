# ANW KALAN — modèle et méthodologie pédagogiques (état de référence V1)

Cette synthèse décrit les règles et propositions originales présentes dans le backend de référence, pas une nouvelle méthode scientifiquement validée. La documentation et les algorithmes sont complémentaires.

## 1. Modèle d'apprentissage

L'objectif mesurable et la preuve attendue sont définis avant la création d'une activité. Le langage KLL organise les phases : introduction, observation, modelage, pratique guidée, pratique indépendante, vérification, transfert, révision et célébration (catalogue v0.2). Le choix des phases dépend de l'objectif ; leur présence dans le catalogue ne signifie pas que chaque leçon doit les traverser toutes.

Une démonstration et une réussite aidée sont formatives. Le moteur de décision choisit une suite à partir des preuves et de la progression. N'kalan accompagne et verbalise, sans attribuer lui-même une maîtrise.

## 2. Méthodologie de conception et d'évaluation

1. Aligner un objectif sur un chapitre et préciser les critères de réussite et les preuves.
2. Préparer deux variantes diagnostiques comparables, avec des représentations différentes.
3. Composer des activités adaptées à la compétence : observation, démonstration, pratique guidée et indépendante selon le besoin.
4. Vérifier la démarche pour le raisonnement ou la production : un QCM seul ne remplace pas cette preuve. Utiliser des modalités existantes validées.
5. Prévoir une mission hors écran, sans aide, avec matériel, livrable, durée et auto-vérification. La preuve de transfert requiert une revue humaine identifiée lorsque le protocole l'exige.
6. Préparer des variantes inédites de rappel différé ; J+7 et J+30 sont les échéances proposées dans les gabarits.
7. Vérifier les corrigés, l'alignement, la langue et l'accessibilité avant publication. Faire relire localement les consignes et les voix. Un changement de langue ne doit pas changer la compétence évaluée.
8. Encourager la réflexion sur la méthode avant et après l'activité.

Les trois gabarits originaux (quantité au primaire, équation au secondaire, rendu de monnaie en contexte non formel) sont copiés dans [les spécifications](../../specifications/pedagogy/learning-cycle-v1). Ils demeurent des brouillons non officiels, sans publication automatique, et ne constituent pas le programme malien. Les références enseignant sont des corrigés de conception, pas des contenus à montrer dans une activité autonome.

## 3. Autonomie, preuves et maîtrise

Le backend exige une correction serveur, le rôle ASSESSMENT, une phase INDEPENDENT_PRACTICE ou MASTERY_CHECK, la première réponse au nœud dans la séance et l'absence de remédiation attribuée à l'activité pour une nouvelle preuve officielle KLL. Les reçus et événements déjà consommés ne doivent pas être crédités deux fois. Ce contrôle dépend de la provenance serveur et du stockage transactionnel : il n'est pas encore entièrement extrait dans la bibliothèque.

La règle de maîtrise est recherchée par compétence et classe, compétence seule, classe seule, puis règle générale. L'autonomie observée ne prouve pas l'absence d'aide extérieure. La réussite sur des formulations nouvelles et le transfert nécessitent des preuves dédiées.

Voir [maîtrise et rétention](mastery.md), [décisions](learning-decision-v1.md) et [évaluation](assessment.md) pour les algorithmes extraits.

## 4. Recherche et évaluation de l'efficacité

Le protocole existant dans learning_studies fige un objectif, une cohorte explicitement consentante et un contrat de mesure. Il distingue mesure initiale, post, J+7, J+30, transfert et observations qualitatives. Les mesures différées exigent une vraie référence initiale et des tâches distinctes ; les observations absentes ne valent pas zéro. Les résultats sont descriptifs et appariés sur les participants disposant de mesures comparables. Les retraits de consentement excluent les observations de la restitution.

La collecte, l'autorisation et la persistance de données individuelles restent dans le backend privé. Aucune cohorte ni résultat scientifique réel n'est publié ici. Les tests logiciels ne constituent pas des essais d'efficacité. Une comparaison contrôlée et une calibration des scores seraient nécessaires pour des conclusions causales ou psychométriques.

## Sources techniques

Backend de référence `d9778aa2090621c48de2fb2cea6c844602c1b71a`: shared/pedagogy/learning-cycle-v1, learning/kll/v2/catalogue.py, learning/modeles_de_lecon.py, learning/maitrise.py, docs/learning-autonomy.md, docs/learning-evidence-reliability.md, learning_studies/README.md. En cas de règle divergente, le document d'autonomie plus récent précise les conditions de la preuve KLL ; les anciennes limites sont conservées comme historique, non comme règle simultanée.
