import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from clause.check import check_program  # noqa: E402
from clause.diag import DiagError, Source  # noqa: E402
from clause.parser import parse  # noqa: E402

EXAMPLES = os.path.join(ROOT, "examples")


def check_text(text: str, path: str = "t.clause"):
    src = Source(path, text)
    program = parse(src)
    return check_program(src, program), src


def diags_of(text: str):
    try:
        check_text(text)
    except DiagError as exc:
        return exc.diagnostics
    return []


def ids_of(text: str):
    return [d.id for d in diags_of(text)]


def base(body: str = "", extra: str = "") -> str:
    """A minimal valid program; `extra` is inserted before `decide`."""
    return (
        "lang 1\n"
        "program t\n\n"
        "enum Req { One, Two }\n\n"
        f"{extra}\n\n"
        "export rule decide(r: Req): Verdict =\n"
        f"  {body or 'match r { One => Allow, Two => Allow }'};\n"
    )


def load_example(name: str) -> str:
    with open(os.path.join(EXAMPLES, name), encoding="utf-8") as fh:
        return fh.read()
