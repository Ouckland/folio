import json
from pathlib import Path

from document_intelligence.evaluation import evaluate_graph, load_dataset


SKILL_ROOT = Path(__file__).resolve().parents[1]
EXAMPLE_PATH = SKILL_ROOT / "examples" / "example-knowledge-graph.json"
DATASET_PATH = SKILL_ROOT / "evaluation" / "dataset.json"


def test_evaluation_reports_concept_relationship_and_evidence_metrics():
    graph = json.loads(EXAMPLE_PATH.read_text(encoding="utf-8"))
    dataset = load_dataset(DATASET_PATH)
    result = evaluate_graph(graph, dataset)
    assert result["concepts"]["expected"] > 0
    assert result["relationships"]["expected"] > 0
    assert result["source_evidence"]["ratio"] == 1.0


def test_evaluation_empty_expected_dataset_returns_zero_metrics():
    graph = json.loads(EXAMPLE_PATH.read_text(encoding="utf-8"))
    result = evaluate_graph(graph, {"cases": []})
    assert result["concepts"]["precision"] == 0.0
    assert result["relationships"]["recall"] == 0.0
