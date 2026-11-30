# KLL v0.1 — dossier d'implémentation

KLL (KALAN Lesson Language) est le langage pédagogique déclaratif d'Anw Kalan.
Il décrit une leçon ; il ne décrit ni une interface React, ni du code Python,
ni un prompt.

## Autorité et exécution

1. Studio ou N'kalan produit un **KLL Source**.
2. Django/Python effectue la validation sémantique de référence et compile le document.
3. Le résultat immuable est un **Lesson IR** accompagné de son empreinte et de son manifeste hors ligne.
4. Web/React Native exécute le Lesson IR avec le runtime TypeScript.
5. Les traces reviennent au serveur. Le modèle local peut verbaliser ou proposer une stratégie autorisée, jamais modifier le graphe ni attribuer la maîtrise.

```text
KLL Source -> validation Python -> Lesson IR -> runtime TypeScript -> enfant
                     |                 |
              Capability Registry   offline
```

`LearningSequence / SequenceStep / LearningActivity` reste le modèle de
stockage. KLL est le format d'échange et d'exécution ; il ne crée pas un second
modèle `Lesson` concurrent.

Voir [la spécification](specification-v0.1.md) et
[les catalogues fermés](catalogues-v0.1.md).
