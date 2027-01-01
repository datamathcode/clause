#!/usr/bin/env python3
"""The retention gate as a Python decision procedure — the reference for the baseline arm."""

import json
import sys

TRUSTED_DESTINATIONS = ["dmc-labs", "regulator"]


def consent_needed(policy, consent):
    return policy["requires_consent"] and not consent


def decide(r):
    kind = r.get("kind")

    if kind == "Keep":
        if r["age_days"] > r["policy"]["retention_days"]:
            return "deny"
        if consent_needed(r["policy"], r["consent"]):
            return "needs_approval"
        return "allow"

    if kind == "Export":
        if not r["policy"]["exportable"]:
            return "deny"
        if r["destination"] not in TRUSTED_DESTINATIONS:
            return "needs_approval"
        if consent_needed(r["policy"], r["consent"]):
            return "deny"
        return "allow"

    if kind == "Delete":
        if r["legal_hold"]:
            return "deny"
        if len(r["reason"]) == 0:
            return "deny"
        return "allow"

    return "deny"


def main():
    with open(sys.argv[1]) as fh:
        print(decide(json.load(fh)))


if __name__ == "__main__":
    main()
