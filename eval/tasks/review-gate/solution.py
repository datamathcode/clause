#!/usr/bin/env python3
"""review-gate — the reference Python solution."""

import json
import sys

PROTECTED = ["AGENTS.md", "scripts/", ".gitea/"]


def is_protected(path):
    return any(path == root or path.startswith(root) for root in PROTECTED)


def decide(r):
    if r.get("author") == r.get("reviewer"):
        return "deny"
    if not r.get("approved"):
        return "deny"
    if any(is_protected(p) for p in r.get("paths") or []):
        return "needs_approval"
    return "allow"


if __name__ == "__main__":
    print(decide(json.load(open(sys.argv[1]))))
