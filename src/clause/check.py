"""The checker: names, types, exhaustiveness, brands, `decide`, acyclicity.

Type-level rules implemented here: T1 (nominal), T2 (no conversion except
refinement forgetting and interpolation), T3 (brands), T4 (total, acyclic),
T6 (local, explicit), T7 (no shadowing), T8 (closed refinement catalogue),
T9 (nonempty reasons).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from . import ast
from .diag import Diagnostic, DiagError, Span
from .types import (BOOL, INT, TEXT, ListT, Named, OptionT, Prim, Refined,
                    assignable, brand_refs, check_refinements, describe_refinement,
                    refinement_applies, show, strip_refined)

PRELUDE = """lang 1
program prelude

record Reason {
  clause: Text(pat: "^[a-z][a-z0-9-]*$"),
  text: Text,
  evidence: List<Text>,
}

enum Verdict {
  Allow,
  NeedsApproval { reason: Reason },
  Deny { reasons: List<Reason>(nonempty) },
}
"""


# lang 2: the closed set of effects a rule may declare. `approval` is the right
# to return NeedsApproval — a capability, never an operation.
KNOWN_EFFECTS = {"approval"}

# §5.1: identifiers are ASCII; values, functions and fields are lower_snake and
# types and constructors are UpperCamel. A leading `_` may mark an unused value.
LOWER_SNAKE = re.compile(r"^_?[a-z][a-z0-9_]*$")
UPPER_CAMEL = re.compile(r"^[A-Z][A-Za-z0-9]*$")


class _ErrType:
    def __repr__(self) -> str:
        return "<error>"


ERR = _ErrType()


@dataclass
class VariantInfo:
    name: str
    enum: str
    fields: list[tuple[str, Any, Span]]
    span: Span


@dataclass
class RecordInfo:
    name: str
    fields: list[tuple[str, Any, Span]]
    span: Span


@dataclass
class EnumInfo:
    name: str
    variants: list[VariantInfo]
    span: Span


@dataclass
class BrandInfo:
    name: str
    base: Any       # with refinements
    bare: Any       # without refinements
    span: Span


@dataclass
class RuleInfo:
    name: str
    params: list[tuple[str, Any, Span]]
    ret: Any
    node: ast.RuleDecl
    exported: bool = False
    effects: frozenset[str] = frozenset()


@dataclass
class ConstInfo:
    name: str
    type: Any
    node: ast.ConstDecl


@dataclass
class Binding:
    name: str
    type: Any
    span: Span
    used: bool = False
    warn_unused: bool = True


class Scope:
    def __init__(self, parent: "Scope | None" = None) -> None:
        self.vars: dict[str, Binding] = {}
        self.parent = parent

    def lookup(self, name: str) -> Binding | None:
        s: Scope | None = self
        while s is not None:
            if name in s.vars:
                return s.vars[name]
            s = s.parent
        return None


@dataclass
class HoleInfo:
    """One `_` in expression position: what type it has to be."""

    goal: str
    span: Span


@dataclass
class Checked:
    program: ast.Program
    decls: dict[str, Any]
    variants: dict[str, VariantInfo]
    rules: dict[str, RuleInfo]
    consts: dict[str, ConstInfo]
    entry_param: Any
    warnings: list[Diagnostic] = field(default_factory=list)
    holes: list[HoleInfo] = field(default_factory=list)


def _distance(a: str, b: str) -> int:
    """Levenshtein distance — bounded use only, so the simple form is fine."""
    if a == b:
        return 0
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def _nearest(name: str, candidates: list[str]) -> str | None:
    """The one name this is a typo of, or none.

    R3: a fix is emitted only when the repair is unambiguous, so this accepts a
    candidate only if it is within two edits *and* strictly closer than every
    other candidate. A similarity ratio was tried first and was length-biased:
    `action` scored 0.67 against `action_taken`, which is a different field, not
    a typo. Edit distance keeps `nmae`→`name` working while refusing those.
    """
    best, best_d, second_d = None, 99, 99
    for cand in sorted(set(candidates)):
        if cand == name:
            continue
        d = _distance(name, cand)
        if d < best_d:
            best, second_d, best_d = cand, best_d, d
        elif d < second_d:
            second_d = d
    if best is not None and best_d <= 2 and second_d > best_d:
        return best
    return None


class Checker:
    def __init__(self, src) -> None:
        self.src = src
        self.text = src.text
        self.diags: list[Diagnostic] = []
        self.warnings: list[Diagnostic] = []
        self.holes: list[HoleInfo] = []
        self.current_effects: frozenset[str] = frozenset()
        self.current_rule = None

    def _lang(self) -> int:
        return getattr(getattr(self, "program", None), "lang", 1)

    # -- diagnostics --------------------------------------------------------

    def error(self, code: str, text: str, span: Span | None = None, **kw) -> None:
        self.diags.append(Diagnostic(id=code, text=text, span=span, **kw))

    def warn(self, code: str, text: str, span: Span | None = None, **kw) -> None:
        self.warnings.append(Diagnostic(id=code, text=text, span=span, severity="warning", **kw))

    def _fix(self, span: Span, text: str) -> dict:
        return {"start_byte": span.start, "end_byte": span.end, "text": text}

    def _name_span(self, name: str, span: Span) -> Span:
        """The leading identifier's own span when the node span also covers arguments."""
        return self.src.span(span.cs, span.cs + len(name))

    def _approval_fix(self) -> dict | None:
        """` [approval]` appended to the current rule's return type."""
        rule = getattr(self, "current_rule", None)
        if rule is None:
            return None
        span = rule.ret.span
        return {"start_byte": span.start, "end_byte": span.end,
                "text": self.src.text[span.cs:span.ce] + " [approval]"}

    def check_name(self, name: str, span: Span, *, upper_camel: bool) -> None:
        """E2008: an identifier must follow §5.1's naming rule."""
        if name == "_" or (UPPER_CAMEL if upper_camel else LOWER_SNAKE).match(name):
            return
        style = "UpperCamel" if upper_camel else "lower_snake"
        self.error("E2008", f"`{name}` is not {style}", span,
                   found={"name": name}, expected={"naming": style})

    # -- entry --------------------------------------------------------------

    def run(self, program: ast.Program) -> Checked:
        self.program = program
        self.check_name(program.name, program.name_span or program.span, upper_camel=False)
        self.decls: dict[str, Any] = {}
        self.variants: dict[str, VariantInfo] = {}
        self.rules: dict[str, RuleInfo] = {}
        self.consts: dict[str, ConstInfo] = {}
        self.aliases: dict[str, ast.TypeDecl] = {}
        self.visible_consts: set[str] = set()
        self.all_bindings: list[Binding] = []
        self._alias_stack: list[str] = []
        self.holes = []
        self.current_effects = frozenset()

        self.load_prelude()
        self.register(program.decls)
        self.resolve_all(program.decls)
        self.check_cycles(program.decls)
        self.check_entry(program.decls)
        if self.diags:
            raise DiagError(self.diags)

        self.check_consts(program.decls)
        self.check_rules(program.decls)
        self.check_rule_cycles()

        if self.diags:
            raise DiagError(self.diags)
        entry = self.rules.get("decide")
        if entry is None or not entry.params:
            raise DiagError([Diagnostic(id="E3008", text="a program must export `rule decide(req: T): Verdict`")])
        return Checked(
            program=program,
            decls=self.decls,
            variants=self.variants,
            rules=self.rules,
            consts=self.consts,
            entry_param=entry.params[0][1],
            warnings=self.warnings,
            holes=sorted(self.holes, key=lambda h: h.span.start),
        )

    # -- prelude ------------------------------------------------------------

    def load_prelude(self) -> None:
        from .diag import Source  # local: avoids a cycle at import time
        from .parser import parse

        src = Source("prelude", PRELUDE)
        prog = parse(src)
        sub = Checker(src)
        sub.decls = {}
        sub.variants = {}
        sub.rules = {}
        sub.consts = {}
        sub.aliases = {}
        sub.visible_consts = set()
        sub.all_bindings = []
        sub.register(prog.decls)
        sub.resolve_all(prog.decls)
        if sub.diags:
            raise RuntimeError("prelude failed to check: " + sub.diags[0].text)
        for name, info in sub.decls.items():
            self.decls.setdefault(name, info)
        for name, info in sub.variants.items():
            self.variants.setdefault(name, info)
        self.prelude_names = set(sub.decls) | set(sub.variants)

    # -- declaration registration ------------------------------------------

    RESERVED = {"Text", "Int", "Bool", "List", "Option"}

    def register(self, decls: list[Any]) -> None:
        for d in decls:
            name = d.name
            if isinstance(d, (ast.TypeDecl, ast.RecordDecl, ast.EnumDecl)):
                self.check_name(name, d.span, upper_camel=True)
            elif isinstance(d, (ast.RuleDecl, ast.ConstDecl)):
                self.check_name(name, d.span, upper_camel=False)
            if name in self.RESERVED:
                self.error("E2006", f"`{name}` is a built-in type name", d.span)
                continue
            if name in self.decls and name in getattr(self, "prelude_names", set()):
                self.error("E2006", f"`{name}` is reserved by the prelude", d.span)
                continue
            if isinstance(d, ast.TypeDecl):
                if not d.opaque:
                    if name in self.aliases:
                        self.error("E2002", f"`{name}` is already declared", d.span)
                    else:
                        self.aliases[name] = d
                    continue
                if name in self.decls:
                    continue
                self.decls[name] = None  # filled in resolve_all
            elif isinstance(d, ast.RecordDecl):
                if name in self.decls or name in self.variants:
                    self.error("E2002", f"`{name}` is already declared", d.span)
                    continue
                self.decls[name] = RecordInfo(name=name, fields=[], span=d.span)
            elif isinstance(d, ast.EnumDecl):
                if name in self.decls or name in self.variants:
                    self.error("E2002", f"`{name}` is already declared", d.span)
                    continue
                self.decls[name] = EnumInfo(name=name, variants=[], span=d.span)
            elif isinstance(d, ast.RuleDecl):
                if name in self.rules:
                    self.error("E2002", f"`{name}` is already declared", d.span)
                else:
                    self.rules[name] = RuleInfo(name=name, params=[], ret=ERR,
                                                node=d, exported=d.exported)
            elif isinstance(d, ast.ConstDecl):
                if name in self.consts or name in self.rules:
                    self.error("E2002", f"`{name}` is already declared", d.span)
                else:
                    self.consts[name] = ConstInfo(name=name, type=ERR, node=d)

    def resolve_all(self, decls: list[Any]) -> None:
        for d in decls:
            if isinstance(d, ast.TypeDecl):
                if not d.opaque:
                    continue
                base = self.resolve(d.base)
                if base is ERR:
                    continue
                bare = strip_refined(base)
                if not (isinstance(bare, (ListT,)) or (isinstance(bare, Prim) and bare.name in ("Text", "Int"))):
                    self.error("E3001", f"a brand may wrap Text, Int or List, not `{show(base)}`", d.base.span)
                    continue
                self.decls[d.name] = BrandInfo(name=d.name, base=base, bare=bare, span=d.span)
            elif isinstance(d, ast.RecordDecl):
                fields = []
                seen = set()
                for f in d.fields:
                    self.check_name(f.name, f.span, upper_camel=False)
                    if f.name in seen:
                        self.error("E2004", f"duplicate field `{f.name}` in `{d.name}`", f.span)
                        continue
                    seen.add(f.name)
                    t = self.resolve(f.type)
                    if t is ERR:
                        continue
                    fields.append((f.name, t, f.span))
                self.decls[d.name] = RecordInfo(name=d.name, fields=fields, span=d.span)
            elif isinstance(d, ast.EnumDecl):
                vs = []
                for v in d.variants:
                    self.check_name(v.name, v.span, upper_camel=True)
                    if v.name in self.variants or v.name in self.decls or v.name in self.rules:
                        self.error("E2002", f"`{v.name}` is already declared", v.span)
                        continue
                    fields = []
                    seen = set()
                    for f in v.fields:
                        self.check_name(f.name, f.span, upper_camel=False)
                        if f.name in seen:
                            self.error("E2004", f"duplicate field `{f.name}` in `{v.name}`", f.span)
                            continue
                        seen.add(f.name)
                        t = self.resolve(f.type)
                        if t is ERR:
                            continue
                        fields.append((f.name, t, f.span))
                    info = VariantInfo(name=v.name, enum=d.name, fields=fields, span=v.span)
                    self.variants[v.name] = info
                    vs.append(info)
                self.decls[d.name] = EnumInfo(name=d.name, variants=vs, span=d.span)
            elif isinstance(d, ast.RuleDecl):
                params = []
                seen = set()
                for p in d.params:
                    self.check_name(p.name, p.span, upper_camel=False)
                    if p.name in seen:
                        self.error("E2004", f"duplicate parameter `{p.name}`", p.span)
                        continue
                    seen.add(p.name)
                    t = self.resolve(p.type)
                    if t is ERR:
                        continue
                    params.append((p.name, t, p.span))
                ret = self.resolve(d.ret)
                info = self.rules.get(d.name)
                if info is not None:
                    info.params = params
                    info.ret = ret
                    info.node = d
                    info.exported = d.exported
                    effects = set()
                    for eff in d.effects:
                        if eff not in KNOWN_EFFECTS:
                            self.error("E3014",
                                       f"unknown effect `{eff}`; the effects are "
                                       f"{', '.join(sorted(KNOWN_EFFECTS))}", d.span)
                        else:
                            effects.add(eff)
                    info.effects = frozenset(effects)
            elif isinstance(d, ast.ConstDecl):
                t = self.resolve(d.type)
                info = self.consts.get(d.name)
                if info is not None:
                    info.type = t

    # -- type resolution ----------------------------------------------------

    def resolve(self, ref: ast.TypeRef) -> Any:
        name = ref.name
        base: Any
        if name == "Text":
            base = TEXT
        elif name == "Int":
            base = INT
        elif name == "Bool":
            base = BOOL
        elif name in ("List", "Option"):
            if len(ref.args) != 1:
                self.error("E3002", f"`{name}` takes one type argument", ref.span)
                return ERR
            inner = self.resolve(ref.args[0])
            if inner is ERR:
                return ERR
            base = ListT(inner) if name == "List" else OptionT(inner)
        elif name in self.aliases:
            if name in self._alias_stack:
                cycle = " -> ".join(self._alias_stack + [name])
                self.error("E5001", f"type cycle: {cycle}", ref.span)
                return ERR
            self._alias_stack.append(name)
            base = self.resolve(self.aliases[name].base)
            self._alias_stack.pop()
            if base is ERR:
                return ERR
        elif name in self.decls:
            if ref.args:
                self.error("E3002", f"`{name}` takes no type arguments", ref.span)
                return ERR
            base = Named(name)
        else:
            near = _nearest(name, list(self.decls.keys()) + ["Text", "Int", "Bool", "List", "Option"])
            d = Diagnostic(id="E2003", text=f"unknown type `{name}`", span=ref.span,
                           expected={"types": sorted(self.decls.keys())})
            if near:
                d.fix = self._fix(ref.span, near)
                d.text = f"unknown type `{name}`; did you mean `{near}`?"
            self.diags.append(d)
            return ERR
        if ref.refine:
            if isinstance(base, Named):
                self.error("E3005", f"refinements apply to Text, Int and List, not to `{show(base)}`", ref.span)
                return ERR
            refs = []
            for key, value in ref.refine:
                msg = refinement_applies(base, key, value)
                if msg is not None:
                    self.error("E3005", msg, ref.span)
                    return ERR
                refs.append((key, value))
            base = Refined(base, tuple(refs))
        return base

    def check_cycles(self, decls: list[Any]) -> None:
        graph: dict[str, set[str]] = {}

        def names_in(t: Any) -> set[str]:
            if isinstance(t, Named):
                return {t.name}
            if isinstance(t, ListT):
                return names_in(t.elem)
            if isinstance(t, OptionT):
                return names_in(t.inner)
            if isinstance(t, Refined):
                return names_in(t.base)
            return set()

        for d in decls:
            info = self.decls.get(d.name)
            if isinstance(info, RecordInfo):
                graph[d.name] = set().union(*[names_in(t) for _, t, _ in info.fields]) if info.fields else set()
            elif isinstance(info, EnumInfo):
                edges: set[str] = set()
                for v in info.variants:
                    for _, t, _ in v.fields:
                        edges |= names_in(t)
                graph[d.name] = edges
            elif isinstance(info, BrandInfo):
                graph[d.name] = names_in(info.base)

        visiting: set[str] = set()
        done: set[str] = set()

        def visit(n: str, path: list[str]) -> None:
            if n in done or n in visiting:
                if n in visiting:
                    i = path.index(n)
                    cycle = " -> ".join(path[i:] + [n])
                    self.error("E5001", f"recursive type cycle: {cycle}", self.decls[n].span)
                return
            visiting.add(n)
            path.append(n)
            for m in sorted(graph.get(n, ())):
                if m in graph:
                    visit(m, path)
            path.pop()
            visiting.discard(n)
            done.add(n)

        for n in graph:
            visit(n, [])

    # -- entry point --------------------------------------------------------

    def check_entry(self, decls: list[Any]) -> None:
        exported = [d for d in decls if isinstance(d, ast.RuleDecl) and d.exported]
        if not exported:
            self.error("E3008", "a program must export `rule decide(req: T): Verdict`")
            return
        if len(exported) > 1:
            self.error("E3008", "a program exports exactly one rule, `decide`", exported[1].span)
            return
        d = exported[0]
        if d.name != "decide":
            self.error("E3008", f"the exported rule must be named `decide`, found `{d.name}`", d.span)
            return
        if len(d.params) != 1:
            self.error("E3008", "`decide` takes exactly one parameter", d.span)
            return
        ret = self.rules[d.name].ret
        if ret is not ERR and ret != Named("Verdict"):
            self.error("E3008", f"`decide` must return `Verdict`, found `{show(ret)}`", d.ret.span)

    # -- consts and rules ---------------------------------------------------

    def check_consts(self, decls: list[Any]) -> None:
        for d in decls:
            if not isinstance(d, ast.ConstDecl):
                continue
            info = self.consts.get(d.name)
            if info is None or info.type is ERR:
                continue
            scope = Scope()
            self.check(d.expr, info.type, scope)
            self.visible_consts.add(d.name)

    def check_rules(self, decls: list[Any]) -> None:
        for d in decls:
            if not isinstance(d, ast.RuleDecl):
                continue
            info = self.rules.get(d.name)
            if info is None or info.ret is ERR:
                continue
            scope = Scope()
            self.all_bindings = []
            for name, t, span in info.params:
                b = Binding(name=name, type=t, span=span, warn_unused=False)
                scope.vars[name] = b
                self.all_bindings.append(b)
            self.current_effects = info.effects
            self.current_rule = d
            self.check(d.body, info.ret, scope)
            self.current_effects = frozenset()
            self.current_rule = None
            for b in self.all_bindings:
                if b.warn_unused and not b.used and not b.name.startswith("_"):
                    self.warn("W2001", f"`{b.name}` is bound but never used", b.span)

    def check_rule_cycles(self) -> None:
        graph: dict[str, set[str]] = {name: set() for name in self.rules}

        def scan(expr: ast.Expr, out: set[str]) -> None:
            if expr is None:
                return
            if isinstance(expr, ast.Call) and expr.name in self.rules:
                out.add(expr.name)
            for child in _children(expr):
                scan(child, out)

        for name, info in self.rules.items():
            scan(info.node.body, graph[name])

        visiting: set[str] = set()
        done: set[str] = set()

        def visit(n: str, path: list[str]) -> None:
            if n in done:
                return
            if n in visiting:
                i = path.index(n)
                self.error("E5002", "rule recursion: " + " -> ".join(path[i:] + [n]),
                           self.rules[n].node.span)
                return
            visiting.add(n)
            path.append(n)
            for m in sorted(graph.get(n, ())):
                visit(m, path)
            path.pop()
            visiting.discard(n)
            done.add(n)

        for n in graph:
            visit(n, [])

    # -- scope helpers ------------------------------------------------------

    def declare(self, scope: Scope, name: str, t: Any, span: Span, warn: bool = True) -> Binding | None:
        self.check_name(name, span, upper_camel=False)
        if name in self.variants:
            self.error("E2006", f"`{name}` is a constructor name and cannot be bound", span)
            return None
        if name in ("Some", "None"):
            self.error("E2006", f"`{name}` is a constructor name and cannot be bound", span)
            return None
        if scope.lookup(name) is not None:
            self.error("E2002", f"`{name}` is already bound; clause does not shadow", span)
            return None
        b = Binding(name=name, type=t, span=span, warn_unused=warn)
        scope.vars[name] = b
        self.all_bindings.append(b)
        return b

    # -- check (bidirectional) ---------------------------------------------

    def check(self, expr: ast.Expr, expected: Any, scope: Scope) -> None:
        if expected is ERR:
            return
        if isinstance(expr, ast.Hole):
            self.holes.append(HoleInfo(goal=show(expected), span=expr.span))
            return
        if isinstance(expr, ast.If):
            self.check(expr.cond, BOOL, scope)
            self.check(expr.then, expected, scope)
            self.check(expr.other, expected, scope)
            return
        if isinstance(expr, ast.Match):
            self.check_match(expr, expected, scope)
            return
        if isinstance(expr, ast.Block):
            self.check_block(expr, expected, scope)
            return
        if isinstance(expr, ast.Lambda):
            self.error("E3001", "a lambda may only be passed to a builtin", expr.span)
            return
        if isinstance(expr, ast.NameRef) and expr.name == "None" and isinstance(expected, OptionT):
            return
        if isinstance(expr, ast.Ctor) and expr.name == "Some" and isinstance(expected, OptionT):
            self._check_some(expr, expected.inner, scope)
            return
        if isinstance(expected, Refined):
            if self.check_refined_literal(expr, expected, scope):
                return
            t = self.synth(expr, scope)
            self.expect(t, expected, expr)
            return
        if isinstance(expr, ast.ListLit) and isinstance(expected, ListT):
            for item in expr.items:
                self.check(item, expected.elem, scope)
            return
        t = self.synth(expr, scope)
        self.expect(t, expected, expr)

    def expect(self, t: Any, expected: Any, expr: ast.Expr) -> None:
        if t is ERR or expected is ERR:
            return
        if not assignable(t, expected):
            text = f"expected `{show(expected)}`, found `{show(t)}`"
            if isinstance(expected, Refined):
                text += "; a refined field takes a literal that matches, or a value of that type"
            self.error("E3001", text, expr.span,
                       found={"type": show(t)}, expected={"type": show(expected)})

    def check_refined_literal(self, expr: ast.Expr, expected: Refined, scope: Scope) -> bool:
        refs = expected.refs
        if isinstance(expr, ast.TextLit):
            value = self._plain_text(expr)
            if value is None:
                return False
            if check_refinements(refs, value):
                return True
            self.error("E3005",
                       f"`{value}` does not satisfy {show(expected)}", expr.span,
                       found={"value": value}, expected={"refinements": describe_refinement(refs)})
            return True
        if isinstance(expr, ast.IntLit):
            if check_refinements(refs, expr.value):
                return True
            self.error("E3005", f"`{expr.value}` does not satisfy {show(expected)}", expr.span,
                       found={"value": expr.value}, expected={"refinements": describe_refinement(refs)})
            return True
        if isinstance(expr, ast.ListLit) and isinstance(expected.base, ListT):
            elem = expected.base.elem
            for item in expr.items:
                self.check(item, elem, scope)
            if not check_refinements(refs, expr.items):
                self.error("E3007", f"expected a non-empty list of `{show(elem)}`", expr.span,
                           expected={"refinements": "nonempty"})
            return True
        return False

    def _plain_text(self, expr: ast.TextLit) -> str | None:
        if all(isinstance(p, str) for p in expr.parts):
            return "".join(expr.parts)
        return None

    def _check_some(self, expr: ast.Ctor, inner: Any, scope: Scope) -> None:
        if len(expr.inits) != 1 or expr.inits[0][0] != "value":
            self.error("E2005", "`Some` takes exactly one field, `value`", expr.span,
                       expected={"fields": ["value"]})
            return
        self.check(expr.inits[0][1], inner, scope)

    def check_block(self, expr: ast.Block, expected: Any, scope: Scope) -> Any:
        inner = Scope(scope)
        for st in expr.stmts:
            t = self.synth(st.expr, inner)
            if st.type is not None:
                want = self.resolve(st.type)
                if want is not ERR and t is not ERR:
                    self.expect(t, want, st.expr)
                declared = want
            else:
                declared = t
            self.declare(inner, st.name, declared, st.span)
        if expected is None:
            t = self.synth(expr.expr, inner)
            return t
        self.check(expr.expr, expected, inner)
        return expected

    # -- synth --------------------------------------------------------------

    def synth(self, expr: ast.Expr, scope: Scope) -> Any:
        if isinstance(expr, ast.Hole):
            self.error("E3011", "a hole needs an expected type; annotate its context", expr.span)
            return ERR
        if isinstance(expr, ast.TextLit):
            for p in expr.parts:
                if isinstance(p, str):
                    continue
                t = self.synth(p, scope)
                if t is ERR:
                    return ERR
                if not self._displayable(t):
                    self.error("E3001",
                               f"`{show(t)}` cannot be interpolated into a Text",
                               p.span, found={"type": show(t)})
                    return ERR
            return TEXT
        if isinstance(expr, ast.IntLit):
            return INT
        if isinstance(expr, ast.BoolLit):
            return BOOL
        if isinstance(expr, ast.ListLit):
            if not expr.items:
                self.error("E3004", "an empty `[]` needs an expected type; annotate the binding",
                           expr.span)
                return ERR
            elem = self.synth(expr.items[0], scope)
            if elem is ERR:
                return ERR
            for item in expr.items[1:]:
                t = self.synth(item, scope)
                if t is ERR:
                    return ERR
                if not assignable(t, elem) and not assignable(elem, t):
                    self.error("E3001", f"expected `{show(elem)}`, found `{show(t)}`", item.span,
                               found={"type": show(t)}, expected={"type": show(elem)})
                    return ERR
                if assignable(elem, t):
                    elem = t
            return ListT(elem)
        if isinstance(expr, ast.NameRef):
            return self.synth_name(expr, scope)
        if isinstance(expr, ast.FieldAccess):
            return self.synth_field(expr, scope)
        if isinstance(expr, ast.Ctor):
            return self.synth_ctor(expr, scope)
        if isinstance(expr, ast.Call):
            return self.synth_call(expr, scope)
        if isinstance(expr, ast.TryBrand):
            return self.synth_try(expr, scope)
        if isinstance(expr, ast.Unary):
            t = self.synth(expr.operand, scope)
            if t is ERR:
                return ERR
            if expr.op == "not":
                self.expect(t, BOOL, expr.operand)
                return BOOL
            self.expect(t, INT, expr.operand)
            return INT
        if isinstance(expr, ast.Binary):
            return self.synth_binary(expr, scope)
        if isinstance(expr, ast.If):
            self.check(expr.cond, BOOL, scope)
            t = self.synth(expr.then, scope)
            if t is ERR:
                return ERR
            self.check(expr.other, t, scope)
            return t
        if isinstance(expr, ast.Match):
            return self.check_match(expr, None, scope)
        if isinstance(expr, ast.Block):
            return self.check_block(expr, None, scope)
        if isinstance(expr, ast.Lambda):
            self.error("E3001", "a lambda may only be passed to a builtin", expr.span)
            return ERR
        return ERR

    def _displayable(self, t: Any) -> bool:
        base = strip_refined(t)
        if isinstance(base, Prim):
            return True
        if isinstance(base, Named):
            info = self.decls.get(base.name)
            if isinstance(info, BrandInfo):
                return isinstance(info.bare, Prim)
            return isinstance(info, EnumInfo)
        return False

    def synth_name(self, expr: ast.NameRef, scope: Scope) -> Any:
        b = scope.lookup(expr.name)
        if b is not None:
            b.used = True
            return b.type
        if expr.name in self.visible_consts:
            return self.consts[expr.name].type
        if expr.name == "None":
            self.error("E3001", "`None` needs an expected type; the binding must be annotated",
                       expr.span)
            return ERR
        if expr.name in self.variants:
            v = self.variants[expr.name]
            if v.fields:
                self.error("E2001", f"`{expr.name}` takes fields; write `{expr.name} {{ … }}`",
                           expr.span)
                return ERR
            return Named(v.enum)
        self.unknown_name(expr.name, expr.span)
        return ERR

    def unknown_name(self, name: str, span: Span) -> None:
        cands = sorted(set(list(self.variants) + list(self.consts) + list(self.rules)))
        near = _nearest(name, cands)
        d = Diagnostic(id="E2001", text=f"unknown name `{name}`", span=span)
        if near:
            d.text = f"unknown name `{name}`; did you mean `{near}`?"
            d.fix = self._fix(span, near)
        self.diags.append(d)

    def synth_field(self, expr: ast.FieldAccess, scope: Scope) -> Any:
        t = self.synth(expr.obj, scope)
        if t is ERR:
            return ERR
        base = strip_refined(t)
        if isinstance(base, Named):
            info = self.decls.get(base.name)
            if isinstance(info, RecordInfo):
                for fname, ftype, _ in info.fields:
                    if fname == expr.name:
                        return ftype
                names = [f[0] for f in info.fields]
                d = Diagnostic(id="E2041",
                               text=f"unknown field `{expr.name}` on record `{base.name}`",
                               span=expr.span, found={"field": expr.name},
                               expected={"fields": names})
                near = _nearest(expr.name, names)
                if near:
                    d.fix = self._fix(expr.span, f"{self._source(expr.obj)}.{near}")
                self.diags.append(d)
                return ERR
        self.error("E3009", f"`{show(t)}` has no fields", expr.span, found={"type": show(t)})
        return ERR

    def _source(self, expr: ast.Expr) -> str:
        return self.text[expr.span.cs:expr.span.ce]

    def synth_ctor(self, expr: ast.Ctor, scope: Scope) -> Any:
        if expr.name == "Some":
            if len(expr.inits) != 1 or expr.inits[0][0] != "value":
                self.error("E2005", "`Some` takes exactly one field, `value`", expr.span,
                           expected={"fields": ["value"]})
                return ERR
            t = self.synth(expr.inits[0][1], scope)
            return ERR if t is ERR else OptionT(t)
        if expr.name in self.decls and isinstance(self.decls[expr.name], RecordInfo):
            info = self.decls[expr.name]
            self.check_inits(expr, [(n, t) for n, t, _ in info.fields], scope)
            return Named(expr.name)
        if (expr.name == "NeedsApproval" and self._lang() >= 2
                and "approval" not in self.current_effects):
            self.error("E3013",
                       "`NeedsApproval` needs the `approval` effect; add `[approval]` to its row",
                       expr.span, fix=self._approval_fix())
        if expr.name in self.variants:
            v = self.variants[expr.name]
            self.check_inits(expr, [(n, t) for n, t, _ in v.fields], scope)
            return Named(v.enum)
        if expr.name in self.decls:
            self.error("E2001", f"`{expr.name}` is not a record or variant", expr.span)
            return ERR
        self.unknown_name(expr.name, self._name_span(expr.name, expr.span))
        return ERR

    def check_inits(self, expr: ast.Ctor, fields: list[tuple[str, Any]], scope: Scope) -> None:
        names = [n for n, _ in fields]
        types = dict(fields)
        seen: set[str] = set()
        unknown = False
        for fname, val, fspan in expr.inits:
            if fname not in types:
                unknown = True
                d = Diagnostic(id="E2041", text=f"unknown field `{fname}` on `{expr.name}`",
                               span=fspan, found={"field": fname}, expected={"fields": names})
                near = _nearest(fname, names)
                if near:
                    d.text = f"unknown field `{fname}` on `{expr.name}`; did you mean `{near}`?"
                    d.fix = self._fix(fspan, near)
                self.diags.append(d)
                continue
            if fname in seen:
                self.error("E2004", f"duplicate field `{fname}`", fspan)
                continue
            seen.add(fname)
            self.check(val, types[fname], scope)
        # a missing field is only reported when nothing above it was a typo (R1: no cascades)
        missing = [n for n in names if n not in {i[0] for i in expr.inits}]
        if missing and not unknown:
            self.error("E2005",
                       f"`{expr.name}` is missing {', '.join(f'`{m}`' for m in missing)}",
                       expr.span, expected={"missing": missing})

    def synth_call(self, expr: ast.Call, scope: Scope) -> Any:
        name = expr.name
        if name in self.decls and isinstance(self.decls[name], BrandInfo):
            info = self.decls[name]
            if len(expr.args) != 1:
                self.error("E3002", f"`{name}` takes one argument", expr.span)
                return ERR
            arg = expr.args[0]
            if not isinstance(arg, (ast.TextLit, ast.IntLit)):
                self.error("E3006", f"`{name}` needs a literal; use `try {name}(…)`", expr.span,
                           found={"argument": "non-literal"},
                           fix=self._fix(expr.span, "try " + self._source(expr)))
                return ERR
            value = self._plain_text(arg) if isinstance(arg, ast.TextLit) else arg.value
            if value is None:
                self.error("E3006", f"`{name}` needs a literal; use `try {name}(…)`", expr.span,
                           fix=self._fix(expr.span, "try " + self._source(expr)))
                return ERR
            if not check_refinements(brand_refs(info.base), value):
                self.error("E3005", f"`{value}` does not satisfy `{name}`", arg.span,
                           found={"value": value},
                           expected={"refinements": describe_refinement(brand_refs(info.base))})
                return ERR
            return Named(name)
        if name in self.rules:
            info = self.rules[name]
            if len(expr.args) != len(info.params):
                self.error("E3002",
                           f"`{name}` takes {len(info.params)} argument(s), found {len(expr.args)}",
                           expr.span)
                return ERR
            for arg, (_, pt, _) in zip(expr.args, info.params):
                self.check(arg, pt, scope)
            if self._lang() >= 2 and not info.effects <= self.current_effects:
                missing = ", ".join(sorted(info.effects - self.current_effects))
                self.error("E3013",
                           f"calling `{name}` needs the effect {missing}; add it to its row",
                           expr.span, fix=self._approval_fix())
            return info.ret
        if name in ("len", "contains", "all", "any", "find", "filter", "map",
                    "starts_with", "ends_with"):
            return self.synth_builtin(expr, scope)
        self.unknown_name(name, self._name_span(name, expr.span))
        return ERR

    def synth_builtin(self, expr: ast.Call, scope: Scope) -> Any:
        name, args = expr.name, expr.args
        if name in ("starts_with", "ends_with"):
            if len(args) != 2:
                return self._arity(expr, 2)
            self.check(args[0], TEXT, scope)
            self.check(args[1], TEXT, scope)
            return BOOL
        if name == "len":
            if len(args) != 1:
                return self._arity(expr, 1)
            t = self.synth(args[0], scope)
            if t is ERR:
                return ERR
            base = strip_refined(t)
            if not isinstance(base, ListT) and base != TEXT:
                self.error("E3001", f"expected `List<T>` or `Text`, found `{show(t)}`",
                           args[0].span)
                return ERR
            return INT
        if name == "contains":
            if len(args) != 2:
                return self._arity(expr, 2)
            t = self.synth(args[0], scope)
            if t is ERR:
                return ERR
            base = strip_refined(t)
            if not isinstance(base, ListT):
                self.error("E3001", f"expected `List<T>`, found `{show(t)}`", args[0].span)
                return ERR
            self.check(args[1], base.elem, scope)
            return BOOL
        # all, any, find, filter, map: (List<T>, fn(T) -> Bool|U)
        want = 2
        if len(args) != want:
            return self._arity(expr, want)
        t = self.synth(args[0], scope)
        if t is ERR:
            return ERR
        base = strip_refined(t)
        if not isinstance(base, ListT):
            self.error("E3001", f"expected `List<T>`, found `{show(t)}`", args[0].span)
            return ERR
        elem = base.elem
        lam = args[1]
        if not isinstance(lam, ast.Lambda) or len(lam.params) != 1:
            self.error("E3001", f"`{name}` expects a one-argument function, `|x| …`", lam.span)
            return ERR
        inner = Scope(scope)
        self.declare(inner, lam.params[0], elem, lam.span)
        body = self.synth(lam.body, inner)
        if body is ERR:
            return ERR
        if name == "map":
            return ListT(body)
        self.expect(body, BOOL, lam.body)
        if name in ("all", "any"):
            return BOOL
        if name == "find":
            return OptionT(elem)
        return ListT(elem)

    def _arity(self, expr: ast.Call, n: int) -> Any:
        self.error("E3002", f"`{expr.name}` takes {n} argument(s)", expr.span)
        return ERR

    def synth_try(self, expr: ast.TryBrand, scope: Scope) -> Any:
        info = self.decls.get(expr.name)
        if not isinstance(info, BrandInfo):
            self.error("E3010", f"`try` takes a brand, and `{expr.name}` is not one", expr.span)
            return ERR
        self.check(expr.arg, info.bare, scope)
        return OptionT(Named(expr.name))

    def synth_binary(self, expr: ast.Binary, scope: Scope) -> Any:
        op = expr.op
        if op in ("and", "or"):
            self.check(expr.left, BOOL, scope)
            self.check(expr.right, BOOL, scope)
            return BOOL
        if op in ("+", "-"):
            self.check(expr.left, INT, scope)
            self.check(expr.right, INT, scope)
            return INT
        lt = self.synth(expr.left, scope)
        if lt is ERR:
            return ERR
        if isinstance(lt, Refined) and isinstance(expr.right, (ast.TextLit, ast.IntLit)):
            self.check(expr.right, lt, scope)
            return BOOL
        rt = self.synth(expr.right, scope)
        if rt is ERR:
            return ERR
        if op in ("<", "<=", ">", ">="):
            self.expect(lt, INT, expr.left)
            self.expect(rt, INT, expr.right)
            return BOOL
        if not (assignable(lt, rt) or assignable(rt, lt)):
            self.error("E3001", f"cannot compare `{show(lt)}` with `{show(rt)}`", expr.span,
                       found={"left": show(lt), "right": show(rt)})
            return ERR
        return BOOL

    # -- match --------------------------------------------------------------

    def match_variants(self, t: Any) -> list[tuple[str, list[tuple[str, Any]]]] | None:
        base = strip_refined(t)
        if isinstance(base, OptionT):
            return [("None", []), ("Some", [("value", base.inner)])]
        if isinstance(base, Prim) and base.name == "Bool":
            return [("true", []), ("false", [])]
        if isinstance(base, Named):
            info = self.decls.get(base.name)
            if isinstance(info, EnumInfo):
                return [(v.name, [(n, ft) for n, ft, _ in v.fields]) for v in info.variants]
        return None

    def _unknown_field_text(self, pat: ast.CtorPat, fname: str, scrutinee: Any) -> str:
        text = f"unknown field `{fname}` on `{pat.name}`"
        if pat.name == "Some" and isinstance(strip_refined(scrutinee), OptionT):
            text += ("; `Some` has one field, `value` — write `Some { value: x }` "
                     "to bind the whole value")
        return text

    def check_match(self, expr: ast.Match, expected: Any, scope: Scope) -> Any:
        st = self.synth(expr.scrutinee, scope)
        if st is ERR:
            return ERR
        variants = self.match_variants(st)
        if variants is None:
            self.error("E4002", f"cannot match on `{show(st)}`; match takes an enum, Option or Bool",
                       expr.span, found={"type": show(st)})
            return ERR
        all_names = [v[0] for v in variants]
        by_name = dict(variants)
        covered: set[str] = set()
        wildcard = False
        arm_types: list[Any] = []
        for arm in expr.arms:
            inner = Scope(scope)
            pat = arm.pattern
            if wildcard:
                self.warn("W4002", "this arm is unreachable", pat.span)

            if isinstance(pat, ast.WildPat):
                if wildcard or len(covered) == len(all_names):
                    self.warn("W4002", "this arm is unreachable", pat.span)
                wildcard = True
            elif isinstance(pat, ast.BoolPat):
                name = "true" if pat.value else "false"
                if name not in by_name:
                    self.error("E2007", f"`{name}` is not a variant of `{show(st)}`", pat.span)
                covered.add(name)
            elif isinstance(pat, ast.VarPat):
                if pat.name[:1].isupper():
                    # UpperCamel is a constructor, never a binding: a typo cannot pass as a variable
                    if pat.name in by_name and not by_name[pat.name]:
                        covered.add(pat.name)
                    else:
                        near = _nearest(pat.name, all_names)
                        d = Diagnostic(id="E2007",
                                       text=f"`{pat.name}` is not a variant of `{show(st)}`",
                                       span=pat.span, found={"variant": pat.name},
                                       expected={"variants": all_names})
                        if near:
                            d.text = (f"`{pat.name}` is not a variant of `{show(st)}`; "
                                      f"did you mean `{near}`?")
                            d.fix = self._fix(pat.span, near)
                        self.diags.append(d)
                else:
                    self.declare(inner, pat.name, st, pat.span, warn=False)
            elif isinstance(pat, ast.CtorPat):
                if pat.name not in by_name:
                    near = _nearest(pat.name, all_names)
                    d = Diagnostic(id="E2007",
                                   text=f"`{pat.name}` is not a variant of `{show(st)}`",
                                   span=pat.span, found={"variant": pat.name},
                                   expected={"variants": all_names})
                    if near:
                        d.text = f"`{pat.name}` is not a variant of `{show(st)}`; did you mean `{near}`?"
                        d.fix = self._fix(pat.span, near)
                    self.diags.append(d)
                    continue
                covered.add(pat.name)
                ftypes = dict(by_name[pat.name])
                seen: set[str] = set()
                unknown = False
                for fname, sub, fspan in pat.pids:
                    if fname not in ftypes:
                        unknown = True
                        d = Diagnostic(id="E2041",
                                       text=self._unknown_field_text(pat, fname, st),
                                       span=fspan, found={"field": fname},
                                       expected={"fields": list(ftypes)})
                        near = _nearest(fname, list(ftypes))
                        if near:
                            d.fix = self._fix(fspan, near)
                        self.diags.append(d)
                        self.bind_unknown(sub, inner)
                        continue
                    seen.add(fname)
                    self.bind_pattern(sub, ftypes[fname], inner)
                missing = [n for n in ftypes if n not in seen]
                if missing and not unknown:
                    self.error("E2005",
                               f"`{pat.name}` pattern is missing {', '.join(f'`{m}`' for m in missing)}",
                               pat.span, expected={"missing": missing})
            if expected is not None:
                self.check(arm.body, expected, inner)
                arm_types.append(expected)
            else:
                arm_types.append(self.synth(arm.body, inner))
        if not wildcard:
            missing = [n for n in all_names if n not in covered]
            if missing:
                self.error("E4001",
                           "match is not exhaustive: missing "
                           + ", ".join(f"`{m}`" for m in missing),
                           expr.span, found={"covered": sorted(covered)},
                           expected={"variants": missing})
        if expected is not None:
            return expected
        live = [t for t in arm_types if t is not ERR]
        if not live:
            return ERR
        first = live[0]
        for t in live[1:]:
            if not (assignable(t, first) or assignable(first, t)):
                self.error("E3001", f"match arms disagree: `{show(first)}` and `{show(t)}`",
                           expr.span, found={"types": [show(first), show(t)]})
                return ERR
            if assignable(first, t):
                first = t
        return first

    def bind_unknown(self, pat: ast.Pattern, scope: Scope) -> None:
        """Bind names from a pattern whose field was unknown, typed ERR so uses do not cascade."""
        if isinstance(pat, ast.VarPat):
            if pat.name[:1].isupper() or scope.lookup(pat.name) is not None:
                return
            b = Binding(name=pat.name, type=ERR, span=pat.span, warn_unused=False)
            scope.vars[pat.name] = b
            self.all_bindings.append(b)
        elif isinstance(pat, ast.CtorPat):
            for _, sub, _ in pat.pids:
                self.bind_unknown(sub, scope)

    def bind_pattern(self, pat: ast.Pattern, t: Any, scope: Scope) -> None:
        if isinstance(pat, ast.WildPat):
            return
        if isinstance(pat, ast.VarPat):
            if pat.name[:1].isupper():
                self.error("E2007", f"`{pat.name}` is not a variant of `{show(t)}`", pat.span)
                return
            self.declare(scope, pat.name, t, pat.span, warn=False)
            return
        if isinstance(pat, ast.BoolPat):
            return
        if isinstance(pat, ast.CtorPat):
            variants = self.match_variants(t)
            if variants is None:
                self.error("E4002", f"cannot destructure `{show(t)}`", pat.span)
                return
            names = dict(variants)
            if pat.name not in names:
                self.error("E2007", f"`{pat.name}` is not a variant of `{show(t)}`", pat.span,
                           expected={"variants": list(names)})
                return
            ftypes = dict(names[pat.name])
            seen = set()
            for fname, sub, fspan in pat.pids:
                if fname not in ftypes:
                    self.error("E2041", self._unknown_field_text(pat, fname, t), fspan,
                               expected={"fields": list(ftypes)})
                    self.bind_unknown(sub, scope)
                    continue
                seen.add(fname)
                self.bind_pattern(sub, ftypes[fname], scope)
            missing = [n for n in ftypes if n not in seen]
            if missing:
                self.error("E2005",
                           f"`{pat.name}` pattern is missing {', '.join(f'`{m}`' for m in missing)}",
                           pat.span, expected={"missing": missing})


def _children(expr: ast.Expr) -> list[ast.Expr]:
    out: list[ast.Expr] = []
    if isinstance(expr, ast.TextLit):
        out.extend(p for p in expr.parts if not isinstance(p, str))
    elif isinstance(expr, ast.ListLit):
        out.extend(expr.items)
    elif isinstance(expr, ast.FieldAccess):
        out.append(expr.obj)
    elif isinstance(expr, ast.Ctor):
        out.extend(v for _, v, _ in expr.inits)
    elif isinstance(expr, ast.Call):
        out.extend(expr.args)
    elif isinstance(expr, ast.TryBrand):
        out.append(expr.arg)
    elif isinstance(expr, ast.Unary):
        out.append(expr.operand)
    elif isinstance(expr, ast.Binary):
        out.extend([expr.left, expr.right])
    elif isinstance(expr, ast.If):
        out.extend([expr.cond, expr.then, expr.other])
    elif isinstance(expr, ast.Block):
        out.extend(st.expr for st in expr.stmts)
        out.append(expr.expr)
    elif isinstance(expr, ast.Match):
        out.append(expr.scrutinee)
        out.extend(a.body for a in expr.arms)
    elif isinstance(expr, ast.Lambda):
        out.append(expr.body)
    return out


def check_program(src, program: ast.Program) -> Checked:
    return Checker(src).run(program)
