import json
import copy
from pathlib import Path

from document_intelligence.providers import MockProvider
from document_intelligence.reasoning import answer_compare, answer_question


SKILL_ROOT = Path(__file__).resolve().parents[1]
EXAMPLE_PATH = SKILL_ROOT / "examples" / "example-knowledge-graph.json"


def graph():
    return json.loads(EXAMPLE_PATH.read_text(encoding="utf-8"))


def test_mock_answer_is_source_grounded():
    result = answer_question(
        graph(),
        "What is Active recall?",
        MockProvider(),
        concept_names=["Active recall"],
    )
    assert result["status"] == "answered"
    assert result["answer"]
    assert result["evidence"]
    assert result["external_knowledge_used"] is False


def test_missing_evidence_returns_insufficient():
    result = answer_question(
        graph(),
        "What is unknown concept?",
        MockProvider(),
    )
    assert result["status"] == "insufficient_evidence"
    assert result["confidence"] == 0


def test_compare_uses_two_concepts():
    result = answer_compare(
        graph(),
        "Active recall",
        "Active recall",
        MockProvider(),
    )
    assert result["status"] == "answered"
    assert "Active recall" in result["answer"]


def test_history_is_included_in_provider_prompt():
    class HistoryProvider:
        name = "history"

        def generate(self, prompt, response_schema=None):
            payload = json.loads(prompt)
            assert payload["history"] == [{"question": "Earlier", "answer": "Earlier answer"}]
            return {
                "answer": "A source-grounded answer.",
                "status": "answered",
                "confidence": 0.8,
                "evidence": payload["context"]["evidence"],
                "external_knowledge_used": False,
            }

    result = answer_question(
        graph(),
        "What is Active recall?",
        HistoryProvider(),
        concept_names=["Active recall"],
        history=[{"question": "Earlier", "answer": "Earlier answer"}],
    )
    assert result["status"] == "answered"


def test_real_provider_evidence_must_match_retrieved_context():
    class InvalidEvidenceProvider:
        name = "invalid_evidence"

        def generate(self, prompt, response_schema=None):
            return {
                "answer": "An unsupported answer.",
                "status": "answered",
                "confidence": 0.9,
                "evidence": [{
                    "document_id": "doc:missing",
                    "location": {"type": "unknown"},
                    "excerpt": "Invented evidence.",
                }],
                "external_knowledge_used": False,
            }

    result = answer_question(
        graph(),
        "What is Active recall?",
        InvalidEvidenceProvider(),
        concept_names=["Active recall"],
    )
    assert result["status"] == "insufficient_evidence"
    assert "Answer evidence was not found" in result["error"]


def test_contradiction_context_requires_contradictory_status():
    custom = graph()
    custom["relationships"][0]["type"] = "contradicts"
    custom["relationships"][0]["classification"] = "explicit"
    custom["relationships"][0]["source"] = "concept:active-recall"
    custom["relationships"][0]["target"] = "concept:active-recall"
    result = answer_question(
        custom,
        "What is Active recall?",
        MockProvider(),
        concept_names=["Active recall"],
    )
    assert result["status"] == "contradictory"


def test_cross_document_compare_uses_both_concept_evidence():
    custom = graph()
    second = copy.deepcopy(custom["nodes"][2])
    second["id"] = "concept:spaced-repetition"
    second["label"] = "Spaced repetition"
    second["properties"]["definition"] = "Reviewing information at increasing intervals."
    second["source_references"] = [{
        "document_id": "doc:second",
        "location": {"type": "page", "page_number": 2},
        "excerpt": "Spaced repetition reviews information at increasing intervals.",
    }]
    custom["nodes"].append(second)
    custom["documents"].append({
        "document_id": "doc:second",
        "title": "Second document",
        "filename": "second.txt",
        "format": "txt",
        "sha256": "b" * 64,
    })
    result = answer_compare(
        custom,
        "Active recall",
        "Spaced repetition",
        MockProvider(),
    )
    assert result["status"] == "answered"
    assert "Active recall" in result["answer"]
    assert "Spaced repetition" in result["answer"]
    assert {
        evidence["document_id"]
        for evidence in result["evidence"]
    } == {"doc:course-notes", "doc:research-paper", "doc:second"}
