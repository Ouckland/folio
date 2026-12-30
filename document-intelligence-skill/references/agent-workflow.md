# Agent Workflow

## Authorized collection analysis

1. Ask the user to identify the authorized input directory.
2. Ask the user to identify the approved output directory.
3. Confirm whether external LLM providers may receive document content.
4. Discover supported documents only within the authorized root.
5. Report unsupported files and extraction failures.
6. Preserve source locations throughout extraction.
7. Build the graph using the versioned schema.
8. Validate the graph before presenting it.
9. Return JSON as the guaranteed output.
10. Offer Mermaid or standalone HTML only if the host supports it.

## Phase 1 behavior

Phase 1 does not discover, extract, analyze, or visualize documents. It establishes the skill definition, schema, validation script, architecture, and workflow documentation.

## Future processing behavior

Later phases will:

- Scan authorized directories.
- Extract PDF, DOCX, TXT, and Markdown content.
- Preserve page, section, line, and range locations.
- Use provider-independent semantic analysis.
- Generate concepts and relationships.
- Validate generated graph data.
- Retrieve source-grounded evidence for questions.

## Host-agent differences

Different Agent Skills hosts may expose different filesystem and shell capabilities. The skill must not assume a specific host. If the host cannot run the local script, it must explain the limitation instead of claiming validation occurred.
