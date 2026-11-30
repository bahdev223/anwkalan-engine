# Document engine — partial extraction

Source revision: d9778aa2090621c48de2fb2cea6c844602c1b71a, original document_engine package. The existing model, registry, pipeline, analyzers, exporters, format adapters and tests are retained under src/document_engine. Changes: optional parser registration, a corrected HTML metadata access, and optional-dependency test handling. AI reviewers and production rendering adapters are not copied.

Install format dependencies explicitly: `pip install -e '.[documents,test]'` for DOCX/PPTX/HTML/Markdown; `pip install -e '.[pdf]'` for PDF. PyMuPDF's AGPL/commercial licensing must be reviewed before distribution or service integration; this project has not finalized its license. The base package does not install PDF parsers. OCR requires compatible native Tesseract and language data; no OCR execution is claimed by the core tests.

The original PDF extractor records page-level text provenance and image descriptors; it does not persist the extracted image bytes. PDF table extraction is a separate helper, not automatically included in the default pipeline. EPUB is a placeholder returning an explicit error. Office image extraction and OCR integration remain incomplete. Analyzers are heuristic, not a guarantee of semantic or pedagogical fidelity.

Use only trusted local files for now. A future FastAPI worker must enforce authenticated job contracts, resource limits, decompression bounds, timeouts, isolated temporary storage and output validation. Do not expose the parser directly to arbitrary uploads. No production changes or LLM calls were made.
