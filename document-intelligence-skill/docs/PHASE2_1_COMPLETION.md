# Phase 2.1 Completion Report

## Objective

Transform normalized Phase 2 extraction blocks into deterministic, bounded, traceable chunks suitable for later semantic processing.

## Implemented

- Configurable maximum token budget.
- Configurable overlap budget.
- Replaceable `TokenEstimator` interface.
- Character-based fallback estimator.
- Deterministic grouping of consecutive blocks.
- Page and section boundary preferences.
- Oversized individual block splitting.
- Block-level overlap.
- Stable chunk IDs.
- Original block IDs and source locations in every chunk.
- Version `2.1.0` chunk JSON output.
- Empty-document handling.
- Processing warnings.
- Chunking CLI.
- Tests for small/large/empty documents, pages, sections, overlap, oversized blocks, source traceability, content preservation, determinism, and configurable budgets.

## Known limitations

- Character fallback estimation is approximate and provider-specific tokenizers differ.
- Overlap is block-based, not exact token-based text overlap.
- DOCX page numbers remain unavailable from Phase 2 extraction.
- A single oversized indivisible block can exceed the configured maximum budget.
- Overlap may exceed the configured maximum when an indivisible block is required.
- Phase 2.1 does not call an LLM or generate concepts/relationships.
