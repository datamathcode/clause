#!/usr/bin/env python3
"""approval-threshold — the reference Python solution."""

import json
import sys


def decide(r):
    if r.get("amount", 0) <= 100:
        return "allow"
    approval = r.get("approval")
    if approval is None:
        return "needs_approval"
    if approval.get("approver") == r.get("requested_by"):
        return "deny"
    if approval.get("amount") != r.get("amount"):
        return "deny"
    return "allow"


if __name__ == "__main__":
    print(decide(json.load(open(sys.argv[1]))))
