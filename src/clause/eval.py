"""Evaluator: pure, total, deterministic (T4, T5)."""

from __future__ import annotations

from typing import Any

from . import ast
from .check import (BrandInfo, Checked, RecordInfo, RuleInfo)
from .types import brand_refs, check_refinements


class VRec:
    __slots__ = ("type", "fields")

    def __init__(self, type_name: str, fields: dict[str, Any]) -> None:
        self.type = type_name
        self.fields = fields

    def __eq__(self, other: object) -> bool:
        return isinstance(other, VRec) and self.type == other.type and self.fields == other.fields


class VEnum:
    __slots__ = ("type", "variant", "fields")

    def __init__(self, type_name: str, variant: str, fields: dict[str, Any]) -> None:
        self.type = type_name
        self.variant = variant
        self.fields = fields

    def __eq__(self, other: object) -> bool:
        return (isinstance(other, VEnum) and self.type == other.type
                and self.variant == other.variant and self.fields == other.fields)


class VNone:
    __slots__ = ()

    def __repr__(self) -> str:
        return "None"

    def __eq__(self, other: object) -> bool:
        return isinstance(other, VNone)


class VSome:
    __slots__ = ("value",)

    def __init__(self, value: Any) -> None:
        self.value = value

    def __eq__(self, other: object) -> bool:
        return isinstance(other, VSome) and self.value == other.value

    def __repr__(self) -> str:
        return f"Some({self.value!r})"


NONE = VNone()


def snake(name: str) -> str:
    out = []
    for i, ch in enumerate(name):
        if ch.isupper() and i and (name[i - 1].islower() or name[i - 1].isdigit()):
            out.append("_")
        out.append(ch.lower())
    return "".join(out)


def display(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (str, int)):
        return str(value)
    if isinstance(value, VEnum):
        return value.variant
    if isinstance(value, VRec):
        return value.type
    return str(value)


class EvalError(Exception):
    """Raised only on an internal invariant break: a checked program cannot hit these."""


class Evaluator:
    def __init__(self, checked: Checked) -> None:
        self.c = checked
        self._consts: dict[str, Any] = {}

    # -- entry --------------------------------------------------------------

    def decide(self, request_value: Any, proof: dict | None = None) -> dict:
        value = self.call_rule("decide", [request_value])
        return verdict(value, proof)

    def call_rule(self, name: str, args: list[Any]) -> Any:
        info: RuleInfo = self.c.rules[name]
        env = {p[0]: v for p, v in zip(info.params, args)}
        return self.eval(info.node.body, env)

    # -- expressions --------------------------------------------------------

    def eval(self, expr: ast.Expr, env: dict[str, Any]) -> Any:
        if isinstance(expr, ast.TextLit):
            return "".join(p if isinstance(p, str) else display(self.eval(p, env))
                           for p in expr.parts)
        if isinstance(expr, ast.IntLit):
            return expr.value
        if isinstance(expr, ast.BoolLit):
            return expr.value
        if isinstance(expr, ast.ListLit):
            return [self.eval(i, env) for i in expr.items]
        if isinstance(expr, ast.NameRef):
            return self.eval_name(expr.name, env)
        if isinstance(expr, ast.FieldAccess):
            obj = self.eval(expr.obj, env)
            if isinstance(obj, (VRec, VEnum)):
                return obj.fields.get(expr.name)
            raise EvalError(f"field access on {obj!r}")
        if isinstance(expr, ast.Ctor):
            return self.eval_ctor(expr, env)
        if isinstance(expr, ast.Call):
            return self.eval_call(expr, env)
        if isinstance(expr, ast.TryBrand):
            info = self.c.decls[expr.name]
            assert isinstance(info, BrandInfo)
            value = self.eval(expr.arg, env)
            return VSome(value) if check_refinements(brand_refs(info.base), value) else NONE
        if isinstance(expr, ast.Unary):
            v = self.eval(expr.operand, env)
            return (not v) if expr.op == "not" else -v
        if isinstance(expr, ast.Binary):
            return self.eval_binary(expr, env)
        if isinstance(expr, ast.If):
            return self.eval(expr.then if self.eval(expr.cond, env) else expr.other, env)
        if isinstance(expr, ast.Block):
            local = dict(env)
            for st in expr.stmts:
                local[st.name] = self.eval(st.expr, local)
            return self.eval(expr.expr, local)
        if isinstance(expr, ast.Match):
            value = self.eval(expr.scrutinee, env)
            for arm in expr.arms:
                binds = self.match(arm.pattern, value)
                if binds is not None:
                    local = dict(env)
                    local.update(binds)
                    return self.eval(arm.body, local)
            raise EvalError("no match arm applies: exhaustiveness should have prevented this")
        if isinstance(expr, ast.Lambda):
            raise EvalError("a lambda cannot escape to a value position")
        raise EvalError(f"cannot evaluate {type(expr).__name__}")

    def eval_name(self, name: str, env: dict[str, Any]) -> Any:
        if name in env:
            return env[name]
        if name in self.c.consts and name not in self._consts:
            self._consts[name] = self.eval(self.c.consts[name].node.expr, {})
        if name in self._consts:
            return self._consts[name]
        if name == "None":
            return NONE
        v = self.c.variants.get(name)
        if v is not None and not v.fields:
            return VEnum(v.enum, name, {})
        raise EvalError(f"unbound name {name}")

    def eval_ctor(self, expr: ast.Ctor, env: dict[str, Any]) -> Any:
        fields = {n: self.eval(v, env) for n, v, _ in expr.inits}
        if expr.name == "Some":
            return VSome(fields["value"])
        info = self.c.decls.get(expr.name)
        if isinstance(info, RecordInfo):
            return VRec(expr.name, fields)
        v = self.c.variants[expr.name]
        return VEnum(v.enum, expr.name, fields)

    def eval_call(self, expr: ast.Call, env: dict[str, Any]) -> Any:
        name = expr.name
        info = self.c.decls.get(name)
        if isinstance(info, BrandInfo):
            return self.eval(expr.args[0], env)  # literal checked at compile time
        if name in self.c.rules:
            return self.call_rule(name, [self.eval(a, env) for a in expr.args])
        args = expr.args
        if name == "len":
            return len(self.eval(args[0], env))
        if name == "contains":
            seq = self.eval(args[0], env)
            needle = self.eval(args[1], env)
            return needle in seq
        if name in ("starts_with", "ends_with"):
            a, b = self.eval(args[0], env), self.eval(args[1], env)
            return a.startswith(b) if name == "starts_with" else a.endswith(b)
        seq = self.eval(args[0], env)
        fn = args[1]
        assert isinstance(fn, ast.Lambda)
        param = fn.params[0]

        def call(item: Any) -> Any:
            local = dict(env)
            local[param] = item
            return self.eval(fn.body, local)

        if name == "all":
            return all(call(i) for i in seq)
        if name == "any":
            return any(call(i) for i in seq)
        if name == "find":
            for i in seq:
                if call(i):
                    return VSome(i)
            return NONE
        if name == "filter":
            return [i for i in seq if call(i)]
        if name == "map":
            return [call(i) for i in seq]
        raise EvalError(f"unknown builtin {name}")

    def eval_binary(self, expr: ast.Binary, env: dict[str, Any]) -> Any:
        op = expr.op
        if op == "and":
            return self.eval(expr.left, env) and self.eval(expr.right, env)
        if op == "or":
            return self.eval(expr.left, env) or self.eval(expr.right, env)
        left = self.eval(expr.left, env)
        right = self.eval(expr.right, env)
        if op == "+":
            return left + right
        if op == "-":
            return left - right
        if op == "==":
            return left == right
        if op == "!=":
            return left != right
        if op == "<":
            return left < right
        if op == "<=":
            return left <= right
        if op == ">":
            return left > right
        if op == ">=":
            return left >= right
        raise EvalError(f"unknown operator {op}")

    # -- patterns -----------------------------------------------------------

    def match(self, pat: ast.Pattern, value: Any) -> dict[str, Any] | None:
        if isinstance(pat, ast.WildPat):
            return {}
        if isinstance(pat, ast.BoolPat):
            return {} if value is pat.value else None
        if isinstance(pat, ast.VarPat):
            v = self.c.variants.get(pat.name)
            if pat.name == "None":
                return {} if isinstance(value, VNone) else None
            if v is not None and not v.fields:
                if isinstance(value, VEnum) and value.variant == pat.name:
                    return {}
                return None
            return {pat.name: value}
        if isinstance(pat, ast.CtorPat):
            if isinstance(value, VEnum) and value.variant == pat.name:
                fields = value.fields
                expected = pat.name
            elif isinstance(value, VSome) and pat.name == "Some":
                fields = {"value": value.value}
                expected = "Some"
            else:
                return None
            out: dict[str, Any] = {}
            for fname, sub, _ in pat.pids:
                bound = self.match(sub, fields[fname])
                if bound is None:
                    return None
                out.update(bound)
            return out
        raise EvalError(f"cannot match pattern {pat!r}")


def reason_json(value: Any) -> dict:
    if isinstance(value, VRec):
        return {
            "clause": value.fields.get("clause"),
            "text": value.fields.get("text"),
            "evidence": value.fields.get("evidence", []),
        }
    return {"text": display(value), "clause": "", "evidence": []}


def verdict(value: Any, proof: dict | None = None) -> dict:
    if not isinstance(value, VEnum) or value.type != "Verdict":
        raise EvalError("`decide` did not return a Verdict")
    name = value.variant
    out: dict
    if name == "Allow":
        out = {"verdict": "allow", "reasons": []}
    elif name == "NeedsApproval":
        out = {"verdict": "needs_approval",
               "reasons": [reason_json(value.fields["reason"])]}
    elif name == "Deny":
        out = {"verdict": "deny",
               "reasons": [reason_json(r) for r in value.fields["reasons"]]}
    else:
        raise EvalError(f"unknown Verdict variant {name}")
    if proof is not None:
        out["proof"] = proof
    return out


EXIT_CODE = {"allow": 0, "needs_approval": 1, "deny": 2}
