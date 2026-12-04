# ANW KALAN Engine

Independent educational technology: KLL language, pedagogical models, methods, methodology, assessment, adaptive learning and document processing.

**Status: pre-alpha, partial extraction.** The existing deterministic learning decision policy `primary-mali-v1` is now available as a Python library and FastAPI endpoint. Other engines and scientific evaluation are pending.

```bash
pip install -e '.[test]'     # core + tests; the core alone needs only jsonschema
pytest
uvicorn anwkalan_engine.api:app   # requires the `server` extra: pip install '.[server]'
```

KLL: this package is the **canonical compiler**. Hosts import it instead of copying it. See [KLL canonical pipeline](docs/kll/canonical-pipeline.md).

POST `/v1/pedagogy/decide` with JSON `{"outcome":"failure","consecutive_failures":1}`. The response includes the decision, reason code, policy version and activity guidance. No LLM or database is needed.

See [policy](docs/pedagogy/learning-decision-v1.md) and [architecture](docs/architecture.md). Service-to-service authentication and production integration are pending; do not expose directly to untrusted clients.

License selection and third-party rights review are pending before the first licensed release.
