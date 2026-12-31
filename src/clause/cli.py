"""Command line: `clause check FILE [REQUEST]`, `clause fmt`, `clause diff`, `clause version`."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys

from . import __version__
from .check import check_program
from .decode import decode
from .diag import Diagnostic, DiagError, Source, cap, sorted_diags, render_text
from .eval import EXIT_CODE, Evaluator
from .parser import SUPPORTED_LANG, parse
from .printer import print_program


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


DIAGS_SCHEMA = "diags/v1"


def _emit(diags: list[Diagnostic], sources: dict, fmt: str) -> None:
    kept, total, truncated = cap(diags)
    if not kept:
        return
    if fmt == "text":
        out = render_text(kept, sources)
        if truncated:
            out += f"\n{total - len(kept)} more diagnostic(s) not shown"
        print(out, file=sys.stderr)
    else:
        print(json.dumps({
            "schema": DIAGS_SCHEMA,
            "total": total,
            "truncated": truncated,
            "diagnostics": [d.to_json() for d in kept],
        }, ensure_ascii=False), file=sys.stderr)


def cmd_check(args: argparse.Namespace) -> int:
    try:
        with open(args.file, encoding="utf-8") as fh:
            text = fh.read()
    except OSError as exc:
        print(f"clause: cannot read {args.file}: {exc.strerror}", file=sys.stderr)
        return 3
    if args.fix:
        from .fix import fix_text

        planned = fix_text(args.file, text)
        if args.dry_run:
            print(json.dumps({
                "schema": "fix/v1",
                "file": args.file,
                "applied": planned["applied"],
                "rounds": planned["rounds"],
                "remaining": [d.to_json() for d in sorted_diags(planned["remaining"])],
            }, ensure_ascii=False))
            return 3 if any(d.severity == "error" for d in planned["remaining"]) else 0
        if planned["text"] != text:
            try:
                with open(args.file, "w", encoding="utf-8") as fh:
                    fh.write(planned["text"])
            except OSError as exc:
                print(f"clause: cannot write {args.file}: {exc.strerror}", file=sys.stderr)
                return 3
            text = planned["text"]
    src = Source(args.file, text)
    sources = {args.file: src}
    try:
        program = parse(src)
        checked = check_program(src, program)
    except DiagError as exc:
        _emit(exc.diagnostics, sources, args.format)
        return 3

    _emit(checked.warnings, sources, args.format)
    if checked.holes and args.request is not None:
        first = checked.holes[0]
        _emit([Diagnostic(id="E3012",
                          text=f"cannot evaluate: {len(checked.holes)} hole(s) remain; "
                               "run `clause holes FILE`",
                          span=first.span)], sources, args.format)
        return 3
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


def cmd_fmt(args: argparse.Namespace) -> int:
    """Format a clause program in canonical form."""
    try:
        with open(args.file, encoding="utf-8") as fh:
            text = fh.read()
    except OSError as exc:
        print(f"clause: cannot read {args.file}: {exc.strerror}", file=sys.stderr)
        return 3
    
    src = Source(args.file, text)
    try:
        program = parse(src)
    except DiagError as exc:
        _emit(exc.diagnostics, {args.file: src}, args.format)
        return 3
    
    canonical = print_program(program)
    
    if args.check:
        if text == canonical:
            return 0
        else:
            print(f"{args.file}: not in canonical form", file=sys.stderr)
            return 1
    
    if args.in_place:
        with open(args.file, "w", encoding="utf-8") as fh:
            fh.write(canonical)
    else:
        print(canonical, end="")
    
    return 0


def cmd_diff(args: argparse.Namespace) -> int:
    """Compare two clause programs and report semantic differences."""
    try:
        with open(args.file1, encoding="utf-8") as fh:
            text1 = fh.read()
    except OSError as exc:
        print(f"clause: cannot read {args.file1}: {exc.strerror}", file=sys.stderr)
        return 3
    
    try:
        with open(args.file2, encoding="utf-8") as fh:
            text2 = fh.read()
    except OSError as exc:
        print(f"clause: cannot read {args.file2}: {exc.strerror}", file=sys.stderr)
        return 3
    
    src1 = Source(args.file1, text1)
    src2 = Source(args.file2, text2)
    
    try:
        prog1 = parse(src1)
        prog2 = parse(src2)
    except DiagError as exc:
        sources = {args.file1: src1, args.file2: src2}
        _emit(exc.diagnostics, sources, args.format)
        return 3
    
    # Compare declarations
    decls1 = {d.name: d for d in prog1.decls}
    decls2 = {d.name: d for d in prog2.decls}
    
    added = set(decls2.keys()) - set(decls1.keys())
    removed = set(decls1.keys()) - set(decls2.keys())
    common = set(decls1.keys()) & set(decls2.keys())
    
    changed = []
    for name in sorted(common):
        d1 = decls1[name]
        d2 = decls2[name]
        # Compare by printing (canonical form comparison)
        if print_decl(d1) != print_decl(d2):
            changed.append(name)
    
    if not added and not removed and not changed:
        print("No semantic differences")
        return 0
    
    if added:
        print(f"Added: {', '.join(sorted(added))}")
    if removed:
        print(f"Removed: {', '.join(sorted(removed))}")
    if changed:
        print(f"Changed: {', '.join(changed)}")
    
    return 1


def print_decl(decl) -> list[str]:
    """Helper to print a declaration for comparison."""
    from .printer import print_decl as print_decl_func
    return print_decl_func(decl, 0)


def cmd_reference(args: argparse.Namespace) -> int:
    """Emit the language reference as data (or a compact text summary)."""
    from .reference import reference

    doc = reference()
    if args.json:
        print(json.dumps(doc, ensure_ascii=False, indent=1))
        return 0
    print(f"clause {doc['checker']} — lang {doc['lang']}")
    print(f"entry: {doc['entry']}")
    print(f"refinements: {', '.join(doc['refinements'])}")
    print("builtins:")
    for b in doc["builtins"]:
        print(f"  {b['signature']}")
    print(f"errors: {len(doc['errors'])} codes; use `clause errors --json`")
    print()
    print(doc["prelude"], end="")
    return 0


def cmd_errors(args: argparse.Namespace) -> int:
    """List the diagnostic codes (or emit the errors/v1 registry)."""
    from .reference import errors

    doc = errors()
    if args.json:
        print(json.dumps(doc, ensure_ascii=False, indent=1))
        return 0
    for e in doc["errors"]:
        fix = "  [fixable]" if e["fix"] else ""
        print(f"{e['id']}  {e['kind']:<8s} {e['text']}{fix}")
    return 0


def cmd_holes(args: argparse.Namespace) -> int:
    """List the typed holes of a program and the type each one must have."""
    try:
        with open(args.file, encoding="utf-8") as fh:
            text = fh.read()
    except OSError as exc:
        print(f"clause: cannot read {args.file}: {exc.strerror}", file=sys.stderr)
        return 3
    src = Source(args.file, text)
    try:
        program = parse(src)
        checked = check_program(src, program)
    except DiagError as exc:
        _emit(exc.diagnostics, {args.file: src}, "json")
        return 3
    holes = checked.holes
    if args.json:
        print(json.dumps({
            "schema": "holes/v1",
            "file": args.file,
            "lang": program.lang,
            "holes": [{"id": f"h{i}", "goal": h.goal, "span": h.span.to_json()}
                      for i, h in enumerate(holes, 1)],
        }, ensure_ascii=False))
        return 0
    if not holes:
        print("no holes")
        return 0
    for i, h in enumerate(holes, 1):
        print(f"h{i}  {h.goal}  {h.span.line}:{h.span.col}")
    return 0


def cmd_fill(args: argparse.Namespace) -> int:
    """Replace one hole with an expression, re-check, and write the file."""
    try:
        with open(args.file, encoding="utf-8") as fh:
            text = fh.read()
    except OSError as exc:
        print(f"clause: cannot read {args.file}: {exc.strerror}", file=sys.stderr)
        return 3
    src = Source(args.file, text)
    try:
        program = parse(src)
        checked = check_program(src, program)
    except DiagError as exc:
        _emit(exc.diagnostics, {args.file: src}, args.format)
        return 3
    holes = checked.holes
    index = None
    if args.hole.startswith("h") and args.hole[1:].isdigit():
        n = int(args.hole[1:])
        if 1 <= n <= len(holes):
            index = n - 1
    if index is None:
        print(f"clause: no hole `{args.hole}` in {args.file}", file=sys.stderr)
        return 3
    span = holes[index].span
    raw = text.encode("utf-8")
    new_text = (raw[:span.start] + args.expr.encode("utf-8") + raw[span.end:]).decode("utf-8")
    src2 = Source(args.file, new_text)
    try:
        check_program(src2, parse(src2))
    except DiagError as exc:
        _emit(exc.diagnostics, {args.file: src2}, args.format)
        return 3
    try:
        with open(args.file, "w", encoding="utf-8") as fh:
            fh.write(new_text)
    except OSError as exc:
        print(f"clause: cannot write {args.file}: {exc.strerror}", file=sys.stderr)
        return 3
    return 0


def cmd_migrate(args: argparse.Namespace) -> int:
    """Rewrite a program's `lang` header to another supported grammar version."""
    try:
        with open(args.file, encoding="utf-8") as fh:
            text = fh.read()
    except OSError as exc:
        print(f"clause: cannot read {args.file}: {exc.strerror}", file=sys.stderr)
        return 3
    src = Source(args.file, text)
    try:
        program = parse(src)
    except DiagError as exc:
        _emit(exc.diagnostics, {args.file: src}, "json")
        return 3
    target = args.to
    if target not in SUPPORTED_LANG:
        print(f"clause: lang {target} is not supported; this compiler implements "
              f"{', '.join(str(v) for v in sorted(SUPPORTED_LANG))}", file=sys.stderr)
        return 3
    if program.lang == target:
        return 0
    new_text = re.sub(r"^(\s*lang\s+)\d+", rf"\g<1>{target}", text, count=1, flags=re.M)
    from .fix import fix_text

    new_text = fix_text(args.file, new_text)["text"]
    src2 = Source(args.file, new_text)
    try:
        check_program(src2, parse(src2))
    except DiagError as exc:
        _emit(exc.diagnostics, {args.file: src2}, "json")
        return 3
    try:
        with open(args.file, "w", encoding="utf-8") as fh:
            fh.write(new_text)
    except OSError as exc:
        print(f"clause: cannot write {args.file}: {exc.strerror}", file=sys.stderr)
        return 3
    return 0


def cmd_mcp(_args: argparse.Namespace) -> int:
    """Run the MCP stdio server (`clause-mcp` is the same thing)."""
    from .mcp import serve

    return serve(sys.stdin, sys.stdout)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="clause", description="a small language for contracts that decide")
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="check a program, and decide a request against it")
    check.add_argument("file")
    check.add_argument("request", nargs="?")
    check.add_argument("--format", choices=["json", "text"], default="json")
    check.add_argument("--fix", action="store_true",
                       help="apply the machine fixes a diagnostic carries, in place")
    check.add_argument("--dry-run", action="store_true",
                       help="with --fix: print the fix/v1 plan without writing")
    check.set_defaults(func=cmd_check)

    version = sub.add_parser("version", help="print the version")
    version.set_defaults(func=cmd_version)

    ref = sub.add_parser("reference", help="print the language reference")
    ref.add_argument("--json", action="store_true", help="emit reference/v1 JSON")
    ref.set_defaults(func=cmd_reference)

    errs = sub.add_parser("errors", help="list the diagnostic codes")
    errs.add_argument("--json", action="store_true", help="emit errors/v1 JSON")
    errs.set_defaults(func=cmd_errors)

    holes = sub.add_parser("holes", help="list typed holes and the type each must have")
    holes.add_argument("file")
    holes.add_argument("--json", action="store_true", help="emit holes/v1 JSON")
    holes.set_defaults(func=cmd_holes)

    fill = sub.add_parser("fill", help="replace a hole with an expression and re-check")
    fill.add_argument("file")
    fill.add_argument("hole", help="hole id, e.g. h1")
    fill.add_argument("expr", help="the expression to put in the hole")
    fill.add_argument("--format", choices=["json", "text"], default="json")
    fill.set_defaults(func=cmd_fill)

    mig = sub.add_parser("migrate", help="rewrite a program's `lang` header")
    mig.add_argument("file")
    mig.add_argument("--to", type=int, default=2, help="target lang version (default 2)")
    mig.set_defaults(func=cmd_migrate)

    mcp = sub.add_parser("mcp", help="run the MCP stdio server")
    mcp.set_defaults(func=cmd_mcp)
    
    fmt = sub.add_parser("fmt", help="format a program in canonical form")
    fmt.add_argument("file")
    fmt.add_argument("--check", action="store_true", help="exit 1 if not canonical")
    fmt.add_argument("--in-place", action="store_true", help="write back to file")
    fmt.add_argument("--format", choices=["json", "text"], default="json")
    fmt.set_defaults(func=cmd_fmt)
    
    diff = sub.add_parser("diff", help="compare two programs")
    diff.add_argument("file1")
    diff.add_argument("file2")
    diff.add_argument("--format", choices=["json", "text"], default="json")
    diff.set_defaults(func=cmd_diff)
    
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
