#!/usr/bin/env python3
"""The Change half of HAS-SOP-001 as a Python decision procedure — baseline arm."""

import json
import sys

RISK_CLASSES = {
    "question": {"requires_approval": False, "approver": None},
    "read_only": {"requires_approval": False, "approver": None},
    "change": {"requires_approval": True, "approver": "founder-ceo"},
}


def decide_change(r):
    cls = RISK_CLASSES.get(r["risk_class"])
    if cls is None:
        return "deny"
    if not cls["requires_approval"]:
        return "allow"
    approval = r.get("approval")
    if approval is None:
        return "needs_approval"
    if approval["approver"] != cls["approver"]:
        return "deny"
    if approval["approver"] == r["requested_by"]:
        return "deny"
    if approval["action"] != r["action"] or approval["target"] != r["target"]:
        return "deny"
    return "allow"


def main():
    with open(sys.argv[1], encoding="utf-8") as fh:
        print(decide_change(json.load(fh)))


if __name__ == "__main__":
    main()
