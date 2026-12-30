import json

from document_intelligence.chunking_cli import main


def test_chunk_cli_writes_versioned_json(tmp_path):
    extraction = {
        "schema_version": "2.0.0",
        "input_root": "/authorized",
        "started_at": "2026-12-30T00:00:00Z",
        "completed_at": "2026-12-30T00:01:00Z",
        "discovery": {},
        "summary": {},
        "documents": [{
            "schema_version": "2.0.0",
            "document_id": "doc:test",
            "filename": "test.txt",
            "source_path": "/authorized/test.txt",
            "format": "txt",
            "file_metadata": {
                "size_bytes": 1,
                "modified_at": "2026-12-30T00:00:00Z",
                "sha256": "a" * 64,
            },
            "status": "completed",
            "warnings": [],
            "errors": [],
            "blocks": [{
                "block_id": "doc:test:block:0",
                "block_index": 0,
                "kind": "paragraph",
                "text": "A paragraph.",
                "location": {"type": "line", "line_number": 1},
                "section_path": [],
                "heading_level": None,
                "order": 0,
            }],
            "extraction_metadata": {},
        }],
    }
    input_path = tmp_path / "extraction.json"
    output_path = tmp_path / "chunks.json"
    input_path.write_text(json.dumps(extraction), encoding="utf-8")

    exit_code = main([
        str(input_path),
        "--output",
        str(output_path),
        "--max-tokens",
        "100",
        "--overlap-tokens",
        "0",
        "--pretty",
    ])

    assert exit_code == 0
    payload = json.loads(output_path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "2.1.0"
    assert payload["documents"][0]["chunks"][0]["content"] == "A paragraph."
