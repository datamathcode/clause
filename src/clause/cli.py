"""Command line: `clause check FILE [REQUEST]`, `clause version`."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys

from . import __version__
from .check import check_program
from .decode import decode
from .diag import Diagnostic, DiagError, Source, order, render_text
from .eval import EXIT_CODE, Evaluator
from .parser import parse


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _proof(program, contract_text: str, request_text: str) -> dict:
    """verdict/v1 provenance: what contract, what input, which checker decided it."""
    return {
        "contract": program.name,
        "lang": program.lang,
        "contract_sha256": _sha(contract_text),
        "request_sha256": _sha(request_text),
        "checker": __version__,
    }


def _emit(diags: list[Diagnostic], sources: dict, fmt: str) -> None:
    diags = order(diags)
    if not diags:
        return
    if fmt == "text":
        print(render_text(diags, sources), file=sys.stderr)
    else:
        print(json.dumps([d.to_json() for d in diags], ensure_ascii=False), file=sys.stderr)


def cmd_check(args: argparse.Namespace) -> int:
    try:
        with open(args.file, encoding="utf-8") as fh:
            text = fh.read()
    except OSError as exc:
        print(f"clause: cannot read {args.file}: {exc.strerror}", file=sys.stderr)
        return 3
    src = Source(args.file, text)
    sources = {args.file: src}
    try:
        program = parse(src)
        checked = check_program(src, program)
    except DiagError as exc:
        _emit(exc.diagnostics, sources, args.format)
        return 3

    _emit(checked.warnings, sources, args.format)
    if args.request is None:
        return 0

    try:
        with open(args.request, encoding="utf-8") as fh:
            request_text = fh.read()
        data = json.loads(request_text)
    except OSError as exc:
        print(f"clause: cannot read {args.request}: {exc.strerror}", file=sys.stderr)
        return 3
    except json.JSONDecodeError as exc:
        diag = Diagnostic(id="D1000", text=f"request is not valid JSON: {exc.msg}", path="$")
        _emit([diag], sources, args.format)
        return 3

    try:
        value = decode(checked, data)
        result = Evaluator(checked).decide(value, _proof(program, text, request_text))
    except DiagError as exc:
        _emit(exc.diagnostics, sources, args.format)
        return 3

    print(json.dumps(result, ensure_ascii=False))
    return EXIT_CODE[result["verdict"]]


def cmd_version(_args: argparse.Namespace) -> int:
    print(f"clause {__version__}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="clause", description="a small language for contracts that decide")
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="check a program, and decide a request against it")
    check.add_argument("file")
    check.add_argument("request", nargs="?")
    check.add_argument("--format", choices=["json", "text"], default="json")
    check.set_defaults(func=cmd_check)

    version = sub.add_parser("version", help="print the version")
    version.set_defaults(func=cmd_version)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
