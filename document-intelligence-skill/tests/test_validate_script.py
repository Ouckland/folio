import json
from pathlib import Path

from scripts.validate_graph import validate_graph


SKILL_ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = SKILL_ROOT / "schemas" / "knowledge-graph.schema.json"
EXAMPLE_PATH = SKILL_ROOT / "examples" / "example-knowledge-graph.json"


def test_validate_graph_returns_no_errors_for_example():
    with SCHEMA_PATH.open("r", encoding="utf-8") as source:
        schema = json.load(source)
    with EXAMPLE_PATH.open("r", encoding="utf-8") as source:
        graph = json.load(source)
    assert validate_graph(graph, schema) == []


def test_validate_graph_returns_errors_for_invalid_schema_data():
    with SCHEMA_PATH.open("r", encoding="utf-8") as source:
        schema = json.load(source)
    assert validate_graph({"schema_version": "1.0.0"}, schema)
