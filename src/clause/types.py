"""Types, refinements and assignability (T1, T2, T8)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Prim:
    name: str


@dataclass(frozen=True)
class ListT:
    elem: Any


@dataclass(frozen=True)
class OptionT:
    inner: Any


@dataclass(frozen=True)
class Named:
    """A record, an enum, or an opaque brand. Nominal: the name is the type."""

    name: str


@dataclass(frozen=True)
class Refined:
    base: Any
    refs: tuple[tuple[str, Any], ...]


@dataclass(frozen=True)
class FnT:
    params: tuple[Any, ...]
    ret: Any


@dataclass(frozen=True)
class TVar:
    """A type variable that exists only in builtin signatures."""

    name: str


TEXT = Prim("Text")
INT = Prim("Int")
BOOL = Prim("Bool")


def show(t: Any) -> str:
    if isinstance(t, Prim):
        return t.name
    if isinstance(t, ListT):
        return f"List<{show(t.elem)}>"
    if isinstance(t, OptionT):
        return f"Option<{show(t.inner)}>"
    if isinstance(t, Named):
        return t.name
    if isinstance(t, Refined):
        body = ", ".join(f"{k}: {v!r}" if v is not True else k for k, v in t.refs)
        return f"{show(t.base)}({body})"
    if isinstance(t, FnT):
        return f"fn({', '.join(show(p) for p in t.params)}) -> {show(t.ret)}"
    if isinstance(t, TVar):
        return t.name
    return str(t)


def strip_refined(t: Any) -> Any:
    return t.base if isinstance(t, Refined) else t


def brand_refs(base: Any) -> tuple[tuple[str, Any], ...]:
    """Refinements a brand carries. A brand over a bare base carries none."""
    return base.refs if isinstance(base, Refined) else ()


def refine(base: Any, refs: tuple[tuple[str, Any], ...]) -> Any:
    return Refined(base, refs) if refs else base


def assignable(actual: Any, expected: Any) -> bool:
    """T2: equality, or refinement forgetting. Brands never forget."""
    if actual == expected:
        return True
    if isinstance(actual, Refined):
        return assignable(actual.base, expected)
    return False


def refinement_applies(base: Any, key: str, value: Any) -> str | None:
    """Return an error message if this refinement does not fit this base."""
    if key == "pat":
        if not isinstance(base, Prim) or base.name != "Text":
            return "`pat` refines Text only"
        if not isinstance(value, str):
            return "`pat` takes a string literal"
        try:
            re.compile(value)
        except re.error as exc:
            return f"`pat` is not a valid pattern: {exc}"
        return None
    if key in ("min", "max"):
        if not isinstance(base, Prim) or base.name != "Int":
            return f"`{key}` refines Int only"
        if not isinstance(value, int) or isinstance(value, bool):
            return f"`{key}` takes an integer literal"
        return None
    if key == "nonempty":
        if not isinstance(base, ListT):
            return "`nonempty` refines List only"
        if value is not True:
            return "`nonempty` takes no value"
        return None
    return f"unknown refinement `{key}`"


def check_refinements(refs: tuple[tuple[str, Any], ...], value: Any) -> bool:
    for key, expected in refs:
        if key == "pat":
            if not isinstance(value, str) or re.fullmatch(expected, value) is None:
                return False
        elif key == "min":
            if not isinstance(value, int) or isinstance(value, bool) or value < expected:
                return False
        elif key == "max":
            if not isinstance(value, int) or isinstance(value, bool) or value > expected:
                return False
        elif key == "nonempty":
            if not isinstance(value, (list, tuple)) or len(value) == 0:
                return False
        else:
            return False
    return True


def describe_refinement(refs: tuple[tuple[str, Any], ...]) -> str:
    return ", ".join(f"{k}: {v!r}" if v is not True else k for k, v in refs)
