# Spécification KLL v0.1

La source est un document JSON `kalan.lesson` version `0.1`. Sa racine est
fermée. Le graphe possède une entrée implicite égale au premier nœud, toutes
ses cibles existent, toutes ses étapes sont accessibles et chacune peut
atteindre `COMPLETE`.

Le compilateur résout chaque `use` avec le Capability Registry, valide `with`
avec le contrat versionné de la capacité et applique le repli déclaré pour la
cible. Il produit `kalan.lesson.ir.v1`, un manifeste offline et trois preuves :
SHA-256 de la source, du manifeste et du payload IR sans son bloc `integrity`.

Les textes sont des clés localisées. Les ressources sont identifiées dans le
pack par un chemin relatif, une taille et une empreinte. Aucun JavaScript,
HTML, SQL, composant ou appel réseau arbitraire n'est exécutable.

La Lesson IR ne porte aucune autorité de maîtrise : `policy.decision_engine`
vaut obligatoirement `learning` et sa version doit être reconnue par le moteur
serveur.
