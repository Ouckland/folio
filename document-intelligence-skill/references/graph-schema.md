# Knowledge Graph Schema

The standalone graph schema is `schemas/knowledge-graph.schema.json`.

## Schema version

The current schema version is `1.0.0`. The root `schema_version` field is fixed to this value.

## Required sections

- `schema_version`
- `graph_metadata`
- `processing_metadata`
- `documents`
- `nodes`
- `relationships`

## Nodes

Node types are:

- `document`
- `section`
- `concept`

Every node has a unique ID, label, properties, and at least one source reference.

## Source references

Each source reference identifies:

- A document ID.
- A location type: page, section, line, range, or unknown.
- Optional page, section, line, range, or detail metadata.
- Optional excerpt or heading.

## Relationships

Relationships identify source and target nodes, relationship type, explicit/inferred classification, explanation, evidence, and confidence.

## Validation

Use:

```powershell
.\.venv\Scripts\python.exe scripts\validate_graph.py path\to\graph.json
```

JSON Schema validates structure and field types. Semantic checks for node existence, document existence, source consistency, duplicate IDs, and evidence consistency will be added in later phases.
