#!/usr/bin/env python3
"""The Review half of HAS-SOP-001 as a Python decision procedure — baseline arm."""

import json
import sys

PROTECTED_PATHS = ["AGENTS.md", ".gitea/", "scripts/"]


def decide_review(r):
    if r["author"] == r["reviewer"]:
        return "deny"
    if r["verdict"] != "approve":
        return "deny"
    if r["reviewed_sha"] != r["head_sha"]:
        return "deny"
    if not r["checks_green"]:
        return "deny"
    if any(p == root or p.startswith(root) for p in r["paths"] for root in PROTECTED_PATHS):
        return "needs_approval"
    return "allow"


def main():
    with open(sys.argv[1], encoding="utf-8") as fh:
        print(decide_review(json.load(fh)))


if __name__ == "__main__":
    main()
