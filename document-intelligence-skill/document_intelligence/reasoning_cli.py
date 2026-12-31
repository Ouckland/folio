import argparse
import json
import sys
from pathlib import Path

from .providers import MockProvider, OpenAICompatibleProvider, ProviderError
from .reasoning import answer_compare, answer_question


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Ask a source-grounded question against a knowledge graph.",
    )
    parser.add_argument("graph", type=Path)
    parser.add_argument("--question")
    parser.add_argument("--compare", nargs=2, metavar=("FIRST", "SECOND"))
    parser.add_argument("--concept", action="append", default=[])
    parser.add_argument("--mode", choices=["auto", "answer", "compare", "relationships"], default="auto")
    parser.add_argument("--provider", choices=["mock", "openai"], default="mock")
    parser.add_argument("--output", type=Path, default=Path("answer.json"))
    parser.add_argument("--history", type=Path)
    parser.add_argument("--model")
    parser.add_argument("--base-url")
    parser.add_argument("--api-key-env", default="DOCUMENT_INTELLIGENCE_API_KEY")
    parser.add_argument("--timeout", type=int, default=60)
    parser.add_argument("--retries", type=int, default=2)
    parser.add_argument("--pretty", action="store_true")
    args = parser.parse_args(argv)
    if not args.question and not args.compare:
        print("Provide --question or --compare FIRST SECOND.", file=sys.stderr)
        return 1
    try:
        graph = json.loads(args.graph.read_text(encoding="utf-8"))
        history = (
            json.loads(args.history.read_text(encoding="utf-8"))
            if args.history
            else []
        )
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
        if args.compare:
            result = answer_compare(
                graph,
                args.compare[0],
                args.compare[1],
                provider,
                history=history,
            )
        else:
            result = answer_question(
                graph,
                args.question,
                provider,
                mode=args.mode,
                concept_names=args.concept,
                history=history,
            )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(result, indent=2 if args.pretty else None, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    except (OSError, json.JSONDecodeError, ProviderError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 1
    print(f"Status={result['status']} Confidence={result['confidence']}")
    print(result["answer"])
    print(f"Output: {args.output}")
    return 0
