"""Lexer. Tokens carry character indices into the source; spans are made later."""

from __future__ import annotations

from dataclasses import dataclass

from .diag import Diagnostic, DiagError

KEYWORDS = {
    "lang", "program", "type", "opaque", "record", "enum", "const", "rule", "export",
    "let", "if", "then", "else", "match", "try", "true", "false", "and", "or", "not",
}

TWO_CHAR = ("==", "!=", "<=", ">=", "=>")
ONE_CHAR = set("{}()[]<>,:;=.|+-")


@dataclass(frozen=True)
class Token:
    kind: str  # ident | kw | int | string | sym | doc | eof
    text: str
    start: int
    end: int


class Lexer:
    def __init__(self, source, text: str, start: int = 0, end: int | None = None) -> None:
        self.src = source
        self.text = text
        self.i = start
        self.end = len(text) if end is None else end
        if start == 0 and text.startswith("\ufeff"):
            self.i = 1

    def _err(self, at: int, code: str, msg: str) -> DiagError:
        return DiagError([Diagnostic(id=code, text=msg, span=self.src.span(at, at + 1))])

    def tokens(self) -> list[Token]:
        out: list[Token] = []
        text = self.text
        n = self.end
        while self.i < n:
            ch = text[self.i]
            if ch in " \t\r\n":
                self.i += 1
                continue
            if ch == "/" and text.startswith("//", self.i):
                doc = text.startswith("///", self.i)
                line_end = text.find("\n", self.i)
                if line_end == -1 or line_end > n:
                    line_end = n
                if doc:
                    out.append(Token("doc", text[self.i + 3:line_end].strip(), self.i, line_end))
                self.i = line_end
                continue
            if ch == '"':
                out.append(self._string())
                continue
            if ch.isdigit() and ch.isascii():
                out.append(self._number())
                continue
            if ch.isascii() and (ch.isalpha() or ch == "_"):
                start = self.i
                self.i += 1
                while self.i < n and text[self.i].isascii() and (
                        text[self.i].isalnum() or text[self.i] == "_"):
                    self.i += 1
                word = text[start:self.i]
                kind = "kw" if word in KEYWORDS else "ident"
                out.append(Token(kind, word, start, self.i))
                continue
            two = text[self.i:self.i + 2]
            if two in TWO_CHAR:
                out.append(Token("sym", two, self.i, self.i + 2))
                self.i += 2
                continue
            if ch in ONE_CHAR:
                out.append(Token("sym", ch, self.i, self.i + 1))
                self.i += 1
                continue
            raise self._err(self.i, "E1001", f"unexpected character {ch!r}")
        out.append(Token("eof", "", n, n))
        return out

    def _number(self) -> Token:
        start = self.i
        text = self.text
        while self.i < len(text) and text[self.i].isdigit() and text[self.i].isascii():
            self.i += 1
        if (self.i < len(text) and text[self.i].isascii()
                and (text[self.i].isalpha() or text[self.i] == "_")):
            raise self._err(start, "E1003", f"invalid number literal starting {text[start:self.i + 1]!r}")
        return Token("int", text[start:self.i], start, self.i)

    def _string(self) -> Token:
        start = self.i
        text = self.text
        n = self.end
        self.i += 1
        depth = 0
        while self.i < n:
            ch = text[self.i]
            if ch == "\\":
                self.i += 2
                continue
            if ch == '"' and depth == 0:
                self.i += 1
                return Token("string", text[start:self.i], start, self.i)
            if ch == "{":
                depth += 1
            elif ch == "}":
                if depth == 0:
                    raise self._err(self.i, "E1003", "unmatched `}` in string literal")
                depth -= 1
            elif ch == '"' and depth > 0:
                # a nested string inside an interpolation
                self.i += 1
                while self.i < n:
                    if text[self.i] == "\\":
                        self.i += 2
                        continue
                    if text[self.i] == '"':
                        break
                    self.i += 1
            elif ch == "\n" and depth == 0:
                raise self._err(self.i, "E1003", "unterminated string literal")
            self.i += 1
        raise self._err(start, "E1003", "unterminated string literal")


def lex(source, text: str, start: int = 0, end: int | None = None) -> list[Token]:
    return Lexer(source, text, start, end).tokens()
