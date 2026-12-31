"""The language, emitted as data: `clause reference --json` and `clause errors --json`.

An agent that can enumerate the language does not need the prose reference in its
prompt. This module is the compiler's own table: the diagnostic vocabulary, the
builtin signatures, the refinement catalogue, the entry-point shape and the prelude
source. `tests/test_reference.py` keeps it in step with the codes and builtins the
checker actually uses, so it cannot drift silently.
"""

from __future__ import annotations

from . import __version__
from .check import PRELUDE
from .parser import SUPPORTED_LANG

REFERENCE_SCHEMA = "reference/v1"
ERRORS_SCHEMA = "errors/v1"

LANG = max(SUPPORTED_LANG)

ENTRY = "export rule decide(r: <RequestType>): Verdict"

EXIT_CODES = {"0": "allow", "1": "needs_approval", "2": "deny", "3": "diagnostics"}

REFINEMENTS = ["pat", "min", "max", "nonempty"]

EFFECTS = ["approval"]

BUILTINS = [
    {"name": "len", "signature": "len(xs: List<T> | Text) -> Int"},
    {"name": "contains", "signature": "contains(xs: List<T>, x: T) -> Bool"},
    {"name": "all", "signature": "all(xs: List<T>, |x| Bool) -> Bool"},
    {"name": "any", "signature": "any(xs: List<T>, |x| Bool) -> Bool"},
    {"name": "find", "signature": "find(xs: List<T>, |x| Bool) -> Option<T>"},
    {"name": "filter", "signature": "filter(xs: List<T>, |x| Bool) -> List<T>"},
    {"name": "map", "signature": "map(xs: List<T>, |x| U) -> List<U>"},
    {"name": "starts_with", "signature": "starts_with(text: Text, prefix: Text) -> Bool"},
    {"name": "ends_with", "signature": "ends_with(text: Text, suffix: Text) -> Bool"},
]

# `fix` is true for the codes whose diagnostic carries a byte-span fix.
ERRORS = [
    {"id": "E1001", "kind": "syntax", "text": "unexpected token", "fix": False},
    {"id": "E1002", "kind": "syntax", "text": "unsupported `lang` version", "fix": False},
    {"id": "E1003", "kind": "syntax", "text": "bad literal", "fix": False},
    {"id": "E1004", "kind": "syntax", "text": "chained comparison", "fix": False},
    {"id": "E1005", "kind": "syntax", "text": "an effect row needs `lang 2`", "fix": False},
    {"id": "E2001", "kind": "name", "text": "unknown name", "fix": True},
    {"id": "E2002", "kind": "name", "text": "duplicate declaration", "fix": False},
    {"id": "E2003", "kind": "name", "text": "unknown type", "fix": True},
    {"id": "E2004", "kind": "name", "text": "duplicate field", "fix": False},
    {"id": "E2005", "kind": "name", "text": "missing field", "fix": False},
    {"id": "E2006", "kind": "name", "text": "reserved name", "fix": False},
    {"id": "E2007", "kind": "name", "text": "unknown variant", "fix": True},
    {"id": "E2008", "kind": "name", "text": "bad identifier name", "fix": False},
    {"id": "E2041", "kind": "name", "text": "unknown field", "fix": True},
    {"id": "E3001", "kind": "type", "text": "mismatch", "fix": False},
    {"id": "E3002", "kind": "type", "text": "arity", "fix": False},
    {"id": "E3004", "kind": "type", "text": "empty list needs an expected type", "fix": False},
    {"id": "E3005", "kind": "type", "text": "refinement rejected", "fix": False},
    {"id": "E3006", "kind": "type", "text": "brand constructor needs a literal", "fix": True},
    {"id": "E3007", "kind": "type", "text": "empty where `nonempty` required", "fix": False},
    {"id": "E3008", "kind": "type", "text": "bad `decide` signature", "fix": False},
    {"id": "E3009", "kind": "type", "text": "field access on a non-record", "fix": False},
    {"id": "E3010", "kind": "type", "text": "`try` on a non-brand", "fix": False},
    {"id": "E3011", "kind": "type", "text": "a hole needs an expected type", "fix": False},
    {"id": "E3012", "kind": "type", "text": "cannot evaluate a program that still has holes", "fix": False},
    {"id": "E3013", "kind": "type", "text": "an effect is required and not declared", "fix": True},
    {"id": "E3014", "kind": "type", "text": "unknown effect", "fix": False},
    {"id": "E4001", "kind": "match", "text": "non-exhaustive match", "fix": False},
    {"id": "E4002", "kind": "match", "text": "match on a type that cannot be matched", "fix": False},
    {"id": "W4002", "kind": "warning", "text": "unreachable arm", "fix": False},
    {"id": "W2001", "kind": "warning", "text": "unused binding", "fix": False},
    {"id": "E5001", "kind": "cycle", "text": "type cycle", "fix": False},
    {"id": "E5002", "kind": "cycle", "text": "rule recursion", "fix": False},
    {"id": "D1000", "kind": "decode", "text": "malformed JSON", "fix": False},
    {"id": "D1001", "kind": "decode", "text": "missing field", "fix": False},
    {"id": "D1002", "kind": "decode", "text": "wrong JSON type", "fix": False},
    {"id": "D1003", "kind": "decode", "text": "unknown field", "fix": False},
    {"id": "D1004", "kind": "decode", "text": "refinement rejected", "fix": False},
    {"id": "D1005", "kind": "decode", "text": "unknown variant", "fix": False},
    {"id": "D1006", "kind": "decode", "text": "type is not decodable", "fix": False},
]


def errors() -> dict:
    """The error registry, as `clause errors --json` prints it."""
    return {
        "schema": ERRORS_SCHEMA,
        "lang": LANG,
        "checker": __version__,
        "errors": ERRORS,
    }


def reference() -> dict:
    """The whole language reference, as `clause reference --json` prints it."""
    return {
        "schema": REFERENCE_SCHEMA,
        "lang": LANG,
        "checker": __version__,
        "entry": ENTRY,
        "exit_codes": EXIT_CODES,
        "langs": sorted(SUPPORTED_LANG),
        "refinements": REFINEMENTS,
        "effects": EFFECTS,
        "builtins": BUILTINS,
        "prelude": PRELUDE,
        "errors": ERRORS,
    }
