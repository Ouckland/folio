#!/usr/bin/env python3
"""Validate a Document Intelligence knowledge graph JSON file."""

import argparse
import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator


SKILL_ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = SKILL_ROOT / "schemas" / "knowledge-graph.schema.json"


def load_json(path):
    with path.open("r", encoding="utf-8") as source:
        return json.load(source)


def validate_graph(graph, schema):
    validator = Draft202012Validator(schema)
    return sorted(
        validator.iter_errors(graph),
        key=lambda error: tuple(str(part) for part in error.absolute_path),
    )


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Validate a knowledge graph against the standalone skill schema.",
    )
    parser.add_argument("graph", type=Path, help="Path to a knowledge graph JSON file")
    parser.add_argument(
        "--schema",
        type=Path,
        default=SCHEMA_PATH,
        help="Optional schema path",
    )
    args = parser.parse_args(argv)

    try:
        graph = load_json(args.graph)
        schema = load_json(args.schema)
    except OSError as error:
        print(f"Could not read JSON: {error}", file=sys.stderr)
        return 1
    except json.JSONDecodeError as error:
        print(
            f"Invalid JSON at line {error.lineno}, column {error.colno}: {error.msg}",
            file=sys.stderr,
        )
        return 1

    errors = validate_graph(graph, schema)
    if errors:
        print(f"Graph is invalid: {len(errors)} schema error(s).", file=sys.stderr)
        for error in errors:
            location = ".".join(str(part) for part in error.absolute_path) or "<root>"
            print(f"- {location}: {error.message}", file=sys.stderr)
        return 1

    print(f"Graph is valid: {args.graph}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
