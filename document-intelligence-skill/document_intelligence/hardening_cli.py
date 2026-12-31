import argparse
import json
import sys
from pathlib import Path

from .hardening import (
    HardeningError,
    validate_authorized_root,
    validate_host_environment,
    validate_output_target,
)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Check host environment and authorized filesystem targets.",
    )
    parser.add_argument("--input-root")
    parser.add_argument("--output")
    parser.add_argument("--pretty", action="store_true")
    args = parser.parse_args(argv)
    report = validate_host_environment()
    checks = []
    try:
        if args.input_root:
            root = validate_authorized_root(args.input_root)
            checks.append({"check": "authorized_root", "path": str(root)})
        if args.output:
            output = validate_output_target(args.output, args.input_root)
            checks.append({"check": "output_target", "path": str(output)})
    except HardeningError as error:
        print(str(error), file=sys.stderr)
        return 1
    result = {"host": report, "checks": checks}
    print(json.dumps(result, indent=2 if args.pretty else None))
    return 0
