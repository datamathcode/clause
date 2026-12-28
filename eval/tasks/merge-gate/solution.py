#!/usr/bin/env python3
"""merge-gate — the reference Python solution."""

import json
import sys


def decide(r):
    return "allow" if r.get("checks_green") and r.get("approvals", 0) >= 1 else "deny"


if __name__ == "__main__":
    print(decide(json.load(open(sys.argv[1]))))
