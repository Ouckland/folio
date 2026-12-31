import json
from pathlib import Path

from document_intelligence.reasoning_cli import main


SKILL_ROOT = Path(__file__).resolve().parents[1]
EXAMPLE_PATH = SKILL_ROOT / "examples" / "example-knowledge-graph.json"


def test_reasoning_cli_mock_answer_writes_json(tmp_path):
    output = tmp_path / "answer.json"
    exit_code = main([
        str(EXAMPLE_PATH),
        "--question",
        "What is Active recall?",
        "--concept",
        "Active recall",
        "--provider",
        "mock",
        "--output",
        str(output),
        "--pretty",
    ])
    assert exit_code == 0
    result = json.loads(output.read_text(encoding="utf-8"))
    assert result["status"] == "answered"
    assert result["evidence"]


def test_reasoning_cli_compare_writes_json(tmp_path):
    output = tmp_path / "compare.json"
    exit_code = main([
        str(EXAMPLE_PATH),
        "--compare",
        "Active recall",
        "Active recall",
        "--provider",
        "mock",
        "--output",
        str(output),
    ])
    assert exit_code == 0
    result = json.loads(output.read_text(encoding="utf-8"))
    assert result["status"] == "answered"
