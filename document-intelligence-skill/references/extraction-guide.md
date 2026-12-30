# Extraction Guide

## Initial supported formats

- PDF: deterministic text extraction; OCR is a later phase.
- DOCX: deterministic paragraph/table extraction.
- TXT: UTF-8 text with fallback encoding reporting.
- Markdown: text plus heading structure.

## Source-location requirements

Every extracted chunk should preserve:

- Document identity.
- Format.
- Page number where available.
- Section title where available.
- Line or range information where available.
- Original text excerpt.

For ambiguous locations, preserve the closest known location and mark uncertainty in processing metadata.

## Large documents

Later extraction phases must chunk content without losing source locations. Chunk boundaries should not remove page or section context.

## Original files

Extraction must read source files without modifying them. Duplicate detection should compare document identity and hashes, not overwrite files.
