"""JSON boundary decoder: request JSON -> a value of a declared type (D1xxx)."""

from __future__ import annotations

from typing import Any

from .check import BrandInfo, Checked, EnumInfo, RecordInfo
from .diag import Diagnostic, DiagError
from .eval import NONE, VEnum, VRec, VSome
from .types import (ListT, Named, OptionT, Prim, Refined,
                    brand_refs, check_refinements, describe_refinement, show)


class Decoder:
    def __init__(self, checked: Checked) -> None:
        self.c = checked

    def error(self, code: str, text: str, path: str, **kw) -> DiagError:
        d = Diagnostic(id=code, text=text, path=path, **kw)
        return DiagError([d])

    def decode(self, t: Any, data: Any, path: str = "$") -> Any:
        if isinstance(t, Refined):
            value = self.decode(t.base, data, path)
            if not check_refinements(t.refs, value):
                raise self.error(
                    "D1004",
                    f"{path}: value does not satisfy {describe_refinement(t.refs)}",
                    path, found={"value": data},
                    expected={"refinements": describe_refinement(t.refs)})
            return value
        if isinstance(t, Prim):
            return self.decode_prim(t, data, path)
        if isinstance(t, ListT):
            if not isinstance(data, list):
                raise self.error("D1002", f"{path}: expected a list, found {_kind(data)}",
                                 path, found={"type": _kind(data)}, expected={"type": "List"})
            return [self.decode(t.elem, item, f"{path}[{i}]") for i, item in enumerate(data)]
        if isinstance(t, OptionT):
            if data is None:
                return NONE
            return VSome(self.decode(t.inner, data, path))
        if isinstance(t, Named):
            return self.decode_named(t, data, path)
        raise self.error("D1006", f"{path}: `{show(t)}` cannot be decoded from JSON", path)

    def decode_prim(self, t: Prim, data: Any, path: str) -> Any:
        if t.name == "Bool":
            if not isinstance(data, bool):
                raise self.wrong(t, data, path)
            return data
        if t.name == "Int":
            if not isinstance(data, int) or isinstance(data, bool):
                raise self.wrong(t, data, path)
            return data
        if not isinstance(data, str):
            raise self.wrong(t, data, path)
        return data

    def wrong(self, t: Prim, data: Any, path: str) -> DiagError:
        return self.error("D1002", f"{path}: expected {t.name}, found {_kind(data)}",
                          path, found={"type": _kind(data)}, expected={"type": t.name})

    def decode_named(self, t: Named, data: Any, path: str) -> Any:
        info = self.c.decls.get(t.name)
        if isinstance(info, BrandInfo):
            value = self.decode(info.base, data, path)
            if not check_refinements(brand_refs(info.base), value):
                raise self.error(
                    "D1004", f"{path}: `{data}` does not satisfy `{t.name}`",
                    path, found={"value": data},
                    expected={"refinements": describe_refinement(brand_refs(info.base))})
            return value
        if isinstance(info, RecordInfo):
            return self.decode_fields(t.name, info.fields, data, path, tag=None)
        if isinstance(info, EnumInfo):
            if not isinstance(data, dict):
                raise self.error("D1002", f"{path}: expected an object with `kind`",
                                 path, found={"type": _kind(data)})
            kind = data.get("kind")
            if not isinstance(kind, str):
                raise self.error("D1001", f"{path}: missing `kind`", path,
                                 found={"fields": list(data)},
                                 expected={"fields": ["kind"]})
            variant = next((v for v in info.variants if v.name == kind), None)
            if variant is None:
                raise self.error("D1005", f"{path}: unknown `{info.name}` variant `{kind}`",
                                 path, found={"variant": kind},
                                 expected={"variants": [v.name for v in info.variants]})
            rest = {k: v for k, v in data.items() if k != "kind"}
            return self.decode_fields(variant.name, variant.fields, rest, path,
                                      tag=(info.name, kind))
        raise self.error("D1006", f"{path}: `{t.name}` cannot be decoded from JSON", path)

    def decode_fields(self, name: str, fields: list, data: Any, path: str,
                      tag: tuple[str, str] | None = None) -> VRec | VEnum:
        if not isinstance(data, dict):
            raise self.error("D1002", f"{path}: expected an object for `{name}`, found {_kind(data)}",
                             path, found={"type": _kind(data)})
        names = [f[0] for f in fields]
        for key in data:
            if key not in names:
                raise self.error("D1003", f"{path}: unknown field `{key}` on `{name}`",
                                 path, found={"field": key}, expected={"fields": names})
        out: dict[str, Any] = {}
        for fname, ftype, _ in fields:
            if fname not in data:
                raise self.error("D1001", f"{path}: `{name}` is missing field `{fname}`",
                                 f"{path}.{fname}", expected={"missing": [fname]})
            out[fname] = self.decode(ftype, data[fname], f"{path}.{fname}")
        if tag is not None:
            return VEnum(tag[0], tag[1], out)
        return VRec(name, out)


def _kind(data: Any) -> str:
    if data is None:
        return "null"
    if isinstance(data, bool):
        return "Bool"
    if isinstance(data, int):
        return "Int"
    if isinstance(data, float):
        return "float"
    if isinstance(data, str):
        return "Text"
    if isinstance(data, list):
        return "List"
    if isinstance(data, dict):
        return "object"
    return type(data).__name__


def decode(checked: Checked, data: Any) -> Any:
    return Decoder(checked).decode(checked.entry_param, data)
