import argparse
import json
import sys
from pathlib import Path

from .release import create_release_package


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Create a standalone release zip and SHA-256 manifest.",
    )
    parser.add_argument("--skill-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, default=Path("document-intelligence-skill-release.zip"))
    args = parser.parse_args(argv)
    try:
        result = create_release_package(args.skill_root, args.output)
    except (OSError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0
