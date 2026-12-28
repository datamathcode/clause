#!/usr/bin/env python3
"""deploy-window — the reference Python solution."""

import json
import sys


def decide(r):
    if not r.get("weekday"):
        return "deny"
    if not (9 <= r.get("hour", -1) < 17):
        return "deny"
    if not r.get("rollback_ready"):
        return "deny"
    return "allow"


if __name__ == "__main__":
    print(decide(json.load(open(sys.argv[1]))))
