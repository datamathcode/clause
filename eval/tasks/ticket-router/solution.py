#!/usr/bin/env python3
"""ticket-router — the reference Python solution."""

import json
import sys

QUEUES = {"billing", "platform", "security"}


def decide(r):
    if r.get("area") not in QUEUES:
        return "deny"
    if r.get("urgent") and r.get("severity", 0) >= 4:
        return "needs_approval"
    return "allow"


if __name__ == "__main__":
    print(decide(json.load(open(sys.argv[1]))))
