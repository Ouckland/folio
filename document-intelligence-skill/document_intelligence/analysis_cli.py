import argparse
import json
import sys
from pathlib import Path

from .graph_builder import build_graph
from .graph_integrity import validate_graph_integrity
from .providers import MockProvider, OpenAICompatibleProvider, ProviderError
from .semantic import analyze_chunks


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Analyze chunk JSON and generate a source-grounded knowledge graph.",
    )
    parser.add_argument("chunks", type=Path)
    parser.add_argument("--provider", choices=["mock", "openai"], default="mock")
    parser.add_argument("--output", type=Path, default=Path("knowledge-graph.json"))
    parser.add_argument("--progress-file", type=Path)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--model")
    parser.add_argument("--base-url")
    parser.add_argument("--api-key-env", default="DOCUMENT_INTELLIGENCE_API_KEY")
    parser.add_argument("--timeout", type=int, default=60)
    parser.add_argument("--retries", type=int, default=2)
    parser.add_argument("--start-index", type=int, default=0)
    parser.add_argument("--max-chunks", type=int)
    parser.add_argument("--pretty", action="store_true")
    args = parser.parse_args(argv)

    try:
        chunk_output = json.loads(args.chunks.read_text(encoding="utf-8"))
        if args.provider == "mock":
            provider = MockProvider()
        else:
            provider = OpenAICompatibleProvider.from_environment(
                model=args.model,
                base_url=args.base_url,
                api_key_env=args.api_key_env,
            )
            provider.timeout = args.timeout
            provider.retries = args.retries
        analysis = analyze_chunks(
            chunk_output,
            provider,
            progress_path=args.progress_file,
            resume=args.resume,
            start_index=args.start_index,
            max_chunks=args.max_chunks,
        )
        graph = build_graph(chunk_output, analysis, provider.name)
        integrity_errors = validate_graph_integrity(graph)
        if integrity_errors:
            raise ValueError(
                "Generated graph failed semantic integrity validation: "
                + "; ".join(
                    f"{error['code']}:{error.get('node_id') or error.get('relationship_id') or ''}"
                    for error in integrity_errors[:10]
                )
            )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(graph, indent=2 if args.pretty else None, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    except (OSError, json.JSONDecodeError, ProviderError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 1

    print(
        f"Generated graph with {len(graph['nodes'])} nodes and "
        f"{len(graph['relationships'])} relationships."
    )
    print(
        f"Concepts={len(analysis['concepts'])}, "
        f"possible_matches={len(analysis['possible_matches'])}, "
        f"failed_chunks={len(analysis['errors'])}."
    )
    print(f"Output: {args.output}")
    return 0
