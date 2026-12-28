#!/usr/bin/env python3
"""spend-limit — the reference Python solution."""

import json
import sys


def decide(r):
    return "allow" if 0 <= r.get("amount", -1) <= 500 else "deny"


if __name__ == "__main__":
    print(decide(json.load(open(sys.argv[1]))))
