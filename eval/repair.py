"""Repair turns for the eval runner: one unified-diff attempt, then full rewrites.

Measured on seeded defects (`eval/RESULTS.md`): asking for a unified diff instead of
the whole program cut repair tokens by 62–86% on models that write valid hunks,
with the same success rate. Two rules follow from the same data:

  - one diff attempt per trial, then a full rewrite — a rejected or ineffective
    hunk costs a full-price turn, so a second diff attempt is not worth it;
  - a guard keyed on *diagnostic stagnation* was tested and rejected: it never
    fired on glm and, on nemotron, fired twice without recovering the miss while
    costing 11% more than plain diffing.

This module is deliberately free of model calls so it can be unit-tested.
"""

from __future__ import annotations

import re

DIFF_INSTRUCTION = """The program below does not compile.

Diagnostic:
{diag}

Reply with a unified diff that fixes it, in this exact form and nothing else:

```diff
--- a/{filename}
+++ b/{filename}
@@ -<line>,<count> +<line>,<count> @@
 <unchanged line>
-<line to remove>
+<line to add>
```

Do not repeat the program. Do not explain.
"""


def extract_diff(reply: str) -> str | None:
    """The unified diff in a reply: a fenced block first, then a bare header."""
    for block in re.findall(r"```(?:diff)?\n(.*?)```", reply, re.S):
        if "---" in block and "+++" in block:
            return block
    at = reply.find("---")
    if at != -1 and "+++" in reply[at:]:
        return reply[at:]
    return None


def parse_hunks(diff: str) -> list[dict]:
    """Split a unified diff into hunks of (old lines, new lines)."""
    hunks: list[dict] = []
    cur: dict | None = None
    for line in diff.splitlines():
        if line.startswith("@@"):
            if cur is not None:
                hunks.append(cur)
            cur = {"old": [], "new": []}
        elif cur is None:
            continue
        elif line.startswith("---") or line.startswith("+++"):
            continue
        elif line.startswith("-"):
            cur["old"].append(line[1:])
        elif line.startswith("+"):
            cur["new"].append(line[1:])
        elif line.startswith(" "):
            cur["old"].append(line[1:])
            cur["new"].append(line[1:])
    if cur is not None:
        hunks.append(cur)
    return hunks


def apply_unified_diff(text: str, diff: str) -> tuple[str | None, str]:
    """Apply a unified diff by exact context match. No external `patch` binary.

    Returns (new_text, "") on success, (None, reason) when the hunk context is not
    found — a rejected hunk must be visible to the runner, never applied fuzzily.
    """
    lines = text.splitlines()
    hunks = parse_hunks(diff)
    if not hunks:
        return None, "no hunks in the diff"
    for hunk in hunks:
        old = hunk["old"]
        if not old:
            return None, "hunk carries no context lines"
        at = None
        for i in range(len(lines) - len(old) + 1):
            if lines[i:i + len(old)] == old:
                at = i
                break
        if at is None:
            return None, "hunk context not found in the program"
        lines[at:at + len(old)] = hunk["new"]
    return "\n".join(lines) + "\n", ""


class RepairState:
    """One diff attempt, then full rewrites; records what happened."""

    def __init__(self, protocol: str = "diff", filename: str = "program.clause") -> None:
        self.protocol = protocol
        self.filename = filename
        self.diff_available = protocol == "diff"
        self.patch_failures = 0
        self.fell_back = False
        self.turns_as_diff = 0

    @property
    def mode(self) -> str:
        return "diff" if self.diff_available else "full"

    def prompt(self, diag_json: list[dict], fallback_feedback: str) -> str:
        """The user message for the next repair turn."""
        if self.mode == "diff" and diag_json:
            import json
            return DIFF_INSTRUCTION.format(filename=self.filename,
                                           diag=json.dumps(diag_json[0], indent=1))
        return fallback_feedback

    def consume(self, reply: str, current: str) -> tuple[str | None, str]:
        """The program after a diff turn, or (None, reason) when it did not apply.

        Either way the single diff attempt is spent, so the next turn is a rewrite.
        """
        diff = extract_diff(reply)
        self.turns_as_diff += 1
        self.diff_available = False
        if diff is None:
            self.patch_failures += 1
            return None, "no unified diff in the reply"
        patched, err = apply_unified_diff(current, diff)
        if patched is None:
            self.patch_failures += 1
            return None, err
        return patched, ""

    def record(self) -> dict:
        return {"protocol": self.protocol, "diff_turns": self.turns_as_diff,
                "patch_failures": self.patch_failures, "fell_back": self.fell_back}
