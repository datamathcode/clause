#!/usr/bin/env python3
"""Syntax highlighting for the site's code blocks (clause, json, sh).

Standard library only. ``highlight(code, lang)`` returns HTML: the text is
escaped and tokens are wrapped in ``<span class="tok-*">`` using the classes
styled in ``site/styles.css``: tok-k keyword, tok-t type/key, tok-s string,
tok-n number, tok-c comment, tok-f function/command, tok-p punctuation,
tok-o operator.
"""

from __future__ import annotations

import html
import re

CLAUSE_KEYWORDS = {
    "lang", "program", "opaque", "type", "record", "enum", "const", "rule",
    "export", "let", "if", "then", "else", "match", "try", "and", "or", "not",
    "true", "false",
}
CLAUSE_BUILTINS = {
    "len", "contains", "all", "any", "find", "filter", "map",
    "starts_with", "ends_with",
}

_CLAUSE_RE = re.compile(
    r"(?P<comment>//[^\n]*)"
    r'|(?P<string>"(?:\\.|[^"\\\n])*")'
    r"|(?P<number>\b\d+\b)"
    r"|(?P<ident>[A-Za-z_][A-Za-z0-9_]*)"
    r"|(?P<punct>[{}()\[\],;:.])"
    r"|(?P<op>->|==|!=|<=|>=|[<>+\-=|*])"
)

_JSON_RE = re.compile(
    r'(?P<key>"(?:\\.|[^"\\])*"(?=\s*:))'
    r'|(?P<string>"(?:\\.|[^"\\])*")'
    r"|(?P<number>-?\d+(?:\.\d+)?)"
    r"|(?P<lit>\btrue\b|\bfalse\b|\bnull\b)"
    r"|(?P<punct>[{}\[\],:])"
)


def _esc(text: str) -> str:
    return html.escape(text, quote=False)


def _span(cls: str | None, text: str) -> str:
    if not cls:
        return _esc(text)
    return f'<span class="{cls}">{_esc(text)}</span>'


def _run(code: str, pattern: re.Pattern, classify) -> str:
    out: list[str] = []
    pos = 0
    for m in pattern.finditer(code):
        if m.start() > pos:
            out.append(_esc(code[pos:m.start()]))
        pos = m.end()
        out.append(_span(classify(m.lastgroup, m.group(0)), m.group(0)))
    if pos < len(code):
        out.append(_esc(code[pos:]))
    return "".join(out)


def highlight_clause(code: str) -> str:
    def classify(kind: str, text: str) -> str | None:
        if kind == "comment":
            return "tok-c"
        if kind == "string":
            return "tok-s"
        if kind == "number":
            return "tok-n"
        if kind == "ident":
            if text in CLAUSE_KEYWORDS:
                return "tok-k"
            if text in CLAUSE_BUILTINS:
                return "tok-f"
            if text[0].isupper():
                return "tok-t"
            return None
        if kind == "punct":
            return "tok-p"
        return "tok-o"

    return _run(code, _CLAUSE_RE, classify)


def highlight_json(code: str) -> str:
    def classify(kind: str, text: str) -> str | None:
        return {
            "key": "tok-t",
            "string": "tok-s",
            "number": "tok-n",
            "lit": "tok-k",
            "punct": "tok-p",
        }[kind]

    return _run(code, _JSON_RE, classify)


def highlight_sh(code: str) -> str:
    out: list[str] = []
    i, n = 0, len(code)
    at_command = True
    while i < n:
        ch = code[i]
        if ch == "\n":
            out.append("\n")
            i += 1
            at_command = True
            continue
        if ch in " \t":
            j = i
            while j < n and code[j] in " \t":
                j += 1
            out.append(code[i:j])
            i = j
            continue
        if ch == "#":
            j = code.find("\n", i)
            j = n if j < 0 else j
            out.append(_span("tok-c", code[i:j]))
            i = j
            continue
        if ch in "'\"":
            quote, j = ch, i + 1
            while j < n:
                if code[j] == "\\" and quote == '"':
                    j += 2
                    continue
                if code[j] == quote:
                    j += 1
                    break
                j += 1
            out.append(_span("tok-s", code[i:j]))
            i = j
            at_command = False
            continue
        if code.startswith("\\\n", i):
            out.append("\\\n")
            i += 2
            continue
        if code.startswith("&&", i) or code.startswith("||", i):
            out.append(_span("tok-o", code[i:i + 2]))
            i += 2
            at_command = True
            continue
        if ch in "|;":
            out.append(_span("tok-o", ch))
            i += 1
            at_command = True
            continue
        word_re = re.match(r"[^\s|;&#]+", code[i:])
        word = word_re.group(0)
        i += len(word)
        if word.startswith("-"):
            out.append(_span("tok-k", word))
        elif at_command:
            out.append(_span("tok-f", word))
            at_command = False
        else:
            out.append(_esc(word))
    return "".join(out)


def highlight(code: str, lang: str) -> str:
    """Return HTML for ``code`` in ``lang`` (unknown languages are escaped)."""
    key = (lang or "").strip().lower()
    if key == "clause":
        return highlight_clause(code)
    if key in ("json", "jsonc"):
        return highlight_json(code)
    if key in ("sh", "bash", "shell", "console"):
        return highlight_sh(code)
    return _esc(code)
