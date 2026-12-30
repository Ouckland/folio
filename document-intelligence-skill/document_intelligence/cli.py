import argparse
import json
import sys
from pathlib import Path

from .discovery import DiscoveryError
from .service import ExtractionService


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Discover and extract PDF, DOCX, TXT, and Markdown documents.",
    )
    parser.add_argument("directory", type=Path, help="Authorized input directory")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("extraction-output.json"),
        help="Output JSON path",
    )
    parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON")
    args = parser.parse_args(argv)

    try:
        result = ExtractionService().extract_directory(args.directory)
    except DiscoveryError as error:
        print(str(error), file=sys.stderr)
        return 1

    output = result.to_dict()
    try:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("w", encoding="utf-8") as target:
            json.dump(output, target, indent=2 if args.pretty else None, ensure_ascii=False)
            target.write("\n")
    except OSError as error:
        print(f"Could not write output: {error}", file=sys.stderr)
        return 1

    summary = output["summary"]
    discovery = output["discovery"]["summary"]
    print(
        f"Extracted {summary['documents']} documents "
        f"({summary['completed']} completed, {summary['partial']} partial, "
        f"{summary['failed']} failed). "
        f"Discovered {discovery['supported']} supported, "
        f"{discovery['unsupported']} unsupported, "
        f"{discovery['duplicates']} duplicate."
    )
    print(f"Output: {args.output}")
    return 0
