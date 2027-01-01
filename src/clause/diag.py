"""diag/v1 — the one diagnostic object, shared by compile, decode and verdict reasons."""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass, field

MAX_PER_FILE = 10
MAX_RUN = 50


@dataclass(frozen=True)
class Span:
    """A half-open byte range plus derived 1-based line and column.

    ``cs``/``ce`` are the same range as character indices; they are used
    internally to keep composing spans in the parser, and are not serialised.
    """

    file: str
    start: int
    end: int
    line: int
    col: int
    cs: int = -1
    ce: int = -1

    def to_json(self) -> dict:
        return {
            "file": self.file,
            "start_byte": self.start,
            "end_byte": self.end,
            "line": self.line,
            "col": self.col,
        }


class Source:
    """A file's text plus the char-index -> (byte, line, col) mapping."""

    def __init__(self, path: str, text: str) -> None:
        self.path = path
        self.text = text
        self._byte = [0] * (len(text) + 1)
        for i, ch in enumerate(text):
            self._byte[i + 1] = self._byte[i] + len(ch.encode("utf-8"))
        self._lines = [0]
        for i, ch in enumerate(text):
            if ch == "\n":
                self._lines.append(i + 1)

    def span(self, start: int, end: int) -> Span:
        start = max(0, min(start, len(self.text)))
        end = max(start, min(end, len(self.text)))
        line = bisect_right(self._lines, start)
        col = start - self._lines[line - 1] + 1
        return Span(self.path, self._byte[start], self._byte[end], line, col, start, end)

    def line_text(self, line: int) -> str:
        start = self._lines[line - 1]
        end = self.text.find("\n", start)
        if end == -1:
            end = len(self.text)
        return self.text[start:end].rstrip("\r")


@dataclass
class Diagnostic:
    id: str
    text: str
    span: Span | None = None
    severity: str = "error"
    found: dict | None = None
    expected: dict | None = None
    fix: dict | None = None
    related: list[dict] = field(default_factory=list)
    path: str | None = None

    def to_json(self) -> dict:
        out: dict = {"schema": "diag/v1", "id": self.id, "severity": self.severity}
        out["text"] = self.text
        if self.span is not None:
            out["span"] = self.span.to_json()
        if self.path is not None:
            out["path"] = self.path
        if self.found is not None:
            out["found"] = self.found
        if self.expected is not None:
            out["expected"] = self.expected
        if self.fix is not None:
            out["fix"] = self.fix
        if self.related:
            out["related"] = self.related
        return out


class DiagError(Exception):
    """Raised to stop at the first phase that produced diagnostics."""

    def __init__(self, diagnostics: list[Diagnostic]) -> None:
        super().__init__(diagnostics[0].text if diagnostics else "diagnostic error")
        self.diagnostics = diagnostics


def _sort_key(d: Diagnostic):
    s = d.span
    return (s.file if s else "", s.start if s else 0, d.id)


def sorted_diags(diags: list[Diagnostic]) -> list[Diagnostic]:
    """Deterministic order without the R4 caps (plan payloads carry them all)."""
    return sorted(diags, key=_sort_key)


def cap(diags: list[Diagnostic]) -> tuple[list[Diagnostic], int, bool]:
    """Sort, then cap (R4): 10 per file, 50 per run.

    Returns (kept, total, truncated); `total` is the count before capping and
    `truncated` is True when the caps dropped anything.
    """

    ordered = sorted_diags(diags)
    per_file: dict[str, int] = {}
    kept: list[Diagnostic] = []
    for d in ordered:
        if len(kept) >= MAX_RUN:
            break
        f = d.span.file if d.span else ""
        if per_file.get(f, 0) >= MAX_PER_FILE:
            continue
        per_file[f] = per_file.get(f, 0) + 1
        kept.append(d)
    return kept, len(ordered), len(kept) < len(ordered)


def order(diags: list[Diagnostic]) -> list[Diagnostic]:
    """Deterministic order: file, then start byte, then id. Capped (R4)."""
    return cap(diags)[0]


def render_text(diags: list[Diagnostic], sources: dict[str, Source]) -> str:
    """Human rendering. Same object as to_json(); no colour, ASCII only."""
    blocks: list[str] = []
    for d in diags:
        head = f"{d.severity} {d.id}: {d.text}"
        lines: list[str] = []
        if d.span is not None:
            s = d.span
            lines.append(f"{s.file}:{s.line}:{s.col}: {head}")
            src = sources.get(s.file)
            if src is not None:
                text = src.line_text(s.line)
                gutter = f"{s.line:>4} | "
                lines.append(gutter + text)
                # caret width: from this line's col to the span end, clipped to the line
                width = max(1, min(s.end - s.start, max(1, len(text) - (s.col - 1))))
                lines.append("     | " + " " * (s.col - 1) + "^" * width)
        else:
            lines.append(head)
        if d.fix is not None:
            lines.append("help: use " + "`" + d.fix["text"] + "`")
        elif d.expected is not None:
            exp = d.expected
            if "missing" in exp:
                lines.append("help: add " + ", ".join(f"`{f}`" for f in exp["missing"]))
            elif "fields" in exp:
                lines.append("help: expected one of " + ", ".join(f"`{f}`" for f in exp["fields"]))
            elif "type" in exp:
                lines.append(f"help: expected `{exp['type']}`")
            elif "refinements" in exp:
                lines.append(f"help: must satisfy {exp['refinements']}")
        for rel in d.related:
            rs = rel.get("span")
            if rs:
                lines.append(f"note: {rel.get('text', '')} at {rs.get('file')}:{rs.get('line')}:{rs.get('col')}")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)
