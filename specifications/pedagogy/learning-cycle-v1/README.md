# Gabarits de parcours à relire

Ces trois propositions originales rendent la méthode concrète : quantités au
primaire, équations au secondaire et monnaie en contexte fonctionnel. Ce sont
des documents de conception en brouillon, pas des extraits du programme officiel
ni des contenus publiés. Les audiences ne transforment pas le non formel en un
parcours réservé aux adultes.

## Utilisation

1. Le responsable pédagogique vérifie l'alignement sur un chapitre et définit
   son objectif mesurable et le type de preuve attendu.
2. Dans l'atelier du chapitre, l'équipe reprend et adapte les questions et la
   mission. Elle vérifie les réponses, les critères et l'accessibilité.
3. La personne habilitée relit et publie les ressources. Les questions de
   raisonnement ou de production exigent une évaluation de la démarche ; le
   QCM proposé ne la remplace pas.
   Chaque objectif doit aussi disposer d'une fiche de réalisation sans aide
   hors écran : support, matériel, livrable attendu, auto-vérification et durée.
   Une production avec aide ou non relue ne clôture pas cette exigence.
   Les éventuelles `teacher_reference` servent à la relecture : ne pas les
   copier dans la fiche apprenant ni dans sa grille visible. La consigne d'un
   travail autonome ne doit pas fournir le résultat à recopier.
4. Le professeur prépare deux variantes comparables pour la sonde diagnostique
   et vérifie la différence entre les représentations utilisées.
5. Les textes et les voix en langue familière sont rédigés et relus localement.
   Les champs `null` signifient que cette étape reste à faire : aucune traduction
   ni validation linguistique n'est simulée.
6. Conserver d'autres variantes pour le rappel : une question déjà corrigée ne
   devient pas une nouvelle preuve. Les étiquettes J+7 et J+30 sont des usages
   proposés ; le protocole et le serveur contrôlent les dates réelles.

`python manage.py learning_coverage --school-year 2026-2027` produit l'inventaire
JSON des objectifs, banques et ressources manquants, sans écrire en base.
`--classroom ID` restreint cet inventaire au programme de la classe.

L'exhaustivité des classes/matières et leur conformité au programme officiel
doivent être établies par les sources du référentiel et une revue pédagogique.
Un outil qui accepte tous les niveaux ne constitue pas, à lui seul, leur contenu.
