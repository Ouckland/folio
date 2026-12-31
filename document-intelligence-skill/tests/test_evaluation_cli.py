import json
from pathlib import Path

from document_intelligence.evaluation_cli import main


SKILL_ROOT = Path(__file__).resolve().parents[1]
EXAMPLE_PATH = SKILL_ROOT / "examples" / "example-knowledge-graph.json"
DATASET_PATH = SKILL_ROOT / "evaluation" / "dataset.json"


def test_evaluation_cli_writes_report(tmp_path):
    output = tmp_path / "report.json"
    exit_code = main([
        str(EXAMPLE_PATH),
        "--dataset",
        str(DATASET_PATH),
        "--output",
        str(output),
        "--pretty",
    ])
    assert exit_code == 0
    report = json.loads(output.read_text(encoding="utf-8"))
    assert "concepts" in report
    assert "relationships" in report
    assert "source_evidence" in report
