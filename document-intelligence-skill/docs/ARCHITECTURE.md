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

## Graph boundary

The JSON knowledge graph is the stable interface. Folio integration will eventually use a separate adapter to translate graph data into Folio's existing structures. The skill will not know about Folio's database representation.

## Processing boundary

Python handles deterministic discovery, extraction, validation, and graph consistency. An LLM handles semantic interpretation when later phases introduce it. External providers require explicit user authorization.
