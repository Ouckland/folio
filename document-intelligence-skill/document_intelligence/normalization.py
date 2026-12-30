from .models import (
    EXTRACTION_SCHEMA_VERSION,
    ExtractionBlock,
    ExtractionDocument,
    RawExtraction,
)


def normalize_extraction(discovered, raw):
    blocks = []
    for index, raw_block in enumerate(raw.blocks):
        blocks.append(ExtractionBlock(
            block_id=f"{discovered.document_id}:block:{index}",
            block_index=index,
            kind=raw_block["kind"],
            text=raw_block.get("text", ""),
            location=raw_block.get("location", {}),
            section_path=raw_block.get("section_path", []),
            heading_level=raw_block.get("heading_level"),
            order=raw_block.get("order", index),
        ))

    if raw.errors:
        status = "failed" if not blocks else "partial"
    elif raw.warnings:
        status = "completed"
    else:
        status = "completed"

    return ExtractionDocument(
        schema_version=EXTRACTION_SCHEMA_VERSION,
        document_id=discovered.document_id,
        filename=discovered.filename,
        source_path=discovered.source_path,
        format=discovered.format,
        file_metadata={
            "size_bytes": discovered.size_bytes,
            "modified_at": discovered.modified_at,
            "sha256": discovered.sha256,
            "duplicate_of": discovered.duplicate_of,
            "duplicate_group": discovered.duplicate_group,
        },
        status=status,
        warnings=raw.warnings,
        errors=raw.errors,
        blocks=blocks,
        extraction_metadata=raw.metadata,
    )
