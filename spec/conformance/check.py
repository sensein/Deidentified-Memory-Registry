#!/usr/bin/env python3
"""Check any reader CLI against the conformance vectors.

usage: python3 spec/conformance/check.py "node js/node.mjs"
The command receives FILE QUERY LIMIT and must print a JSON array of [id, score] pairs.
"""
import json
import shlex
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    command = shlex.split(sys.argv[1])
    failures = 0
    for name in ("fixture-queries.json", "release-queries.json"):
        spec = json.loads((HERE / name).read_text("utf-8"))
        for case in spec["queries"]:
            out = subprocess.run([*command, str(ROOT / spec["file"]), case["query"], str(spec["limit"])], capture_output=True, text=True)
            try:
                got = json.loads(out.stdout)
            except json.JSONDecodeError:
                got = None
            want = case["expected"]
            ok = got is not None and [h[0] for h in got] == [h[0] for h in want] and all(abs(a[1] - b[1]) <= 1e-6 for a, b in zip(got, want))
            failures += not ok
            print(("ok  " if ok else "FAIL"), name, repr(case["query"]), "" if ok else f"got {got}")
    print("all vectors passed" if not failures else f"{failures} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
