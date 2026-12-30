import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator


SKILL_ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = SKILL_ROOT / "schemas" / "knowledge-graph.schema.json"
EXAMPLE_PATH = SKILL_ROOT / "examples" / "example-knowledge-graph.json"


@pytest.fixture
def schema():
    with SCHEMA_PATH.open("r", encoding="utf-8") as source:
        return json.load(source)


def test_schema_is_valid_draft_2020_12(schema):
    Draft202012Validator.check_schema(schema)


def test_example_graph_is_valid(schema):
    with EXAMPLE_PATH.open("r", encoding="utf-8") as source:
        example = json.load(source)
    errors = list(Draft202012Validator(schema).iter_errors(example))
    assert not errors, [error.message for error in errors]


def test_invalid_relationship_target_is_rejected(schema):
    with EXAMPLE_PATH.open("r", encoding="utf-8") as source:
        graph = json.load(source)
    graph["relationships"][0]["target"] = "missing"
    errors = list(Draft202012Validator(schema).iter_errors(graph))
    assert errors
    assert any(
        list(error.absolute_path) == ["relationships", 0, "target"]
        for error in errors
    )


def test_missing_source_reference_is_rejected(schema):
    with EXAMPLE_PATH.open("r", encoding="utf-8") as source:
        graph = json.load(source)
    graph["nodes"][2]["source_references"] = []
    errors = list(Draft202012Validator(schema).iter_errors(graph))
    assert errors
