#!/usr/bin/env python3
"""HAS-SOP-001 as a Python decision procedure — the reference for the baseline arm."""

import json
import sys

HANDOFF_BASE_FIELDS = ["artifact", "check", "owner", "check_time", "risk_class"]
HANDOFFS = {
    "H6": {"from": ["ml-research"], "to": ["default"], "extra": []},
    "H3": {"from": ["cody"], "to": ["default"], "extra": ["approval"]},
}
RISK_CLASSES = {
    "question": {"requires_approval": False, "approver": None},
    "read_only": {"requires_approval": False, "approver": None},
    "change": {"requires_approval": True, "approver": "founder-ceo"},
}
PROTECTED_PATHS = ["AGENTS.md", ".gitea/", "scripts/"]


def decide(r):
    kind = r.get("kind")
    if kind == "Handoff":
        spec = HANDOFFS.get(r["handoff"])
        if spec is None:
            return "deny"
        if r["from"] not in spec["from"]:
            return "deny"
        if r["to"] not in spec["to"]:
            return "deny"
        given = {f["name"]: f["value"] for f in r["fields"]}
        for name in HANDOFF_BASE_FIELDS + spec["extra"]:
            if not given.get(name):
                return "deny"
        return "allow"
    if kind == "Change":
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
    if kind == "Review":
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
    return "deny"


def main():
    with open(sys.argv[1], encoding="utf-8") as fh:
        request = json.load(fh)
    print(decide(request))


if __name__ == "__main__":
    main()
