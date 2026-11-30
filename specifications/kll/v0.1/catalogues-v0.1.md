# Catalogues fermés KLL v0.1

## Primitives

`SHOW`, `DO`, `ASK`, `EVALUATE`, `BRANCH`, `REPEAT`, `REMEDIATE`, `WAIT`,
`COMPLETE`.

## Variables

`attempts`, `correct_attempts`, `incorrect_attempts`, `success_rate`,
`mastery`, `elapsed_time`, `hints_used`, `streak`, `last_error`,
`current_difficulty`, `learner.age_group`, `learner.grade`,
`learner.language` et `device.capabilities.*`.

## Opérateurs

`eq`, `ne`, `gt`, `gte`, `lt`, `lte`, `in`.

## Capacités

Les capacités ne sont pas recopiées ici : `backend/learning/capabilities.py`
est l'autorité. Django transmet leur descripteur versionné aux outils d'auteur
et au compilateur TypeScript. Une clé absente ou indisponible est une erreur,
jamais une invitation à générer une pseudo-interface.
