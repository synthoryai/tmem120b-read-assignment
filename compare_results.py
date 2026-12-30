"""Compare two aggregate result files without modifying either one. Standard library only."""

import argparse
import json
import math
from pathlib import Path
import sys


def fields(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"Duplicate JSON key {key!r}")
        obj[key] = value
    return obj


def check(ref, observed, path, abs_tol, rel_tol):
    if isinstance(ref, dict):
        if not isinstance(observed, dict) or ref.keys() != observed.keys():
            raise ValueError(f"Field set differs at {path}")
        return sum(check(v, observed[k], f"{path}.{k}", abs_tol, rel_tol)
                   for k, v in ref.items())
    if isinstance(ref, list):
        if not isinstance(observed, list) or len(ref) != len(observed):
            raise ValueError(f"List length or type differs at {path}")
        return sum(check(a, b, f"{path}[{i}]", abs_tol, rel_tol)
                   for i, (a, b) in enumerate(zip(ref, observed)))
    if isinstance(ref, float):
        if (type(observed) not in (float, int) or not math.isfinite(ref)
                or not math.isfinite(observed)
                or not math.isclose(ref, observed, rel_tol=rel_tol, abs_tol=abs_tol)):
            raise ValueError(f"Non-finite value or numeric mismatch at {path}")
    elif type(ref) is not type(observed) or ref != observed:
        raise ValueError(f"Value or type differs at {path}")
    return 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("actual", type=Path)
    for flag in ("--atol", "--rtol"):
        parser.add_argument(flag, type=float, required=True)
    args = parser.parse_args()
    if not all(math.isfinite(x) and x >= 0 for x in (args.atol, args.rtol)):
        parser.error("Tolerances must be finite and nonnegative")
    try:
        if args.reference.samefile(args.actual):
            raise ValueError("The two paths identify the same file")
        values = [json.loads(f.read_text(encoding="utf-8-sig"), object_pairs_hook=fields)
                  for f in (args.reference, args.actual)]
        n = check(*values, "$", args.atol, args.rtol)
        if not n:
            raise ValueError("Empty result has no verifiable fields")
    except (OSError, ValueError, OverflowError) as error:
        print(f"Comparison failed at first discrepancy: {error}", file=sys.stderr)
        return 1
    print(f"Matched {n} scalar fields (atol={args.atol:g}, rtol={args.rtol:g}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
