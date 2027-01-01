#!/usr/bin/env python3
"""The release gate as a Python decision procedure — the reference for the baseline arm."""

import json
import sys

SEATS = ["founder-ceo", "ml-research", "cody", "default", "lemma"]
REVIEWERS = ["Blancbot", "naranjobot", "DMCBots"]
REQUIRED_CHECKS = ["test-3.11", "test-3.12", "test-3.13", "fmt-check"]


def newer(a, b):
    return (a["major"], a["minor"], a["patch"]) > (b["major"], b["minor"], b["patch"])


def check_green(checks, name):
    for c in checks:
        if c["name"] == name:
            return c["green"]
    return False


def decide(r):
    if r.get("requested_by") not in SEATS:
        return "deny"

    kind = r.get("kind")

    if kind == "Release":
        if not newer(r["version"], r["last_released"]):
            return "deny"
        if not r["changelog_section"]:
            return "deny"
        if not all(check_green(r["checks"], n) for n in REQUIRED_CHECKS):
            return "deny"
        if not all(a in REVIEWERS for a in r["approvals"]):
            return "deny"
        needed = 2 if r["touches_github_dir"] else 1
        if len(r["approvals"]) < needed:
            return "needs_approval"
        if not r["window_open"]:
            return "needs_approval"
        return "allow"

    if kind == "Publish":
        if any(r["version"] == v for v in r["on_registry"]):
            return "deny"
        if not r["release_merged"]:
            return "needs_approval"
        if not r["environment_approved"]:
            return "needs_approval"
        return "allow"

    if kind == "Rollback":
        if len(r["reason"]) == 0:
            return "deny"
        if not r["merged"]:
            return "deny"
        return "allow"

    return "deny"


def main():
    path = sys.argv[1]
    with open(path) as fh:
        request = json.load(fh)
    print(decide(request))


if __name__ == "__main__":
    main()
