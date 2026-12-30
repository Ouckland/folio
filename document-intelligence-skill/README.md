# Document Intelligence Skill

An independently usable Agent Skills project for turning authorized document collections into source-grounded knowledge graphs.

This directory is a separate project inside the Folio repository. It does not import Folio's Django applications, database models, authentication system, or internal Python modules.

## Phase 1 status

Phase 1 establishes:

- The Agent Skills-compliant `SKILL.md`.
- Independent Python project configuration.
- A versioned JSON knowledge graph schema.
- Architecture and workflow documentation.
- A local graph validation script.
- Example graph data.
- Automated schema tests.

Document discovery, extraction, semantic analysis, retrieval, and visualization are later phases.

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

## Run tests

```powershell
.\.venv\Scripts\python.exe -m pytest
```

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
