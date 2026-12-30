# Phase 3 Completion Report

## Objective

Transform Phase 2.1 chunks into evidence-backed concepts, relationships, and a Phase 1-compatible knowledge graph.

## Implemented

- Replaceable provider interface.
- Deterministic offline mock provider.
- OpenAI-compatible real provider using environment credentials.
- Timeout, retry, provider error normalization, and malformed JSON handling.
- Concept extraction from headings, definitions, and relevant terms.
- Definition extraction.
- Concept classification and confidence.
- Exact label/alias deduplication.
- Ambiguous duplicate reporting.
- Explicit and inferred relationship discovery.
- Relationship types including existing schema types plus `part_of`, `similar_to`, `implements`, and `requires`.
- Evidence validation against chunk block IDs, document IDs, locations, and source text.
- Invalid evidence rejection.
- Document, section, concept, document-to-concept, and concept-to-concept graph construction.
- Existing Phase 1 JSON Schema validation.
- Progress file and resume support.
- Semantic analysis CLI.
- Automated provider, evidence, graph, CLI, and resume tests.

## Provider configuration

Environment variables:

- `DOCUMENT_INTELLIGENCE_API_KEY`
- `DOCUMENT_INTELLIGENCE_MODEL`
- `DOCUMENT_INTELLIGENCE_BASE_URL`
- `DOCUMENT_INTELLIGENCE_TIMEOUT`
- `DOCUMENT_INTELLIGENCE_RETRIES`

The real provider uses `/chat/completions` on an OpenAI-compatible endpoint.

## CLI

```powershell
.\.venv\Scripts\python.exe scripts\analyze_documents.py chunks.json --provider mock --output knowledge-graph.json --pretty

.\.venv\Scripts\python.exe scripts\analyze_documents.py chunks.json --provider openai --output knowledge-graph.json --pretty --resume --progress-file progress.json
```

## Known limitations

- The mock provider uses deterministic heading/definition/capitalized-term heuristics, not full semantic understanding.
- Real provider quality depends on model and prompt behavior.
- Ambiguous duplicate matching uses deterministic string similarity; uncertain matches are reported, not merged.
- Relationship discovery is chunk-oriented and may miss relationships requiring a full-document reasoning pass.
- Source evidence is verified against chunk source block text; provider evidence cannot be verified against the original file after source text is lost.
- A real API call was configuration-tested but not made to a paid endpoint.
- No retrieval, visualization, vector database, Folio adapter, or question answering was implemented.
