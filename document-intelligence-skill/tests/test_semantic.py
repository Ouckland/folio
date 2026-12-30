import json
import os
from pathlib import Path

import pytest

from document_intelligence.graph_builder import build_graph
from document_intelligence.providers import MockProvider, OpenAICompatibleProvider, ProviderError
from document_intelligence.semantic import analyze_chunks


def chunk_output():
    return {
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
                    "size_bytes": 100,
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


def test_mock_provider_extracts_grounded_concept():
    analysis = analyze_chunks(chunk_output(), MockProvider())

    assert analysis["concepts"]
    concept = analysis["concepts"][0]
    assert concept["canonical_name"] == "Active recall"
    assert concept["definition"]
    assert concept["evidence"][0]["document_id"] == "doc:test"
    assert concept["evidence"][0]["block_id"] == "doc:test:block:0"


def test_invalid_evidence_is_rejected():
    class InvalidProvider:
        name = "invalid"

        def generate(self, prompt, response_schema=None):
            payload = json.loads(prompt)
            if payload["task"] == "concept_extraction":
                return {
                    "concepts": [{
                        "canonical_name": "Invented",
                        "description": "Not in source.",
                        "definition": "",
                        "aliases": [],
                        "category": "concept",
                        "confidence": 0.9,
                        "evidence": [{
                            "document_id": "doc:test",
                            "filename": "test.txt",
                            "chunk_id": "chunk:test",
                            "block_id": "doc:test:block:missing",
                            "location": {"type": "line", "line_number": 1},
                            "excerpt": "Invented",
                        }],
                    }],
                }
            return {"relationships": []}

    analysis = analyze_chunks(chunk_output(), InvalidProvider())

    assert analysis["concepts"] == []


def test_generated_graph_passes_existing_schema():
    analysis = analyze_chunks(chunk_output(), MockProvider())
    graph = build_graph(chunk_output(), analysis, "mock")

    assert graph["schema_version"] == "1.0.0"
    assert graph["documents"][0]["document_id"] == "doc:test"
    assert any(node["type"] == "concept" for node in graph["nodes"])
    assert graph["relationships"]


def test_real_provider_configuration_requires_api_key(monkeypatch):
    monkeypatch.delenv("DOCUMENT_INTELLIGENCE_API_KEY", raising=False)
    with pytest.raises(ProviderError):
        OpenAICompatibleProvider.from_environment()


def test_real_provider_configuration_reads_environment(monkeypatch):
    monkeypatch.setenv("DOCUMENT_INTELLIGENCE_API_KEY", "test-key")
    monkeypatch.setenv("DOCUMENT_INTELLIGENCE_MODEL", "test-model")
    monkeypatch.setenv("DOCUMENT_INTELLIGENCE_BASE_URL", "http://localhost:9999/v1")
    provider = OpenAICompatibleProvider.from_environment()

    assert provider.api_key == "test-key"
    assert provider.model == "test-model"
    assert provider.base_url == "http://localhost:9999/v1"


def test_mock_provider_rejects_unknown_task():
    with pytest.raises(ProviderError):
        MockProvider().generate(json.dumps({"task": "unknown"}))


def test_resume_reuses_completed_chunk_response(tmp_path):
    class CountingProvider:
        name = "counting"

        def __init__(self):
            self.concept_calls = 0
            self.relationship_calls = 0

        def generate(self, prompt, response_schema=None):
            payload = json.loads(prompt)
            if payload["task"] == "concept_extraction":
                self.concept_calls += 1
                return {
                    "concepts": [{
                        "canonical_name": "Active recall",
                        "description": "A concept.",
                        "definition": "",
                        "aliases": [],
                        "category": "concept",
                        "confidence": 0.7,
                        "evidence": [{
                            "document_id": "doc:test",
                            "filename": "test.txt",
                            "chunk_id": "chunk:test",
                            "block_id": "doc:test:block:0",
                            "location": {"type": "line", "line_number": 1},
                            "excerpt": "Active recall",
                        }],
                    }],
                }
            self.relationship_calls += 1
            return {"relationships": []}

    progress = tmp_path / "progress.json"
    provider = CountingProvider()
    analyze_chunks(chunk_output(), provider, progress_path=progress)
    assert provider.concept_calls == 1
    assert provider.relationship_calls == 1

    resumed_provider = CountingProvider()
    analysis = analyze_chunks(
        chunk_output(),
        resumed_provider,
        progress_path=progress,
        resume=True,
    )
    assert resumed_provider.concept_calls == 0
    assert resumed_provider.relationship_calls == 0
    assert analysis["concepts"][0]["canonical_name"] == "Active recall"


def test_malformed_concept_response_is_rejected_without_crashing():
    class MalformedProvider:
        name = "malformed"

        def generate(self, prompt, response_schema=None):
            payload = json.loads(prompt)
            if payload["task"] == "concept_extraction":
                return {"concepts": [{"canonical_name": "Bad", "evidence": None}]}
            return {"relationships": []}

    analysis = analyze_chunks(chunk_output(), MalformedProvider())
    assert analysis["concepts"] == []
    assert analysis["failed_chunks"] == 1


def test_processing_limit_is_reported():
    analysis = analyze_chunks(
        chunk_output(),
        MockProvider(),
        start_index=1,
        max_chunks=1,
    )
    assert analysis["limited"] is True


def test_cross_document_mock_relationship_has_both_evidence_items():
    payload = chunk_output()
    second = json.loads(json.dumps(payload["documents"][0]))
    second["document_metadata"]["document_id"] = "doc:second"
    second["document_metadata"]["filename"] = "second.txt"
    second["document_metadata"]["file_metadata"]["sha256"] = "b" * 64
    second["chunks"][0]["chunk_id"] = "chunk:second"
    second["chunks"][0]["source_block_ids"] = ["doc:second:block:0"]
    second["chunks"][0]["source_blocks"][0]["block_id"] = "doc:second:block:0"
    second["chunks"][0]["source_blocks"][0]["text"] = "Spaced repetition is reviewing information over time."
    second["chunks"][0]["content"] = second["chunks"][0]["source_blocks"][0]["text"]
    payload["documents"].append(second)

    analysis = analyze_chunks(payload, MockProvider())
    cross_document = [
        relationship
        for relationship in analysis["relationships"]
        if relationship["classification"] == "inferred"
        and len(relationship["evidence"]) == 2
    ]
    assert cross_document
    assert {
        evidence["document_id"]
        for evidence in cross_document[0]["evidence"]
    } == {"doc:test", "doc:second"}
