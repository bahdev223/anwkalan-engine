# Deterministic learning decision policy

Extracted unchanged from ANW KALAN's existing primary-level decision engine. The policy identifier is `primary-mali-v1`; this is an implementation version, not a claim of national curriculum endorsement.

- First generic failure: reformulate and retry.
- Second generic failure: give a validated hint.
- Persistent failure: choose another modality if available; otherwise show a validated example.
- Repeated counting of the same object: prefer a guided choice or matching activity.
- Observation, discovery and demonstration do not establish mastery.
- Provisional mastery requires a mini-assessment.
- Acquired competence permits progression; other successes require more evidence.

## Methodological context

The existing learning-cycle design notes require a measurable objective and explicit expected evidence, review of answers and accessibility, evaluation of reasoning rather than substituting multiple choice, an independent off-screen task with materials and self-check criteria, equivalent diagnostic variants, local language review, and fresh delayed recall evidence. J+7 and J+30 are proposed recall intervals, not verified outcomes. Official curriculum alignment and scientific validation remain separate work.

## Provenance and limitations

Source revision: `d9778aa2090621c48de2fb2cea6c844602c1b71a`. Original module paths: `learning/engine/contracts.py`, `learning/engine/decisions.py`. Original synthetic regression fixture: `shared/learning-core/v1/decision-scenarios.json`. Methodological summary based on `shared/pedagogy/learning-cycle-v1/README.md`.

The core is unchanged, with no Django/LLM dependencies. HTTP validation is an added adapter. Mastery and confidence are inputs, not calculated by this policy. KLL, assessment, document extraction and scientific evaluation remain pending. No production integration has been performed.
