# Document Intelligence Skill

An independently usable Agent Skills project for turning authorized document collections into source-grounded knowledge graphs.

This directory is a separate project inside the Folio repository. It does not import Folio's Django applications, database models, authentication system, or internal Python modules.

## Current status

Phase 1 establishes:

- The Agent Skills-compliant `SKILL.md`.
- Independent Python project configuration.
- A versioned JSON knowledge graph schema.
- Architecture and workflow documentation.
- A local graph validation script.
- Example graph data.
- Automated schema tests.

Phases 1–6 are implemented. The skill supports authorized discovery/extraction, chunking, semantic analysis, graph generation, visualization, graph-aware question answering, evaluation, hardening, and release packaging. The mock provider works offline; real-provider quality depends on the configured model and response contract.

## Setup

Create a dedicated virtual environment for the skill:

```powershell
cd document-intelligence-skill
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

The skill requires Python 3.10 or newer. Python 3.12 is recommended for development.

## Validate a graph

```powershell
.\.venv\Scripts\python.exe scripts\validate_graph.py examples\example-knowledge-graph.json
```

The script exits with code 0 for valid JSON and code 1 for invalid JSON or schema failures.

## Discover and extract documents

```powershell
.\.venv\Scripts\python.exe scripts\extract_documents.py C:\authorized\documents --output extraction-output.json --pretty
```

The CLI recursively scans only the supplied directory, reports unsupported files and inaccessible paths, hashes supported files, detects duplicates, extracts supported formats, and writes a version `2.0.0` intermediate JSON package.

The output contains:

- Discovery report and summary.
- Stable document IDs based on SHA-256.
- File metadata and duplicate information.
- Extraction status, warnings, and errors.
- Ordered normalized blocks.
- Page, line, section, heading, and section-path source locations.

## Chunk extraction output

```powershell
.\.venv\Scripts\python.exe scripts\chunk_documents.py extraction-output.json --output chunk-output.json --max-tokens 1200 --overlap-tokens 120 --pretty
```

The chunker accepts the version `2.0.0` extraction JSON, creates deterministic version `2.1.0` chunk JSON, and preserves original block IDs and source locations.

The character-based token estimator is a fallback only. It estimates one token per four characters by default and is intentionally replaceable through the `TokenEstimator` interface. Provider-specific tokenizers can be supplied through Python API usage later.

Chunking:

- Groups consecutive blocks at paragraph/section/page boundaries.
- Does not split normal blocks.
- Splits oversized blocks into traceable segments.
- Applies configurable block-level overlap.
- Never modifies the normalized extraction input.
- Reports empty documents and oversized/overlap warnings.

## Generate a knowledge graph

```powershell
.\.venv\Scripts\python.exe scripts\analyze_documents.py chunk-output.json --provider mock --output knowledge-graph.json --pretty
```

The mock provider works offline and deterministically extracts definitions, headings, concepts, and relationships from supplied chunks. It is intended for testing and offline evaluation.

For a real OpenAI-compatible endpoint:

```powershell
$env:DOCUMENT_INTELLIGENCE_API_KEY = "your-api-key"
$env:DOCUMENT_INTELLIGENCE_MODEL = "gpt-4o-mini"
$env:DOCUMENT_INTELLIGENCE_BASE_URL = "https://api.openai.com/v1"
.\.venv\Scripts\python.exe scripts\analyze_documents.py chunk-output.json --provider openai --output knowledge-graph.json --pretty
```

The real provider uses the OpenAI-compatible `/chat/completions` endpoint. `DOCUMENT_INTELLIGENCE_API_KEY` is required. The model, base URL, timeout, and retries are configurable through environment variables or CLI options.

External transmission requires explicit user/provider configuration. Document content is sent to the configured endpoint only when `--provider openai` is selected.

The analyzer:

- Processes chunks independently.
- Validates provider JSON responses.
- Rejects evidence that cannot be verified against chunk block IDs and source text.
- Deduplicates exact labels and aliases.
- Records ambiguous possible matches without automatically merging them.
- Distinguishes explicit and inferred relationships.
- Generates a Phase 1-compatible knowledge graph.
- Writes progress to `--progress-file` and resumes completed chunks with `--resume`.

## Semantic quality and graph integrity

Phase 3.1 adds a separate semantic graph-integrity validation pass after JSON Schema validation.

Structural validation confirms the graph follows the Phase 1 JSON Schema. Semantic integrity validation checks:

- Duplicate node IDs.
- Duplicate relationship IDs.
- Missing relationship endpoints.
- Self-referential relationships.
- Duplicate relationships.
- Empty concept definitions.
- Invalid confidence values.
- Evidence pointing to nonexistent documents.
- Missing evidence locations.
- Weak generic inferred explanations.

The mock provider remains deterministic and offline. It extracts definitions and action statements from explanatory text, rejects heading-only concepts and isolated fragments, preserves source evidence, deduplicates overlap evidence, and generates explicit relationships from statements such as `requires`, `strengthens`, `schedules`, `determines`, and `can be combined with`.

The mock provider does not hardcode sample-document concepts. It uses generic deterministic linguistic rules and source-text evidence.

## Visualize a knowledge graph

```powershell
.\.venv\Scripts\python.exe scripts\visualize_graph.py knowledge-graph.json --output-dir visualization --formats mermaid,html,text
```

This creates:

- `knowledge-graph.mmd`: Mermaid flowchart text.
- `knowledge-graph.html`: Standalone interactive SVG visualization with zoom/pan, node/relationship inspection, and source evidence.
- `knowledge-graph.txt`: Text fallback with documents, nodes, relationships, locations, and excerpts.

The HTML file embeds the graph JSON and has no runtime CDN dependency. It can be opened directly in a browser.

## Ask a source-grounded question

```powershell
.\.venv\Scripts\python.exe scripts\ask_graph.py knowledge-graph.json --question "What is Active recall?" --concept "Active recall" --provider mock --output answer.json --pretty
```

Compare two concepts:

```powershell
.\.venv\Scripts\python.exe scripts\ask_graph.py knowledge-graph.json --compare "Active recall" "Spaced repetition" --provider mock --output comparison.json --pretty
```

The answer CLI uses graph-aware lexical retrieval, concept/relationship evidence, contradiction detection, missing-evidence handling, optional conversation history, and provider-independent answer generation. Real OpenAI-compatible providers use `--provider openai` and the same API-key/base-url/model options as semantic analysis.

Answer output contains:

- Answer text.
- Status: `answered`, `insufficient_evidence`, or `contradictory`.
- Confidence.
- Evidence.
- `external_knowledge_used: false`.
- Retrieval context.

## Supported formats

- PDF: page-level boundaries; pypdf text extraction; scanned PDF OCR is not supported.
- DOCX: paragraphs, headings, section hierarchy, and tables via python-docx.
- TXT: UTF-8 with cp1252 fallback; paragraph and line locations.
- Markdown: heading hierarchy, paragraphs, list items, fenced code, and line locations.

## Known limitations

- PDF extraction cannot read scanned PDFs without OCR.
- Password-protected PDFs are reported as unsupported for extraction.
- DOCX page numbers are not available from the current deterministic extraction.
- Markdown parsing is intentionally lightweight, not a full CommonMark implementation.
- TXT encoding fallback is cp1252 after UTF-8 fails.
- Extraction errors are isolated per document; a batch continues.
- Real-provider quality remains externally dependent on a configured model that follows the strict JSON/evidence contract.
- Scanned PDF OCR is not implemented.
- Retrieval is lexical, not vector/embedding-based.
- No Folio adapter or question-answer evaluation dataset is included.

## Run tests

```powershell
.\.venv\Scripts\python.exe -m pytest
```

## Evaluate a graph

```powershell
.\.venv\Scripts\python.exe scripts\evaluate_graph.py knowledge-graph.json --dataset evaluation\dataset.json --output evaluation-report.json --pretty
```

The evaluator reports concept precision/recall, relationship precision/recall, and source-evidence verification ratio.

## Check host and filesystem hardening

```powershell
.\.venv\Scripts\python.exe scripts\check_hardening.py --input-root C:\authorized\documents --output C:\authorized\output\knowledge-graph.json --pretty
```

The check reports Python/platform/module availability and rejects missing input roots, output directories, symbolic-link output targets, and output targets that would overwrite supported source documents.

## Create a release package

```powershell
.\.venv\Scripts\python.exe scripts\package_release.py --output document-intelligence-skill-release.zip
```

The package excludes `.venv`, caches, `.env`, generated knowledge graphs, and test artifacts. It includes `RELEASE_MANIFEST.json` with SHA-256 hashes.

## Project boundaries

- The skill is independently usable.
- It does not require Folio to run.
- It does not depend on Folio's PostgreSQL database.
- It does not depend on Folio's authentication.
- It does not import Folio's internal modules.
- Future Folio integration must use a separate adapter that consumes the standardized JSON graph.

## Files

- `SKILL.md`: Agent Skills definition and activation instructions.
- `schemas/knowledge-graph.schema.json`: Versioned JSON Schema.
- `scripts/validate_graph.py`: Graph validation command.
- `references/`: Workflow, extraction, relationship, and schema documentation.
- `examples/`: Valid example graph.
- `tests/`: Schema and example tests.
- `docs/ARCHITECTURE.md`: Independent architecture.
