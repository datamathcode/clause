"""AST. Every node carries a Span (byte offsets plus line/col)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .diag import Span


# --- types as written -------------------------------------------------------

@dataclass
class TypeRef:
    name: str
    args: list["TypeRef"]
    refine: list[tuple[str, Any]]
    span: Span


# --- declarations -----------------------------------------------------------

@dataclass
class Field:
    name: str
    type: TypeRef
    span: Span


@dataclass
class Variant:
    name: str
    fields: list[Field]
    span: Span


@dataclass
class TypeDecl:
    name: str
    base: TypeRef
    opaque: bool
    span: Span
    doc: str | None = None


@dataclass
class RecordDecl:
    name: str
    fields: list[Field]
    span: Span
    doc: str | None = None


@dataclass
class EnumDecl:
    name: str
    variants: list[Variant]
    span: Span
    doc: str | None = None


@dataclass
class ConstDecl:
    name: str
    type: TypeRef
    expr: "Expr"
    span: Span
    doc: str | None = None


@dataclass
class Param:
    name: str
    type: TypeRef
    span: Span


@dataclass
class RuleDecl:
    name: str
    params: list[Param]
    ret: TypeRef
    body: "Expr"
    exported: bool
    span: Span
    doc: str | None = None
    effects: list[str] = field(default_factory=list)


@dataclass
class Program:
    name: str
    decls: list[Any]
    span: Span
    lang: int = 1
    name_span: Span | None = None


# --- expressions ------------------------------------------------------------

@dataclass
class Expr:
    span: Span


@dataclass
class TextLit(Expr):
    parts: list[Any]  # str | Expr


@dataclass
class IntLit(Expr):
    value: int


@dataclass
class BoolLit(Expr):
    value: bool


@dataclass
class ListLit(Expr):
    items: list[Expr]


@dataclass
class NameRef(Expr):
    name: str


@dataclass
class FieldAccess(Expr):
    obj: Expr
    name: str


@dataclass
class Ctor(Expr):
    name: str
    inits: list[tuple[str, Expr, Span]]


@dataclass
class Call(Expr):
    name: str
    args: list[Expr]


@dataclass
class Hole(Expr):
    """A typed hole: `_` in expression position. Its goal is the expected type."""


@dataclass
class TryBrand(Expr):
    name: str
    arg: Expr


@dataclass
class Unary(Expr):
    op: str
    operand: Expr


@dataclass
class Binary(Expr):
    op: str
    left: Expr
    right: Expr


@dataclass
class If(Expr):
    cond: Expr
    then: Expr
    other: Expr


@dataclass
class Block(Expr):
    stmts: list["LetStmt"]
    expr: Expr


@dataclass
class LetStmt:
    name: str
    type: TypeRef | None
    expr: Expr
    span: Span


@dataclass
class Lambda(Expr):
    params: list[str]
    body: Expr


@dataclass
class Match(Expr):
    scrutinee: Expr
    arms: list["Arm"]


@dataclass
class Arm:
    pattern: "Pattern"
    body: Expr
    span: Span


@dataclass
class Pattern:
    span: Span


@dataclass
class WildPat(Pattern):
    pass


@dataclass
class VarPat(Pattern):
    name: str


@dataclass
class BoolPat(Pattern):
    value: bool


@dataclass
class CtorPat(Pattern):
    name: str
    pids: list[tuple[str, Pattern, Span]]
