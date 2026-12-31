"""Recursive-descent parser for the grammar in the design doc §5.3."""

from __future__ import annotations

from typing import Any

from . import ast
from .diag import Diagnostic, DiagError
from .lexer import Token, lex

CMP_OPS = {"==", "!=", "<", "<=", ">", ">="}
ESCAPES = {'"': '"', "\\": "\\", "n": "\n", "t": "\t", "{": "{", "}": "}"}
SUPPORTED_LANG = {1, 2}


def _span_of(src, left, right):
    return src.span(left.span.cs, right.span.ce)


class Parser:
    def __init__(self, src, tokens: list[Token]) -> None:
        self.src = src
        self.toks = tokens
        self.i = 0
        self.pending_docs: list[str] = []
        self.text = src.text
        self._no_ctor = 0  # >0 while parsing a match scrutinee: a bare `{` opens the arms
        self.lang = 1

    # -- token helpers ------------------------------------------------------

    def _skip_docs(self) -> None:
        while self.toks[self.i].kind == "doc":
            self.pending_docs.append(self.toks[self.i].text)
            self.i += 1

    def peek(self, offset: int = 0) -> Token:
        self._skip_docs()
        j = self.i + offset
        return self.toks[j] if j < len(self.toks) else self.toks[-1]

    def next(self) -> Token:
        self._skip_docs()
        tok = self.toks[self.i]
        if tok.kind != "eof":
            self.i += 1
        return tok

    def at_sym(self, *syms: str) -> bool:
        tok = self.peek()
        return tok.kind == "sym" and tok.text in syms

    def at_kw(self, *kws: str) -> bool:
        tok = self.peek()
        return tok.kind == "kw" and tok.text in kws

    def err(self, tok: Token, msg: str, code: str = "E1001") -> DiagError:
        return DiagError([Diagnostic(id=code, text=msg, span=self.src.span(tok.start, tok.end))])

    def expect_sym(self, sym: str) -> Token:
        if not self.at_sym(sym):
            got = self.peek()
            raise self.err(got, f"expected `{sym}`, found `{got.text or 'end of file'}`")
        return self.next()

    def expect_kw(self, kw: str) -> Token:
        if not self.at_kw(kw):
            got = self.peek()
            raise self.err(got, f"expected `{kw}`, found `{got.text or 'end of file'}`")
        return self.next()

    def expect_ident(self, what: str = "identifier") -> Token:
        tok = self.peek()
        if tok.kind != "ident":
            raise self.err(tok, f"expected {what}, found `{tok.text or 'end of file'}`")
        return self.next()

    def span(self, start_tok: Token, end_tok: Token | None = None):
        if end_tok is None:
            end_tok = self.toks[self.i - 1] if self.i > 0 else start_tok
        return self.src.span(start_tok.start, max(start_tok.end, end_tok.end))

    # -- file ---------------------------------------------------------------

    def parse_file(self) -> ast.Program:
        first = self.peek()
        if not self.at_kw("lang"):
            raise self.err(first, "a program starts with `lang 1`")
        self.next()
        ver = self.peek()
        if ver.kind != "int":
            raise self.err(ver, "expected a grammar version number after `lang`")
        self.next()
        n = int(ver.text)
        if n not in SUPPORTED_LANG:
            raise self.err(
                ver,
                f"this file declares `lang {n}`; this compiler implements lang "
                f"{', '.join(str(v) for v in sorted(SUPPORTED_LANG))}",
                code="E1002",
            )
        self.lang = n
        self.expect_kw("program")
        name = self.expect_ident("program name")
        decls = []
        while self.peek().kind != "eof":
            decls.append(self.parse_decl())
        return ast.Program(name=name.text, decls=decls, lang=n,
                           span=self.src.span(first.start, self.peek().end),
                           name_span=self.src.span(name.start, name.end))

    # -- declarations -------------------------------------------------------

    def parse_decl(self):
        doc = "\n".join(self.pending_docs) if self.pending_docs else None
        self.pending_docs = []
        if self.at_kw("opaque"):
            self.next()
            d = self.parse_type_decl(opaque=True)
        elif self.at_kw("type"):
            d = self.parse_type_decl(opaque=False)
        elif self.at_kw("record"):
            d = self.parse_record_decl()
        elif self.at_kw("enum"):
            d = self.parse_enum_decl()
        elif self.at_kw("const"):
            d = self.parse_const_decl()
        elif self.at_kw("export"):
            self.next()
            d = self.parse_rule_decl(exported=True)
        elif self.at_kw("rule"):
            d = self.parse_rule_decl(exported=False)
        else:
            tok = self.peek()
            raise self.err(tok, f"expected a declaration, found `{tok.text or 'end of file'}`")
        d.doc = doc
        return d

    def parse_type_decl(self, opaque: bool):
        start = self.next()  # `type`
        name = self.expect_ident("type name")
        self.expect_sym("=")
        base = self.parse_type()
        end = self.expect_sym(";")
        return ast.TypeDecl(name=name.text, base=base, opaque=opaque,
                            span=self.span(start, end))

    def parse_record_decl(self):
        start = self.next()  # record
        name = self.expect_ident("record name")
        fields, _ = self.parse_field_block()
        return ast.RecordDecl(name=name.text, fields=fields, span=self.span(start))

    def parse_enum_decl(self):
        start = self.next()  # enum
        name = self.expect_ident("enum name")
        self.expect_sym("{")
        variants = []
        while not self.at_sym("}"):
            vtok = self.expect_ident("variant name")
            fields: list[ast.Field] = []
            if self.at_sym("{"):
                fields, _ = self.parse_field_block()
            variants.append(ast.Variant(name=vtok.text, fields=fields, span=self.span(vtok)))
            if self.at_sym(","):
                self.next()
                continue
            break
        end = self.expect_sym("}")
        return ast.EnumDecl(name=name.text, variants=variants, span=self.span(start, end))

    def parse_field_block(self):
        self.expect_sym("{")
        fields = []
        while not self.at_sym("}"):
            ftok = self.expect_ident("field name")
            self.expect_sym(":")
            ftype = self.parse_type()
            if self.at_sym("="):
                raise self.err(self.peek(),
                               f"no default field value: `{ftok.text}` is declared as "
                               "`name: Type`; pass the field at every construction")
            fields.append(ast.Field(name=ftok.text, type=ftype, span=self.span(ftok)))
            if self.at_sym(","):
                self.next()
                continue
            break
        end = self.expect_sym("}")
        return fields, end

    def parse_const_decl(self):
        start = self.next()  # const
        name = self.expect_ident("constant name")
        self.expect_sym(":")
        ty = self.parse_type()
        self.expect_sym("=")
        expr = self.parse_expr()
        end = self.expect_sym(";")
        return ast.ConstDecl(name=name.text, type=ty, expr=expr, span=self.span(start, end))

    def parse_rule_decl(self, exported: bool):
        start = self.next()  # rule
        name = self.expect_ident("rule name")
        self.expect_sym("(")
        params = []
        while not self.at_sym(")"):
            ptok = self.expect_ident("parameter name")
            self.expect_sym(":")
            ptype = self.parse_type()
            params.append(ast.Param(name=ptok.text, type=ptype, span=self.span(ptok)))
            if self.at_sym(","):
                self.next()
                continue
            break
        self.expect_sym(")")
        self.expect_sym(":")
        ret = self.parse_type()
        effects: list[str] = []
        if self.at_sym("["):
            if self.lang < 2:
                raise self.err(self.peek(), "an effect row needs `lang 2`", code="E1005")
            self.next()
            while not self.at_sym("]"):
                etok = self.expect_ident("effect name")
                effects.append(etok.text)
                if self.at_sym(","):
                    self.next()
                    continue
                break
            self.expect_sym("]")
        self.expect_sym("=")
        body = self.parse_expr()
        end = self.expect_sym(";")
        return ast.RuleDecl(name=name.text, params=params, ret=ret, body=body,
                            exported=exported, effects=effects,
                            span=self.span(start, end))

    # -- types --------------------------------------------------------------

    def parse_type(self) -> ast.TypeRef:
        tok = self.peek()
        if tok.kind != "ident":
            raise self.err(tok, f"expected a type, found `{tok.text or 'end of file'}`")
        self.next()
        if self.at_sym(".") and self.peek(1).kind == "ident":
            variant = self.peek(1)
            raise self.err(self.peek(),
                           f"`{tok.text}.{variant.text}` is a variant, not a type: "
                           f"use `{tok.text}` and `match` on `{variant.text}`")
        args: list[ast.TypeRef] = []
        if self.at_sym("<"):
            self.next()
            while True:
                args.append(self.parse_type())
                if self.at_sym(","):
                    self.next()
                    continue
                break
            self.expect_sym(">")
        refine: list[tuple[str, Any]] = []
        while self.at_sym("("):
            self.next()
            while True:
                key = self.expect_ident("refinement name")
                value: Any = True
                if self.at_sym(":"):
                    self.next()
                    value = self.parse_literal_value()
                refine.append((key.text, value))
                if self.at_sym(","):
                    self.next()
                    continue
                break
            self.expect_sym(")")
        return ast.TypeRef(name=tok.text, args=args, refine=refine, span=self.span(tok))

    def parse_literal_value(self) -> Any:
        tok = self.peek()
        if tok.kind == "int":
            self.next()
            return int(tok.text)
        if tok.kind == "string":
            self.next()
            return self._decode_plain_string(tok)
        if tok.kind == "kw" and tok.text in ("true", "false"):
            self.next()
            return tok.text == "true"
        raise self.err(tok, f"expected a literal, found `{tok.text or 'end of file'}`")

    def _decode_plain_string(self, tok: Token) -> str:
        out = []
        i = tok.start + 1
        end = tok.end - 1
        while i < end:
            ch = self.text[i]
            if ch == "\\" and i + 1 < end:
                esc = self.text[i + 1]
                if esc not in ESCAPES:
                    raise self.err(tok, f"unknown escape `\\{esc}`", code="E1003")
                out.append(ESCAPES[esc])
                i += 2
                continue
            if ch == "{":
                raise self.err(tok, "interpolation is not allowed in a type literal", code="E1003")
            out.append(ch)
            i += 1
        return "".join(out)

    # -- expressions --------------------------------------------------------

    def parse_expr(self) -> ast.Expr:
        if self.at_kw("if"):
            return self.parse_if()
        if self.at_kw("match"):
            return self.parse_match()
        if self.at_sym("{"):
            return self.parse_block()
        return self.parse_or()

    def parse_if(self) -> ast.Expr:
        start = self.next()  # if
        cond = self.parse_expr()
        self.expect_kw("then")
        then = self.parse_expr()
        self.expect_kw("else")
        other = self.parse_expr()
        return ast.If(cond=cond, then=then, other=other, span=self.span(start))

    def parse_match(self) -> ast.Expr:
        start = self.next()  # match
        self._no_ctor += 1
        try:
            scrut = self.parse_expr()
        finally:
            self._no_ctor -= 1
        self.expect_sym("{")
        arms = []
        while not self.at_sym("}"):
            pstart = self.peek()
            pat = self.parse_pattern()
            self.expect_sym("=>")
            body = self.parse_expr()
            arms.append(ast.Arm(pattern=pat, body=body, span=self.span(pstart)))
            if self.at_sym(","):
                self.next()
                continue
            if self.at_sym("}"):
                break
            if self.toks[self.i - 1].text == "}":
                continue  # a brace-terminated arm body needs no comma
            raise self.err(self.peek(), "expected `,` between match arms")
        end = self.expect_sym("}")
        return ast.Match(scrutinee=scrut, arms=arms, span=self.span(start, end))

    def parse_pattern(self) -> ast.Pattern:
        tok = self.peek()
        if tok.kind == "ident" and tok.text == "_":
            self.next()
            return ast.WildPat(span=self.src.span(tok.start, tok.end))
        if tok.kind == "kw" and tok.text in ("true", "false"):
            self.next()
            return ast.BoolPat(value=tok.text == "true",
                               span=self.src.span(tok.start, tok.end))
        if tok.kind == "ident":
            self.next()
            if self.at_sym("{"):
                self.next()
                pids = []
                while not self.at_sym("}"):
                    ftok = self.expect_ident("field name")
                    fspan = self.src.span(ftok.start, ftok.end)
                    if self.at_sym(":"):
                        self.next()
                        sub = self.parse_pattern()
                    else:
                        sub = ast.VarPat(name=ftok.text, span=fspan)
                    pids.append((ftok.text, sub, fspan))
                    if self.at_sym(","):
                        self.next()
                        continue
                    break
                self.expect_sym("}")
                return ast.CtorPat(name=tok.text, pids=pids, span=self.span(tok))
            return ast.VarPat(name=tok.text, span=self.src.span(tok.start, tok.end))
        if tok.kind in ("string", "int"):
            raise self.err(tok, "a literal is not a pattern: `match` takes an enum, "
                                "`Option` or `Bool`; compare a `Text` or `Int` with `if`")
        raise self.err(tok, f"expected a pattern, found `{tok.text or 'end of file'}`")

    def parse_block(self) -> ast.Expr:
        start = self.expect_sym("{")
        stmts: list[ast.LetStmt] = []
        while self.at_kw("let"):
            ltok = self.next()
            name = self.expect_ident("binding name")
            ty = None
            if self.at_sym(":"):
                self.next()
                ty = self.parse_type()
            self.expect_sym("=")
            expr = self.parse_expr()
            self.expect_sym(";")
            stmts.append(ast.LetStmt(name=name.text, type=ty, expr=expr, span=self.span(ltok)))
        body = self.parse_expr()
        if self.at_sym(";"):
            self.next()  # a trailing `;` after the block's last expression is tolerated
        end = self.expect_sym("}")
        return ast.Block(stmts=stmts, expr=body, span=self.span(start, end))

    def parse_or(self) -> ast.Expr:
        left = self.parse_and()
        while self.at_kw("or"):
            self.next()
            right = self.parse_and()
            left = ast.Binary(op="or", left=left, right=right, span=_span_of(self.src, left, right))
        return left

    def parse_and(self) -> ast.Expr:
        left = self.parse_unary()
        while self.at_kw("and"):
            self.next()
            right = self.parse_unary()
            left = ast.Binary(op="and", left=left, right=right, span=_span_of(self.src, left, right))
        return left

    def parse_unary(self) -> ast.Expr:
        if self.at_kw("not"):
            tok = self.next()
            operand = self.parse_unary()
            return ast.Unary(op="not", operand=operand,
                             span=self.src.span(tok.start, operand.span.ce))
        return self.parse_cmp()

    def parse_cmp(self) -> ast.Expr:
        left = self.parse_add()
        tok = self.peek()
        if tok.kind == "sym" and tok.text in CMP_OPS:
            op = self.next()
            right = self.parse_add()
            node = ast.Binary(op=op.text, left=left, right=right,
                              span=_span_of(self.src, left, right))
            nxt = self.peek()
            if nxt.kind == "sym" and nxt.text in CMP_OPS:
                raise self.err(nxt, "comparisons do not chain; parenthesise them", code="E1004")
            return node
        return left

    def parse_add(self) -> ast.Expr:
        left = self.parse_neg()
        while self.at_sym("+", "-"):
            op = self.next()
            right = self.parse_neg()
            left = ast.Binary(op=op.text, left=left, right=right, span=_span_of(self.src, left, right))
        return left

    def parse_neg(self) -> ast.Expr:
        if self.at_sym("-"):
            tok = self.next()
            operand = self.parse_neg()
            return ast.Unary(op="-", operand=operand,
                             span=self.src.span(tok.start, operand.span.ce))
        return self.parse_postfix()

    def parse_postfix(self) -> ast.Expr:
        expr = self.parse_atom()
        while self.at_sym("."):
            self.next()
            name = self.expect_ident("field name")
            expr = ast.FieldAccess(obj=expr, name=name.text,
                                   span=self.src.span(expr.span.cs, name.end))
        return expr

    def parse_atom(self) -> ast.Expr:
        tok = self.peek()
        if tok.kind == "int":
            self.next()
            return ast.IntLit(value=int(tok.text), span=self.src.span(tok.start, tok.end))
        if tok.kind == "string":
            self.next()
            return self.parse_string_literal(tok)
        if tok.kind == "kw" and tok.text in ("true", "false"):
            self.next()
            return ast.BoolLit(value=tok.text == "true", span=self.src.span(tok.start, tok.end))
        if tok.kind == "sym" and tok.text == "[":
            self.next()
            items = []
            while not self.at_sym("]"):
                items.append(self.parse_expr())
                if self.at_sym(","):
                    self.next()
                    continue
                break
            end = self.expect_sym("]")
            return ast.ListLit(items=items, span=self.span(tok, end))
        if tok.kind == "sym" and tok.text == "(":
            self.next()
            saved = self._no_ctor
            self._no_ctor = 0
            inner = self.parse_expr()
            self._no_ctor = saved
            self.expect_sym(")")
            return inner
        if tok.kind == "kw" and tok.text == "try":
            self.next()
            name = self.expect_ident("brand name")
            self.expect_sym("(")
            arg = self.parse_expr()
            end = self.expect_sym(")")
            return ast.TryBrand(name=name.text, arg=arg, span=self.span(tok, end))
        if tok.kind == "sym" and tok.text == "|":
            self.next()
            first = self.expect_ident("parameter name")
            if self.at_sym(":"):
                raise self.err(self.peek(), "a lambda parameter takes no type: `|x| expr`")
            params = [first.text]
            while self.at_sym(","):
                self.next()
                pname = self.expect_ident("parameter name")
                if self.at_sym(":"):
                    raise self.err(self.peek(), "a lambda parameter takes no type: `|x| expr`")
                params.append(pname.text)
            self.expect_sym("|")
            body = self.parse_expr()
            return ast.Lambda(params=params, body=body, span=self.span(tok))
        if tok.kind == "ident":
            self.next()
            if tok.text == "_":
                return ast.Hole(span=self.src.span(tok.start, tok.end))
            if self.at_sym("{") and not self._no_ctor:
                self.next()
                inits = []
                while not self.at_sym("}"):
                    ftok = self.expect_ident("field name")
                    self.expect_sym(":")
                    val = self.parse_expr()
                    inits.append((ftok.text, val, self.src.span(ftok.start, ftok.end)))
                    if self.at_sym(","):
                        self.next()
                        continue
                    break
                end = self.expect_sym("}")
                return ast.Ctor(name=tok.text, inits=inits, span=self.span(tok, end))
            if self.at_sym("("):
                self.next()
                args = []
                while not self.at_sym(")"):
                    args.append(self.parse_expr())
                    if self.at_sym(","):
                        self.next()
                        continue
                    break
                end = self.expect_sym(")")
                return ast.Call(name=tok.text, args=args, span=self.span(tok, end))
            return ast.NameRef(name=tok.text, span=self.src.span(tok.start, tok.end))
        if tok.kind == "kw" and tok.text == "let":
            raise self.err(tok, "`let` is only inside a block: `{ let x: T = e; ...; body }`")
        raise self.err(tok, f"expected an expression, found `{tok.text or 'end of file'}`")

    def parse_string_literal(self, tok: Token) -> ast.TextLit:
        end = tok.end - 1
        i = tok.start + 1
        parts: list[Any] = []
        buf: list[str] = []
        while i < end:
            ch = self.text[i]
            if ch == "\\":
                if i + 1 >= end:
                    raise self.err(tok, "unterminated escape", code="E1003")
                esc = self.text[i + 1]
                if esc not in ESCAPES:
                    raise self.err(tok, f"unknown escape `\\{esc}`", code="E1003")
                buf.append(ESCAPES[esc])
                i += 2
                continue
            if ch == "{":
                if buf:
                    parts.append("".join(buf))
                    buf = []
                j = self._match_brace(i, end, tok)
                sub = Parser(self.src, lex(self.src, self.text, i + 1, j))
                expr = sub.parse_expr()
                if sub.peek().kind != "eof":
                    raise sub.err(sub.peek(), "unexpected token in interpolation")
                parts.append(expr)
                i = j + 1
                continue
            buf.append(ch)
            i += 1
        if buf:
            parts.append("".join(buf))
        return ast.TextLit(parts=parts, span=self.src.span(tok.start, tok.end))

    def _match_brace(self, i: int, end: int, tok: Token) -> int:
        depth = 0
        j = i
        while j < end:
            ch = self.text[j]
            if ch == '"':
                j += 1
                while j < end:
                    if self.text[j] == "\\":
                        j += 2
                        continue
                    if self.text[j] == '"':
                        break
                    j += 1
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return j
            j += 1
        raise self.err(tok, "unterminated interpolation", code="E1003")


def parse(src) -> ast.Program:
    tokens = lex(src, src.text)
    return Parser(src, tokens).parse_file()
