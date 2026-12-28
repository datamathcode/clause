"""Apply the machine fixes a diagnostic carries: `clause check FILE --fix`.

Every `diag/v1` object may carry a `fix`: a byte-span replacement. An agent can
apply it literally; `clause check --fix` does that, re-checks, and repeats until
the program is clean or no diagnostic has a fix left. `--dry-run` prints the plan
(`fix/v1`) without touching the file.
"""

from __future__ import annotations

from .check import check_program
from .diag import DiagError, Diagnostic, Source
from .parser import parse

SCHEMA = "fix/v1"
MAX_ROUNDS = 200


def _apply_once(text: str, diags: list[Diagnostic]) -> tuple[str, list[dict]]:
    """Apply the non-overlapping fixes among `diags`; return (new_text, plan)."""
    raw = text.encode("utf-8")
    edits: list[tuple[int, int, str, str]] = []
    for d in sorted(diags, key=lambda d: (d.fix["start_byte"], d.id)):
        if d.fix is None:
            continue
        start, end, repl = d.fix["start_byte"], d.fix["end_byte"], d.fix["text"]
        if start < 0 or end < start or end > len(raw):
            continue
        if any(start < pe and ps < end for ps, pe, _, _ in edits):
            continue
        edits.append((start, end, repl, d.id))
    out = raw
    for start, end, repl, _ in sorted(edits, key=lambda e: e[0], reverse=True):
        out = out[:start] + repl.encode("utf-8") + out[end:]
    plan = [{"id": diag_id, "start_byte": s, "end_byte": e, "text": repl}
            for s, e, repl, diag_id in sorted(edits)]
    return out.decode("utf-8"), plan


def fix_text(path: str, text: str, max_rounds: int = MAX_ROUNDS) -> dict:
    """Re-check and apply fixes until clean or stuck.

    Returns the final text, the edits applied across all rounds, and whatever
    diagnostics are left.
    """
    applied: list[dict] = []
    rounds = 0
    diags: list[Diagnostic] = []
    seen = {text}
    while True:
        src = Source(path, text)
        try:
            checked = check_program(src, parse(src))
            diags = list(checked.warnings)
            break
        except DiagError as exc:
            diags = list(exc.diagnostics)
        fixable = [d for d in diags if d.fix is not None]
        if not fixable or rounds >= max_rounds:
            break
        new_text, plan = _apply_once(text, fixable)
        if not plan or new_text in seen:
            break
        seen.add(new_text)
        applied.extend(plan)
        text = new_text
        rounds += 1
    return {"schema": SCHEMA, "file": path, "text": text, "applied": applied,
            "rounds": rounds, "remaining": diags}
