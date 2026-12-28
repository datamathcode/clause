"""Canonical printer for clause programs.

Model: every ``print_*`` function takes ``base`` — the indent (in spaces) of the
line on which the expression's first character appears. It returns a string whose
first line carries no leading whitespace (the caller places it) and whose
continuation lines are indented absolutely, assuming the first line sits at
column ``base``. This keeps nested structures aligned no matter how deep they are.

Canonical-form rules (spec §5.1):
- 2-space indent per nesting level.
- Parentheses around every nested operator (precedence is never reconstructed).
- Trailing commas and a trailing ``;`` after a block's last expression are dropped.
- Lists/ctors/calls stay on one line when every part renders to a single line.
"""

from __future__ import annotations

from . import ast


def _pad(n: int) -> str:
    return " " * n


# --- entry ------------------------------------------------------------------


def print_program(program: ast.Program) -> str:
    lines = [f"lang {program.lang}", f"program {program.name}"]
    for decl in program.decls:
        lines.append("")
        lines.extend(print_decl(decl, 0))
    return "\n".join(lines) + "\n"


def print_decl(decl, base: int) -> list[str]:
    if isinstance(decl, ast.TypeDecl):
        return _doc(decl) + [_print_type_decl(decl)]
    if isinstance(decl, ast.RecordDecl):
        return _doc(decl) + _print_record(decl, base)
    if isinstance(decl, ast.EnumDecl):
        return _doc(decl) + _print_enum(decl, base)
    if isinstance(decl, ast.ConstDecl):
        return _doc(decl) + [_print_const(decl, base)]
    if isinstance(decl, ast.RuleDecl):
        return _doc(decl) + _print_rule(decl, base)
    raise ValueError(f"unknown declaration: {type(decl)}")


def _doc(decl) -> list[str]:
    if not getattr(decl, "doc", None):
        return []
    return [f"/// {line}" for line in decl.doc.split("\n")]


# --- declarations -----------------------------------------------------------


def _print_type_decl(decl: ast.TypeDecl) -> str:
    opaque = "opaque " if decl.opaque else ""
    return f"{opaque}type {decl.name} = {_type(decl.base)};"


def _print_record(decl: ast.RecordDecl, base: int) -> list[str]:
    lines = [f"record {decl.name} {{"]
    for i, f in enumerate(decl.fields):
        comma = "," if i < len(decl.fields) - 1 else ""
        lines.append(f"{_pad(base + 2)}{f.name}: {_type(f.type)}{comma}")
    lines.append(f"{_pad(base)}}}")
    return lines


def _print_enum(decl: ast.EnumDecl, base: int) -> list[str]:
    lines = [f"enum {decl.name} {{"]
    for i, v in enumerate(decl.variants):
        comma = "," if i < len(decl.variants) - 1 else ""
        if v.fields:
            lines.append(f"{_pad(base + 2)}{v.name} {{")
            for j, f in enumerate(v.fields):
                fcomma = "," if j < len(v.fields) - 1 else ""
                lines.append(f"{_pad(base + 4)}{f.name}: {_type(f.type)}{fcomma}")
            lines.append(f"{_pad(base + 2)}}}{comma}")
        else:
            lines.append(f"{_pad(base + 2)}{v.name}{comma}")
    lines.append(f"{_pad(base)}}}")
    return lines


def _print_const(decl: ast.ConstDecl, base: int) -> str:
    value = _expr(decl.expr, base)
    return f"const {decl.name}: {_type(decl.type)} = {value};"


def _print_rule(decl: ast.RuleDecl, base: int) -> list[str]:
    export = "export " if decl.exported else ""
    params = ", ".join(f"{p.name}: {_type(p.type)}" for p in decl.params)
    row = f" [{', '.join(decl.effects)}]" if decl.effects else ""
    head = f"{export}rule {decl.name}({params}): {_type(decl.ret)}{row} ="
    body = _expr(decl.body, base + 2)
    body_lines = body.split("\n")
    out = [head, f"{_pad(base + 2)}{body_lines[0]}"]
    out.extend(body_lines[1:])
    out[-1] = out[-1] + ";"
    return out


# --- types ------------------------------------------------------------------


def _type(ref: ast.TypeRef) -> str:
    out = ref.name
    if ref.args:
        out += "<" + ", ".join(_type(a) for a in ref.args) + ">"
    if ref.refine:
        parts = []
        for key, value in ref.refine:
            parts.append(key if value is True else f"{key}: {_lit(value)}")
        out += "(" + ", ".join(parts) + ")"
    return out


def _lit(value) -> str:
    """A refinement value as a clause literal (strings use double quotes)."""
    if isinstance(value, str):
        esc = (value.replace("\\", "\\\\").replace('"', '\\"')
                    .replace("\n", "\\n").replace("\t", "\\t"))
        return '"' + esc + '"'
    return str(value)


# --- expressions ------------------------------------------------------------


def _expr(expr, base: int) -> str:
    if isinstance(expr, ast.Hole):
        return "_"
    if isinstance(expr, ast.TextLit):
        return _text(expr)
    if isinstance(expr, ast.IntLit):
        return str(expr.value)
    if isinstance(expr, ast.BoolLit):
        return "true" if expr.value else "false"
    if isinstance(expr, ast.NameRef):
        return expr.name
    if isinstance(expr, ast.ListLit):
        return _list(expr, base)
    if isinstance(expr, ast.FieldAccess):
        return _expr(expr.obj, base) + "." + expr.name
    if isinstance(expr, ast.Ctor):
        return _ctor(expr, base)
    if isinstance(expr, ast.Call):
        return _call(expr, base)
    if isinstance(expr, ast.TryBrand):
        return f"try {expr.name}({_expr(expr.arg, base)})"
    if isinstance(expr, ast.Unary):
        return _unary(expr, base)
    if isinstance(expr, ast.Binary):
        return _binary(expr, base)
    if isinstance(expr, ast.If):
        return _if(expr, base)
    if isinstance(expr, ast.Block):
        return _block(expr, base)
    if isinstance(expr, ast.Lambda):
        return _lambda(expr, base)
    if isinstance(expr, ast.Match):
        return _match(expr, base)
    raise ValueError(f"unknown expression: {type(expr)}")


def _text(expr: ast.TextLit) -> str:
    parts = []
    for part in expr.parts:
        if isinstance(part, str):
            esc = (part.replace("\\", "\\\\").replace('"', '\\"')
                      .replace("\n", "\\n").replace("\t", "\\t"))
            parts.append(esc)
        else:
            parts.append("{" + _expr(part, 0) + "}")
    return '"' + "".join(parts) + '"'


def _one_line(s: str) -> bool:
    return "\n" not in s


def _list(expr: ast.ListLit, base: int) -> str:
    items = [_expr(i, base + 2) for i in expr.items]
    if not items:
        return "[]"
    if all(_one_line(i) for i in items):
        return "[" + ", ".join(items) + "]"
    lines = ["["]
    for i, item in enumerate(items):
        comma = "," if i < len(items) - 1 else ""
        lines.append(f"{_pad(base + 2)}{item}{comma}")
    lines.append(f"{_pad(base)}]")
    return "\n".join(lines)


def _ctor(expr: ast.Ctor, base: int) -> str:
    if not expr.inits:
        return expr.name
    lines = [f"{expr.name} {{"]
    for i, (name, value, _) in enumerate(expr.inits):
        comma = "," if i < len(expr.inits) - 1 else ""
        lines.append(f"{_pad(base + 2)}{name}: {_expr(value, base + 2)}{comma}")
    lines.append(f"{_pad(base)}}}")
    return "\n".join(lines)


def _call(expr: ast.Call, base: int) -> str:
    args = [_expr(a, base) for a in expr.args]
    if all(_one_line(a) for a in args):
        return f"{expr.name}(" + ", ".join(args) + ")"
    lines = [f"{expr.name}("]
    for i, a in enumerate(args):
        comma = "," if i < len(args) - 1 else ""
        lines.append(f"{_pad(base + 2)}{a}{comma}")
    lines.append(f"{_pad(base)})")
    return "\n".join(lines)


def _unary(expr: ast.Unary, base: int) -> str:
    operand = _expr(expr.operand, base)
    if isinstance(expr.operand, (ast.Binary, ast.Unary, ast.If, ast.Match)):
        operand = f"({operand})"
    return f"{expr.op} {operand}"


def _binary(expr: ast.Binary, base: int) -> str:
    left = _operand(expr.left, base)
    right = _operand(expr.right, base)
    return f"{left} {expr.op} {right}"


def _operand(expr, base: int) -> str:
    s = _expr(expr, base)
    if isinstance(expr, (ast.Binary, ast.Unary, ast.If, ast.Match)):
        return f"({s})"
    return s


def _if(expr: ast.If, base: int) -> str:
    cond = _expr(expr.cond, base)
    then = _expr(expr.then, base + 2)
    other = _expr(expr.other, base + 2)
    if _one_line(cond) and _one_line(then) and _one_line(other):
        return f"if {cond} then {then} else {other}"
    lines = [f"if {cond} then"]
    lines.append(f"{_pad(base + 2)}{then}")
    lines.append(f"{_pad(base)}else")
    lines.append(f"{_pad(base + 2)}{other}")
    return "\n".join(lines)


def _block(expr: ast.Block, base: int) -> str:
    lines = ["{"]
    for stmt in expr.stmts:
        lines.append(_let(stmt, base + 2))
    lines.append(f"{_pad(base + 2)}{_expr(expr.expr, base + 2)}")
    lines.append(f"{_pad(base)}}}")
    return "\n".join(lines)


def _let(stmt: ast.LetStmt, base: int) -> str:
    annot = f": {_type(stmt.type)}" if stmt.type else ""
    return f"{_pad(base)}let {stmt.name}{annot} = {_expr(stmt.expr, base)};"


def _lambda(expr: ast.Lambda, base: int) -> str:
    params = ", ".join(expr.params)
    return f"|{params}| {_expr(expr.body, base)}"


def _match(expr: ast.Match, base: int) -> str:
    scrutinee = _expr(expr.scrutinee, base)
    lines = [f"match {scrutinee} {{"]
    for i, arm in enumerate(expr.arms):
        comma = "," if i < len(expr.arms) - 1 else ""
        pattern = _pattern(arm.pattern, base + 2)
        body = _expr(arm.body, base + 4)
        if _one_line(body):
            lines.append(f"{_pad(base + 2)}{pattern} => {body}{comma}")
        else:
            lines.append(f"{_pad(base + 2)}{pattern} =>")
            body_lines = body.split("\n")
            lines.append(f"{_pad(base + 4)}{body_lines[0]}")
            lines.extend(body_lines[1:])
            if comma:
                lines[-1] = lines[-1] + comma
    lines.append(f"{_pad(base)}}}")
    return "\n".join(lines)


def _pattern(pattern, base: int) -> str:
    if isinstance(pattern, ast.WildPat):
        return "_"
    if isinstance(pattern, ast.VarPat):
        return pattern.name
    if isinstance(pattern, ast.BoolPat):
        return "true" if pattern.value else "false"
    if isinstance(pattern, ast.CtorPat):
        if not pattern.pids:
            return pattern.name
        lines = [f"{pattern.name} {{"]
        for i, (name, pid, _) in enumerate(pattern.pids):
            comma = "," if i < len(pattern.pids) - 1 else ""
            lines.append(f"{_pad(base + 2)}{name}: {_pattern(pid, base + 2)}{comma}")
        lines.append(f"{_pad(base)}}}")
        return "\n".join(lines)
    raise ValueError(f"unknown pattern: {type(pattern)}")
