import argparse
import json
import sys
from pathlib import Path

from .evaluation import evaluate_graph, load_dataset


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Evaluate a knowledge graph against a deterministic dataset.",
    )
    parser.add_argument("graph", type=Path)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--pretty", action="store_true")
    args = parser.parse_args(argv)
    try:
        graph = json.loads(args.graph.read_text(encoding="utf-8"))
        dataset = load_dataset(args.dataset)
        result = evaluate_graph(graph, dataset)
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(
                json.dumps(result, indent=2 if args.pretty else None) + "\n",
                encoding="utf-8",
            )
    except (OSError, json.JSONDecodeError, KeyError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2 if args.pretty else None))
    return 0
