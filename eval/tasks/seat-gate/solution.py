#!/usr/bin/env python3
"""seat-gate — the reference Python solution."""

import json
import sys

ALLOWED = {"founder-ceo", "ml-research", "cody"}


def decide(r):
    return "allow" if r.get("seat") in ALLOWED else "deny"


if __name__ == "__main__":
    print(decide(json.load(open(sys.argv[1]))))
