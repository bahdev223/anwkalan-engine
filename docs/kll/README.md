# KLL — Kalan Lesson Language

Partial extraction of the existing implementation. Both Python reference runtimes (v0.1 and v0.2), integrity helpers and v0.2 condition evaluator are independent of Django and model providers. Original source files are preserved; see [provenance](provenance.json). The [historical specifications and reference fixtures](../../specifications/kll) are copied from shared/kll at the same source revision. Historical documentation may reference components not yet extracted.

Source compilation and full validation remain pending separation of the capability registry, ActivityType and pathway-policy dependencies. No new grammar was invented. The digest check detects inconsistency but is not an authentication signature. Only trusted validated IR should reach the runtime. Privileged server facts must originate from trusted services, not clients. KLL v0.2 delegates mastery decisions to the learning engine.

Reference transition, tamper and privileged-fact tests are supplied. Full JSON schemas, compiler, TypeScript parity, media/publication adapters, production integration, scientific validation and license review remain pending. No public runtime execution endpoint is exposed.
