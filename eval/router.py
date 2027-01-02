#!/usr/bin/env python3
"""Does a host-composed deployment of the three pieces reproduce the monolith?

The composition question starts here: before proposing a language primitive, measure
whether routing requests to separate contracts costs anything at all. This script is
the "host glue" a deployment would write by hand — dispatch on `kind`, run that
contract, return its verdict — and it is graded against the 199-line contract's own
fixtures, which the monolith already answers correctly.

If the router reproduces every verdict, integration is not the problem and a bundle
primitive buys auditability rather than function. If it diverges, the divergence is
the bug a primitive would prevent.

    python3 eval/router.py            # grade against has-sop-001's fixtures
    python3 eval/router.py --verbose  # show each decision
"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TASKS = ROOT / "eval" / "tasks"
MONOLITH = TASKS / "has-sop-001"

# the three pieces, and the `kind` each one answers
PIECES = {
    "Handoff": TASKS / "has-sop-001-handoff" / "solution.clause",
    "Change": TASKS / "has-sop-001-change" / "solution.clause",
    "Review": TASKS / "has-sop-001-review" / "solution.clause",
}


def check(contract: Path, request: Path) -> str:
    """Run one contract on one request and return its verdict."""
    out = subprocess.run(
        [sys.executable, "-m", "clause.cli", "check", str(contract), str(request)],
        capture_output=True, text=True,
        env={"PYTHONPATH": str(ROOT / "src"), "PATH": "/usr/bin:/bin"},
    )
    if not out.stdout.strip():
        return f"error:{out.stderr.strip()[:60]}"
    try:
        return json.loads(out.stdout).get("verdict", "?")
    except json.JSONDecodeError:
        return "malformed"


def route(request: dict) -> tuple[str, str]:
    """The glue: pick a contract by kind, or report that nothing handles it."""
    kind = request.get("kind")
    contract = PIECES.get(kind)
    if contract is None:
        return "unrouted", f"no contract for kind {kind!r}"
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
        json.dump(request, fh)
        path = Path(fh.name)
    try:
        return check(contract, path), contract.name
    finally:
        path.unlink()


def main() -> int:
    verbose = "--verbose" in sys.argv
    fixtures = json.loads((MONOLITH / "fixtures.json").read_text(encoding="utf-8"))["fixtures"]
    agree = diverge = 0
    for f in fixtures:
        got, source = route(f["request"])
        ok = got == f["expect"]
        agree += ok
        diverge += not ok
        if verbose or not ok:
            print(f"{'ok  ' if ok else 'DIFF'} {f['id']:26s} expect={f['expect']:15s} "
                  f"got={got:15s} via {source}")
    total = len(fixtures)
    print(f"\ncomposed: {agree}/{total} agree with the monolith's expected verdicts, "
          f"{diverge} diverge")
    return 0 if diverge == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
