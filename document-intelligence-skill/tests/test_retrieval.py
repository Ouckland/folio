import json
from pathlib import Path

from document_intelligence.retrieval import GraphRetriever


SKILL_ROOT = Path(__file__).resolve().parents[1]
EXAMPLE_PATH = SKILL_ROOT / "examples" / "example-knowledge-graph.json"


def graph():
    return json.loads(EXAMPLE_PATH.read_text(encoding="utf-8"))


def test_find_concept_exact_alias_and_search():
    retriever = GraphRetriever(graph())
    assert retriever.find_concept("Active recall")["id"] == "concept:active-recall"
    assert retriever.find_concept("retrieval practice")["id"] == "concept:active-recall"
    assert retriever.search("Active recall")


def test_related_and_contradiction_retrieval():
    retriever = GraphRetriever(graph())
    relationships = retriever.related("concept:active-recall")
    assert relationships
    assert retriever.contradictions("concept:active-recall") == []


def test_compare_returns_both_concepts_and_evidence():
    retriever = GraphRetriever(graph())
    comparison = retriever.compare("concept:active-recall", "concept:active-recall")
    assert comparison
    assert comparison["first"]["id"] == "concept:active-recall"
    assert comparison["second"]["id"] == "concept:active-recall"


def test_missing_evidence_context_is_reported():
    retriever = GraphRetriever(graph())
    context = retriever.context("What is unknown?", mode="answer")
    assert context.missing_evidence
    assert context.evidence == []
