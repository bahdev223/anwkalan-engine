# Architecture — Engine

## Responsibilities

- KLL: language specification, versioned syntax, compiler, validation, runtime and examples.
- Pedagogy: educational model, methods, methodology, learning strategies, mastery and adaptation.
- Assessment: rubrics, scoring, evidence and feedback decisions.
- Document processing: extraction and normalization; optional dependencies and isolated heavy jobs.
- Research: hypotheses, reproducible experiments, benchmarks and limitations.

Pedagogical theory and methodological documentation must be versioned alongside executable rules. Scientific validation is distinct from software tests. The first extraction must preserve actual production behavior rather than invent a new KLL grammar.

## Boundaries

Pure Python domain code -> application use cases -> ports -> adapters (FastAPI, CLI, storage). The domain never imports Django, FastAPI or a model provider. AI Agents may consume Engine contracts but Engine does not depend on Agents. Django owns identities and official learning records; the Engine receives only necessary, minimized inputs. The service may return deterministic results synchronously; long-running jobs use a separate worker and explicit status contracts.

## Extraction gates

1. Inventory existing learning/engine, learning/kll, document_engine and shared contracts in the private backend.
2. Review licensing, ownership, sensitive data, prompts, samples and transitive dependencies; do not publish private history.
3. Establish regression fixtures using synthetic data, compare legacy and extracted results.
4. Publish versioned packages and API contracts, keep the production adapter behind a feature flag.
5. Verify timeouts, circuit breakers and degraded operation before replacing existing code.

No production integration or extraction is present in this initial foundation. Apache-2.0 is proposed, subject to maintainer approval and dependency review.
