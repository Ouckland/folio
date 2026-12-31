import json
from pathlib import Path

from document_intelligence.visualization_cli import main


SKILL_ROOT = Path(__file__).resolve().parents[1]
EXAMPLE_PATH = SKILL_ROOT / "examples" / "example-knowledge-graph.json"


def test_visualization_cli_writes_all_formats(tmp_path):
    output_dir = tmp_path / "visualization"
    exit_code = main([
        str(EXAMPLE_PATH),
        "--output-dir",
        str(output_dir),
        "--formats",
        "mermaid,html,text",
    ])
    assert exit_code == 0
    assert (output_dir / "knowledge-graph.mmd").is_file()
    assert (output_dir / "knowledge-graph.html").is_file()
    assert (output_dir / "knowledge-graph.txt").is_file()


def test_visualization_cli_rejects_unknown_format(tmp_path):
    exit_code = main([
        str(EXAMPLE_PATH),
        "--output-dir",
        str(tmp_path),
        "--formats",
        "svg",
    ])
    assert exit_code == 1
