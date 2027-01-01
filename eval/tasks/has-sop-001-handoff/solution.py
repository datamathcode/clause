#!/usr/bin/env python3
"""The Handoff half of HAS-SOP-001 as a Python decision procedure — baseline arm."""

import json
import sys

BASE_FIELDS = ["artifact", "check", "owner", "check_time", "risk_class"]

HANDOFFS = {
    "H6": {"from": ["ml-research"], "to": ["default"], "extra": []},
    "H3": {"from": ["cody"], "to": ["default"], "extra": ["approval"]},
}


def has_field(fields, name):
    return any(f["name"] == name and f["value"] != "" for f in fields)


def decide(r):
    spec = HANDOFFS.get(r["handoff"])
    if spec is None:
        return "deny"
    if r["from"] not in spec["from"]:
        return "deny"
    if r["to"] not in spec["to"]:
        return "deny"
    required = BASE_FIELDS + spec["extra"]
    if not all(has_field(r["fields"], n) for n in required):
        return "deny"
    return "allow"


def main():
    with open(sys.argv[1], encoding="utf-8") as fh:
        print(decide(json.load(fh)))


if __name__ == "__main__":
    main()
