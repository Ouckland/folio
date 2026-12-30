import copy

from document_intelligence.chunking import (
    CharacterTokenEstimator,
    ChunkingConfig,
    ChunkingError,
    chunk_extraction_output,
)


def extraction_payload(blocks):
    return {
        "schema_version": "2.0.0",
        "input_root": "/authorized",
        "started_at": "2026-12-30T00:00:00Z",
        "completed_at": "2026-12-30T00:01:00Z",
        "discovery": {
            "input_root": "/authorized",
            "started_at": "2026-12-30T00:00:00Z",
            "completed_at": "2026-12-30T00:00:01Z",
            "supported_formats": ["pdf", "docx", "txt", "md"],
            "summary": {},
            "documents": [],
            "unsupported_files": [],
            "errors": [],
        },
        "summary": {},
        "documents": [{
            "schema_version": "2.0.0",
            "document_id": "doc:test",
            "filename": "test.txt",
            "source_path": "/authorized/test.txt",
            "format": "txt",
            "file_metadata": {
                "size_bytes": 100,
                "modified_at": "2026-12-30T00:00:00Z",
                "sha256": "a" * 64,
            },
            "status": "completed",
            "warnings": [],
            "errors": [],
            "blocks": blocks,
            "extraction_metadata": {"encoding": "utf-8-sig"},
        }],
    }


def block(index, text, location, section_path=None, kind="paragraph", order=None):
    return {
        "block_id": f"doc:test:block:{index}",
        "block_index": index,
        "kind": kind,
        "text": text,
        "location": location,
        "section_path": section_path or [],
        "heading_level": None,
        "order": index if order is None else order,
    }


def test_small_document_is_one_traceable_chunk():
    payload = extraction_payload([
        block(0, "First paragraph.", {"type": "line", "line_number": 1}),
        block(1, "Second paragraph.", {"type": "line", "line_number": 3}),
    ])

    output = chunk_extraction_output(
        payload,
        config=ChunkingConfig(max_tokens=100, overlap_tokens=0),
    )

    chunk = output["documents"][0]["chunks"][0]
    assert chunk["content"] == "First paragraph.\n\nSecond paragraph."
    assert chunk["source_block_ids"] == [
        "doc:test:block:0",
        "doc:test:block:1",
    ]
    assert chunk["source_locations"] == [
        {"type": "line", "line_number": 1},
        {"type": "line", "line_number": 3},
    ]
    assert chunk["chunk_index"] == 0
    assert chunk["chunk_id"].startswith("chunk:")


def test_large_document_is_bounded_and_preserves_all_content():
    blocks = [
        block(index, "word " * 20, {"type": "page", "page_number": 1})
        for index in range(10)
    ]
    payload = extraction_payload(blocks)

    output = chunk_extraction_output(
        payload,
        config=ChunkingConfig(max_tokens=15, overlap_tokens=0),
    )

    chunks = output["documents"][0]["chunks"]
    assert len(chunks) > 1
    assert all(chunk["estimated_tokens"] <= 15 for chunk in chunks)
    for original in blocks:
        reconstructed = "".join(
            chunk["content"]
            for chunk in chunks
            if original["block_id"] in chunk["source_block_ids"]
        )
        assert reconstructed == original["text"]
    assert len({
        source_id
        for chunk in chunks
        for source_id in chunk["source_block_ids"]
    }) == 10


def test_multiple_pages_and_sections_use_boundaries():
    blocks = [
        block(0, "Page one.", {"type": "page", "page_number": 1}, ["Chapter"]),
        block(1, "Section A.", {"type": "section", "section_title": "A"}, ["Chapter", "A"]),
        block(2, "Section B.", {"type": "section", "section_title": "B"}, ["Chapter", "B"]),
        block(3, "Page two.", {"type": "page", "page_number": 2}, ["Chapter", "B"]),
    ]
    payload = extraction_payload(blocks)

    output = chunk_extraction_output(
        payload,
        config=ChunkingConfig(max_tokens=100, overlap_tokens=0),
    )

    chunks = output["documents"][0]["chunks"]
    assert len(chunks) == 3
    assert chunks[0]["source_block_ids"] == ["doc:test:block:0"]
    assert chunks[1]["source_block_ids"] == ["doc:test:block:1"]
    assert chunks[2]["source_block_ids"] == ["doc:test:block:2", "doc:test:block:3"]


def test_overlap_reuses_source_identity_and_preserves_current_content():
    payload = extraction_payload([
        block(0, "A", {"type": "line", "line_number": 1}),
        block(1, "B", {"type": "line", "line_number": 2}),
        block(2, "C", {"type": "line", "line_number": 3}),
    ])

    output = chunk_extraction_output(
        payload,
        config=ChunkingConfig(max_tokens=1, overlap_tokens=1),
    )

    chunks = output["documents"][0]["chunks"]
    assert len(chunks) == 3
    assert chunks[1]["overlap_source_block_ids"] == ["doc:test:block:0"]
    assert chunks[1]["source_block_ids"] == [
        "doc:test:block:0",
        "doc:test:block:1",
    ]
    assert chunks[1]["content"].startswith("A\n\n")
    assert "B" in chunks[1]["content"]


def test_oversized_block_is_split_with_traceable_segments():
    original = "abcdefghij"
    payload = extraction_payload([
        block(0, original, {"type": "page", "page_number": 1}),
    ])

    output = chunk_extraction_output(
        payload,
        config=ChunkingConfig(max_tokens=2, overlap_tokens=0, chars_per_token=1),
    )

    chunks = output["documents"][0]["chunks"]
    assert len(chunks) == 5
    assert "".join(chunk["content"] for chunk in chunks) == original
    assert all(chunk["source_block_ids"] == ["doc:test:block:0"] for chunk in chunks)
    assert all(
        chunk["source_blocks"][0]["segment_count"] == 5
        for chunk in chunks
    )
    assert output["warnings"][0]["code"] == "oversized_block_split"


def test_empty_document_has_warning_and_no_chunks():
    payload = extraction_payload([])

    output = chunk_extraction_output(payload)

    assert output["documents"][0]["chunks"] == []
    assert output["documents"][0]["warnings"][0]["code"] == "empty_document"


def test_output_is_deterministic_and_input_is_not_modified():
    payload = extraction_payload([
        block(0, "A", {"type": "line", "line_number": 1}),
        block(1, "B", {"type": "line", "line_number": 2}),
    ])
    original = copy.deepcopy(payload)

    first = chunk_extraction_output(payload)
    second = chunk_extraction_output(payload)

    assert first == second
    assert payload == original


def test_configurable_size_changes_chunk_count():
    payload = extraction_payload([
        block(index, "word " * 10, {"type": "line", "line_number": index + 1})
        for index in range(4)
    ])

    small = chunk_extraction_output(
        payload,
        config=ChunkingConfig(max_tokens=10, overlap_tokens=0),
    )
    large = chunk_extraction_output(
        payload,
        config=ChunkingConfig(max_tokens=100, overlap_tokens=0),
    )

    assert len(small["documents"][0]["chunks"]) > len(large["documents"][0]["chunks"])


def test_invalid_extraction_schema_is_rejected():
    payload = extraction_payload([])
    payload["schema_version"] = "1.0.0"

    try:
        chunk_extraction_output(payload)
    except ChunkingError:
        return
    raise AssertionError("Expected ChunkingError")


def test_custom_estimator_is_replaceable():
    class WordEstimator(CharacterTokenEstimator):
        name = "word"

        def count(self, text):
            return len(text.split())

    payload = extraction_payload([
        block(0, "one two three", {"type": "line", "line_number": 1}),
    ])
    output = chunk_extraction_output(
        payload,
        config=ChunkingConfig(max_tokens=2, overlap_tokens=0),
        estimator=WordEstimator(),
    )

    assert output["chunking_config"]["estimator"] == "word"
    assert output["documents"][0]["chunks"][0]["source_block_ids"] == [
        "doc:test:block:0",
    ]
