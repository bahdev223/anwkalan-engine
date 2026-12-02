# KLL Science Component v1

Extension de données portable du langage pédagogique KLL, et non un second langage de leçon. Les instructions KLL SHOW / ASK / DO / EVALUATE restent le langage d'orchestration. Le contrat scientifique décrit le support manipulable; les futurs adaptateurs KLL, cours, exercices et évaluations consommeront ce même objet.

## Contrat
- `schema`: kll.science.component.v1 ; version immuable, migration explicite.
- `id`, `title`, `prompt`: identité locale et texte.
- `kind`: circuit, function, triangle.
- `mode`: demonstration, exploration, exercise, assessment, exam, remediation. Les modes indiquent le contexte; la politique de durée, d'indices, de tentatives et de restitution des notes appartient au moteur pédagogique et à son adaptateur.
- `config`: modèle physique ou mathématique, valeurs en SI pour les circuits. Aucun script, HTML, SVG brut ou formule exécutable fourni par un auteur.
- `controls`: champs explicitement modifiables, grille min/max/step. Les valeurs initiales et les modifications doivent satisfaire cette grille et les bornes intrinsèques.
- `schema.json`: JSON Schema structurel pour agents et éditeurs. Le compilateur Python vérifie en plus les invariants sémantiques.
- `compile_component`: transforme le contrat et les modifications en IR JSON kll.science.ir.v1 (symboles, bornes, fils, courbes, métriques).
- `render_svg`: aperçu SVG autonome à partir de l'IR produit par le compilateur de confiance. Ne pas appeler le renderer sur un IR arbitraire non validé.
- `grade_component`: évaluateur interne déterministe d'une configuration; la définition canonique et le barème privé doivent être chargés côté serveur, jamais depuis la réponse élève. Il ne note ni la rédaction ni la preuve de raisonnement, ni une note scolaire. Aucun seuil de maîtrise n'est revendiqué.

## Exemples
`fixtures/rl.component.json` décrit G1, R1, L1 et les connexions par ports. Le placement est calculé à partir de l'ordre électrique, pas de l'ordre des éléments JSON. `fixtures/rl.private-rubric.json` est un exemple synthétique distinct du contenu rendu. Une configuration R=20 ohm, L=0,8 H obtient 10/10 pour les deux objectifs illustrés.

## Périmètre v1
Une boucle série idéale avec une source continue et une résistance, plus au maximum une bobine et un condensateur. R, RL et RC sont calculés; RLC : uniquement régime permanent continu, pas de transitoire. Pas de réseau parallèle, commutateurs, sources AC, solveur SPICE ni conception de montage réel. Fonctions quadratique et exponentielle sur domaine borné; triangle euclidien 2D, aire et périmètre. Les configurations dégénérées sont signalées.

La bibliothèque de symboles, de modèles et les compileurs seront étendus par versions pour molécules, optique, forces, SVT et dessin industriel. Ne pas prétendre couvrir ces domaines avant l'implémentation et la validation scientifique.

## Intégration
Le noyau ne dépend pas de Django, React ou d'une IA. Pas d'écriture de base. Le registre LearningCapability doit déclarer une capacité disponible seulement après intégration de son renderer réel et de sa validation en production. La v1 est donc un noyau et un aperçu SVG, pas encore une capacité KLL jouable dans le lecteur, le Studio, les questions ou les examens. L'adaptateur devra épingler la version du contrat, protéger les rubriques, vérifier la parité des calculs web/serveur et gérer l'accès hors ligne.

Tests : `PYTHONPATH=src python -m unittest discover -s tests -p test_science_component.py -v` (jsonschema installé).
