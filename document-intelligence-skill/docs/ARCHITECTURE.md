# Document Intelligence Skill Architecture

## Separation

The skill is a standalone project directory inside the Folio repository. It does not import Folio's Django applications, database models, authentication system, or internal Python modules.

The skill has its own Python environment, dependency configuration, scripts, schema, tests, examples, and documentation.

## Phase 1 components

- `SKILL.md`: Agent Skills definition and activation instructions.
- `schemas/knowledge-graph.schema.json`: Versioned JSON Schema.
- `scripts/validate_graph.py`: JSON and schema validation command.
- `references/`: Workflow and schema documentation.
- `examples/`: Valid graph example.
- `tests/`: Schema and validator tests.

## Future components

Later phases will add:

- Document discovery.
- Deterministic extraction.
- Chunking and duplicate detection.
- Provider-independent LLM interface.
- Semantic analysis.
- Graph builder.
- Retrieval.
- Visualization.
- Evaluation and hardening.

## Phase 2 components

- `document_intelligence/discovery.py`: Authorized recursive discovery, supported-format detection, SHA-256 hashing, duplicate detection, and processing reports.
- `document_intelligence/extractors.py`: PDF, DOCX, TXT, and Markdown extractor interface implementations.
- `document_intelligence/normalization.py`: Converts format-specific raw extraction blocks into the version `2.0.0` normalized representation.
- `document_intelligence/models.py`: Discovery, extraction, block, result, and error models.
- `document_intelligence/service.py`: Batch extraction with per-document error isolation.
- `document_intelligence/cli.py` and `scripts/extract_documents.py`: JSON CLI entry point.

The normalized extraction representation is independent of file format. Later semantic phases consume ordered blocks and source locations without knowing which extractor produced them.

## Phase 2.1 components

- `document_intelligence/chunking.py`: Deterministic chunk construction, replaceable token estimator, overlap, oversized-block splitting, source tracing, and version `2.1.0` output.
- `document_intelligence/chunking_cli.py` and `scripts/chunk_documents.py`: Chunking JSON CLI.

The chunker accepts the version `2.0.0` extraction package and never modifies it. Every chunk retains original block IDs, original locations, section paths, document metadata, chunk ordering, and processing warnings.

## Phase 3 components

- `document_intelligence/providers.py`: Replaceable LLM provider interface, deterministic offline mock provider, and OpenAI-compatible real provider with timeout/retry/error normalization.
- `document_intelligence/semantic.py`: Chunk analysis, concept extraction response validation, exact/alias deduplication, ambiguous-match reporting, relationship discovery, evidence validation, and resumable progress.
- `document_intelligence/graph_builder.py`: Phase 1 schema-compatible document, section, concept, document-to-concept, and concept-to-concept graph construction.
- `document_intelligence/analysis_cli.py` and `scripts/analyze_documents.py`: Semantic analysis CLI, provider configuration, progress/resume, and graph output.

The provider receives only chunk content and source metadata. Evidence is verified against chunk source block IDs and source text before concepts or relationships are accepted.

## Phase 3.1 semantic quality components

- `document_intelligence/providers.py`: Deterministic mock concept/action extraction, heading-only rejection, explicit explanatory-paragraph relationship extraction, and overlap-aware evidence.
- `document_intelligence/semantic.py`: Evidence deduplication across overlapping chunks, chunk-ID preservation, self-relationship rejection, and source validation.
- `document_intelligence/graph_integrity.py`: Separate semantic graph-integrity validation for duplicate IDs, invalid endpoints, self-links, duplicate relationships, empty definitions, invalid confidence, missing evidence locations, and nonexistent evidence documents.
- `document_intelligence/analysis_cli.py`: Runs structural JSON Schema validation in `build_graph`, then semantic integrity validation before writing output.

Structural schema validation and semantic integrity validation are separate checks. Schema validation ensures the JSON contract. Integrity validation ensures generated graph semantics and references are internally consistent.

## Phase 4 visualization components

- `document_intelligence/visualization.py`: Structural graph validation, deterministic Mermaid rendering, standalone HTML rendering, text fallback, and output writing.
- `document_intelligence/visualization_cli.py` and `scripts/visualize_graph.py`: Visualization CLI.
- `tests/test_visualization.py` and `test_visualization_cli.py`: Mermaid, HTML, text, schema rejection, deterministic output, and CLI tests.

Visualization consumes only the standardized graph JSON. It does not import Folio, call an LLM, or require a frontend framework. The standalone HTML embeds graph JSON and uses vanilla JavaScript/SVG. Mermaid and text outputs remain useful where interactive HTML is unavailable.

## Phase 5 reasoning and retrieval components

- `document_intelligence/retrieval.py`: Graph index, lexical search, concept aliases, relationship traversal, comparison, contradiction lookup, evidence deduplication, and retrieval context.
- `document_intelligence/reasoning.py`: Provider-independent source-grounded answer generation, response validation, missing-evidence handling, contradiction status, comparison, and conversation history.
- `document_intelligence/reasoning_cli.py` and `scripts/ask_graph.py`: Question/comparison CLI and answer JSON output.
- `document_intelligence/providers.py`: Deterministic mock answer task plus existing OpenAI-compatible real provider.

Retrieval is deterministic and lexical; no vector database or embeddings are required. Real provider answers receive only graph retrieval context and must return source-grounded JSON. External knowledge is explicitly rejected.

## Phase 6 evaluation, hardening, and distribution components

- `document_intelligence/evaluation.py`: Deterministic expected-concept, expected-relationship, and source-evidence metrics.
- `document_intelligence/hardening.py`: Authorized-root, output-target, Python/module, platform, and host environment checks.
- `document_intelligence/release.py`: Standalone zip release packaging and SHA-256 manifest.
- `scripts/evaluate_graph.py`, `check_hardening.py`, `package_release.py`: Evaluation, hardening, and release CLI entry points.
- `evaluation/dataset.json`: Representative expected concept/relationship evaluation fixture.

Phase 6 does not introduce Celery, Redis, a vector database, or a Folio adapter. Real-provider quality remains an external evaluation limitation.

## Graph boundary

The JSON knowledge graph is the stable interface. Folio integration will eventually use a separate adapter to translate graph data into Folio's existing structures. The skill will not know about Folio's database representation.

## Processing boundary

Python handles deterministic discovery, extraction, validation, and graph consistency. An LLM handles semantic interpretation when later phases introduce it. External providers require explicit user authorization.
