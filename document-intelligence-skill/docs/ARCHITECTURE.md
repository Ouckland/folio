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

## Graph boundary

The JSON knowledge graph is the stable interface. Folio integration will eventually use a separate adapter to translate graph data into Folio's existing structures. The skill will not know about Folio's database representation.

## Processing boundary

Python handles deterministic discovery, extraction, validation, and graph consistency. An LLM handles semantic interpretation when later phases introduce it. External providers require explicit user authorization.
