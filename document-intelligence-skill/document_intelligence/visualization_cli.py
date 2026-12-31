import argparse
import json
import sys
from pathlib import Path

from .visualization import VisualizationError, render_outputs


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Render a knowledge graph as Mermaid, standalone HTML, and text."
    )
    parser.add_argument("graph", type=Path)
    parser.add_argument("--output-dir", type=Path, default=Path("visualization"))
    parser.add_argument(
        "--formats",
        default="mermaid,html,text",
        help="Comma-separated formats: mermaid,html,text",
    )
    args = parser.parse_args(argv)
    formats = tuple(
        item.strip()
        for item in args.formats.split(",")
        if item.strip()
    )
    invalid = set(formats) - {"mermaid", "html", "text"}
    if invalid:
        print(f"Unsupported visualization formats: {sorted(invalid)}", file=sys.stderr)
        return 1
    try:
        graph = json.loads(args.graph.read_text(encoding="utf-8"))
        outputs = render_outputs(graph, args.output_dir, formats)
    except (OSError, json.JSONDecodeError, VisualizationError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 1
    for format_name, path in outputs.items():
        print(f"{format_name}: {path}")
    return 0
