import json
from pathlib import Path

from jsonschema import Draft202012Validator


SKILL_ROOT = Path(__file__).resolve().parents[1]


def test_phase1_example_graph_still_validates():
    schema = json.loads(
        (SKILL_ROOT / "schemas" / "knowledge-graph.schema.json").read_text(
            encoding="utf-8"
        )
    )
    graph = json.loads(
        (SKILL_ROOT / "examples" / "example-knowledge-graph.json").read_text(
            encoding="utf-8"
        )
    )
    assert not list(Draft202012Validator(schema).iter_errors(graph))
