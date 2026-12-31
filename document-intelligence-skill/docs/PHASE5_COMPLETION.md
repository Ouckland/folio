# Phase 5 Completion Report

## Objective

Make a generated knowledge graph useful for ongoing source-grounded questions, comparisons, relationship exploration, contradiction handling, and missing-evidence reporting.

## Implemented

- Graph-aware lexical retrieval index.
- Exact label and alias lookup.
- Concept search and ranking.
- Relationship traversal.
- Cross-document evidence retrieval.
- Concept comparison.
- Contradiction lookup.
- Evidence deduplication.
- Missing-evidence status.
- Provider-independent answer interface.
- Deterministic offline mock answers.
- OpenAI-compatible real provider answer support.
- Answer response validation.
- Confidence-aware output.
- External-knowledge rejection.
- Conversation history support.
- Question/comparison CLI.
- Answer JSON output.
- Tests for retrieval, aliases, comparison, missing evidence, mock answers, history, CLI, and source grounding.

## CLI

```powershell
.\.venv\Scripts\python.exe scripts\ask_graph.py knowledge-graph.json --question "What is Active recall?" --concept "Active recall" --provider mock --output answer.json --pretty

.\.venv\Scripts\python.exe scripts\ask_graph.py knowledge-graph.json --compare "Active recall" "Spaced repetition" --provider mock --output comparison.json --pretty
```

## Known limitations

- Retrieval is lexical, not semantic or embedding-based.
- Cross-document comparison is evidence-based and does not perform a full LLM synthesis unless a real provider is selected.
- Real provider answer quality depends on model behavior.
- External knowledge is rejected only through the response contract; provider prompts explicitly prohibit it.
- Conversation history is passed to the provider but no persistent conversation store is introduced.
- No vector database, question-answer evaluation dataset, or Folio adapter was implemented.
