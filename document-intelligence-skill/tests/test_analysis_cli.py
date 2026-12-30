import json

from document_intelligence.analysis_cli import main


def test_analysis_cli_mock_provider_generates_valid_graph(tmp_path):
    chunks = {
        "schema_version": "2.1.0",
        "input_schema_version": "2.0.0",
        "chunking_config": {},
        "documents": [{
            "document_metadata": {
                "document_id": "doc:test",
                "filename": "test.txt",
                "source_path": "/authorized/test.txt",
                "format": "txt",
                "file_metadata": {
                    "size_bytes": 1,
                    "modified_at": "2026-12-30T00:00:00Z",
                    "sha256": "a" * 64,
                },
            },
            "chunks": [{
                "chunk_id": "chunk:test",
                "chunk_index": 0,
                "content": "Active recall is retrieving information from memory.",
                "estimated_tokens": 10,
                "source_block_ids": ["doc:test:block:0"],
                "source_blocks": [{
                    "block_id": "doc:test:block:0",
                    "block_index": 0,
                    "kind": "paragraph",
                    "text": "Active recall is retrieving information from memory.",
                    "location": {"type": "line", "line_number": 1},
                    "section_path": [],
                    "heading_level": None,
                    "order": 0,
                }],
                "source_locations": [{"type": "line", "line_number": 1}],
                "overlap_source_block_ids": [],
                "overlap_tokens": 0,
                "warning_codes": [],
            }],
            "warnings": [],
        }],
        "warnings": [],
    }
    input_path = tmp_path / "chunks.json"
    output_path = tmp_path / "graph.json"
    input_path.write_text(json.dumps(chunks), encoding="utf-8")

    exit_code = main([
        str(input_path),
        "--provider",
        "mock",
        "--output",
        str(output_path),
        "--pretty",
    ])

    assert exit_code == 0
    graph = json.loads(output_path.read_text(encoding="utf-8"))
    assert graph["schema_version"] == "1.0.0"
    assert graph["documents"][0]["document_id"] == "doc:test"


def test_analysis_cli_rejects_structurally_invalid_empty_collection(tmp_path):
    input_path = tmp_path / "chunks.json"
    output_path = tmp_path / "graph.json"
    input_path.write_text(json.dumps({
        "schema_version": "2.1.0",
        "input_schema_version": "2.0.0",
        "chunking_config": {},
        "documents": [],
        "warnings": [],
    }), encoding="utf-8")
    exit_code = main([
        str(input_path),
        "--provider",
        "mock",
        "--output",
        str(output_path),
    ])
    assert exit_code == 1
