import argparse
import json
import sys
from pathlib import Path

from .chunking import ChunkingConfig, ChunkingError, chunk_extraction_output


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Chunk normalized extraction JSON into traceable LLM-sized chunks.",
    )
    parser.add_argument("input", type=Path, help="Phase 2 extraction JSON")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("chunk-output.json"),
        help="Output JSON path",
    )
    parser.add_argument("--max-tokens", type=int, default=1200)
    parser.add_argument("--overlap-tokens", type=int, default=120)
    parser.add_argument("--chars-per-token", type=int, default=4)
    parser.add_argument("--pretty", action="store_true")
    args = parser.parse_args(argv)

    try:
        config = ChunkingConfig(
            max_tokens=args.max_tokens,
            overlap_tokens=args.overlap_tokens,
            chars_per_token=args.chars_per_token,
        )
        payload = json.loads(args.input.read_text(encoding="utf-8"))
        output = chunk_extraction_output(payload, config=config)
    except (OSError, json.JSONDecodeError, ChunkingError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 1

    try:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("w", encoding="utf-8") as target:
            json.dump(output, target, indent=2 if args.pretty else None, ensure_ascii=False)
            target.write("\n")
    except OSError as error:
        print(f"Could not write output: {error}", file=sys.stderr)
        return 1

    chunk_count = sum(len(document["chunks"]) for document in output["documents"])
    print(
        f"Created {chunk_count} chunks for {len(output['documents'])} documents "
        f"with max_tokens={config.max_tokens}, overlap_tokens={config.overlap_tokens}."
    )
    print(f"Output: {args.output}")
    return 0
