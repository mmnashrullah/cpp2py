"""A recursive-descent parser for a useful subset of C++.

Parses into a small AST (see the ``Node`` dataclasses). On constructs the
parser does not understand, it raises :class:`ParseError` with a location —
the caller turns that into a ``# TODO`` comment in the output.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .tokenizer import Token, TokenKind


class ParseError(Exception):
    def __init__(self, msg: str, tok: Token) -> None:
        super().__init__(f"{msg} at {tok.line}:{tok.col}")
        self.msg = msg
        self.tok = tok


# ---------------------------------------------------------------------------
# AST nodes
# ---------------------------------------------------------------------------

@dataclass
class Node:
    pass


@dataclass
class Program(Node):
    decls: list[Node] = field(default_factory=list)


@dataclass
class Preprocessor(Node):
    text: str = ""


@dataclass
class UsingNamespace(Node):
    name: str = ""


@dataclass
class Typedef(Node):
    target: str = ""
    alias: str = ""


@dataclass
class ClassDecl(Node):
    kind: str = "class"                    # class / struct / union / enum
    name: str = ""
    bases: list[str] = field(default_factory=list)
    members: list[Node] = field(default_factory=list)


@dataclass
class FieldDecl(Node):
    type_text: str = ""
    name: str = ""
    init: Optional[str] = None             # rendered expression, or None


@dataclass
class FuncDecl(Node):
    return_type: str = ""
    name: str = ""
    params: list[tuple[str, str, Optional[str]]] = field(default_factory=list)
    body: Optional[list[Node]] = None
    is_static: bool = False
    is_const: bool = False
    is_constructor: bool = False
    is_destructor: bool = False
    is_operator: bool = False


@dataclass
class VarDecl(Node):
    type_text: str = ""
    name: str = ""
    init: Optional[str] = None


@dataclass
class ExprStmt(Node):
    text: str = ""


@dataclass
class Return(Node):
    value: Optional[str] = None


@dataclass
class If(Node):
    cond: str = ""
    then: list[Node] = field(default_factory=list)
    orelse: list[Node] = field(default_factory=list)


@dataclass
class For(Node):
    init: str = ""
    cond: str = ""
    incr: str = ""
    body: list[Node] = field(default_factory=list)


@dataclass
class ForRange(Node):
    var: str = ""
    iterable: str = ""
    body: list[Node] = field(default_factory=list)


@dataclass
class While(Node):
    cond: str = ""
    body: list[Node] = field(default_factory=list)


@dataclass
class DoWhile(Node):
    body: list[Node] = field(default_factory=list)
    cond: str = ""


@dataclass
class Switch(Node):
    subject: str = ""
    cases: list[tuple[Optional[str], list[Node]]] = field(default_factory=list)


@dataclass
class Try(Node):
    body: list[Node] = field(default_factory=list)
    catches: list[tuple[str, str, list[Node]]] = field(default_factory=list)  # (exc_type, var, body)
    finally_body: Optional[list[Node]] = None


@dataclass
class Throw(Node):
    text: str = ""


@dataclass
class Break(Node):
    pass


@dataclass
class Continue(Node):
    pass


@dataclass
class Comment(Node):
    text: str = ""


# ---------------------------------------------------------------------------
# Parser
# ---------------------------------------------------------------------------

class Parser:
    def __init__(self, tokens: list[Token]) -> None:
        self.tokens = tokens
        self.pos = 0
        self.known_classes: set[str] = set()

    # ---- token helpers ----
    def peek(self, k: int = 0) -> Token:
        idx = self.pos + k
        return self.tokens[idx] if idx < len(self.tokens) else self.tokens[-1]

    def advance(self) -> Token:
        tok = self.peek()
        if tok.kind != TokenKind.EOF:
            self.pos += 1
        return tok

    def at(self, *texts: str) -> bool:
        return self.peek().text in texts

    def at_kind(self, *kinds: TokenKind) -> bool:
        return self.peek().kind in kinds

    def expect(self, text: str) -> Token:
        tok = self.peek()
        if tok.text != text:
            raise ParseError(f"expected {text!r}, got {tok.text!r}", tok)
        return self.advance()

    def expect_kind(self, kind: TokenKind) -> Token:
        tok = self.peek()
        if tok.kind != kind:
            raise ParseError(f"expected {kind.name}, got {tok.text!r}", tok)
        return self.advance()

    # ---- top level ----
    def parse_program(self) -> Program:
        prog = Program()
        while not self.at_kind(TokenKind.EOF):
            if self.at_kind(TokenKind.PREPROCESSOR):
                prog.decls.append(Preprocessor(self.advance().text))
                continue
            if self.at("using"):
                prog.decls.append(self._parse_using())
                continue
            if self.at("namespace"):
                # Skip namespace content but keep it as a no-op marker
                self.advance()
                name = self.expect_kind(TokenKind.IDENT).text
                if self.at("{"):
                    self._skip_balanced_braces()
                else:
                    self.expect(";")
                prog.decls.append(Preprocessor(f"# namespace {name}"))
                continue
            try:
                decl = self._parse_declaration(top_level=True)
                if decl is not None:
                    prog.decls.append(decl)
            except ParseError as e:
                # Skip to end of statement and record as comment
                prog.decls.append(Comment(f"# parse error: {e.msg} at {e.tok.line}:{e.tok.col}"))
                self._recover()
        return prog

    def _recover(self) -> None:
        depth = 0
        while not self.at_kind(TokenKind.EOF):
            tok = self.peek()
            if tok.text == "{":
                depth += 1
            elif tok.text == "}":
                if depth == 0:
                    self.advance()
                    return
                depth -= 1
            elif tok.text == ";" and depth == 0:
                self.advance()
                return
            self.advance()

    def _skip_balanced_braces(self) -> None:
        self.expect("{")
        depth = 1
        while depth > 0 and not self.at_kind(TokenKind.EOF):
            tok = self.advance()
            if tok.text == "{":
                depth += 1
            elif tok.text == "}":
                depth -= 1

    # ---- using / typedef ----
    def _parse_using(self) -> Node:
        self.expect("using")
        if self.at("namespace"):
            self.advance()
            name = self.expect_kind(TokenKind.IDENT).text
            self.expect(";")
            return UsingNamespace(name)
        # using alias = type;
        alias = self.expect_kind(TokenKind.IDENT).text
        self.expect("=")
        target = self._collect_until(";")
        self.expect(";")
        return Typedef(target=target, alias=alias)

    # ---- declarations ----
    def _parse_declaration(self, top_level: bool = False) -> Optional[Node]:
        start = self.peek()

        # class / struct / union / enum
        if start.text in ("class", "struct", "union", "enum"):
            return self._parse_class_or_enum()

        # typedef
        if start.text == "typedef":
            self.advance()
            parts = []
            while not self.at(";") and not self.at_kind(TokenKind.EOF):
                parts.append(self.advance().text)
            self.expect(";")
            if len(parts) < 2:
                raise ParseError("malformed typedef", start)
            return Typedef(target=" ".join(parts[:-1]), alias=parts[-1])

        # template — skip and emit comment
        if start.text == "template":
            self.advance()
            if self.at("<"):
                depth = 0
                while not self.at_kind(TokenKind.EOF):
                    t = self.advance()
                    if t.text == "<":
                        depth += 1
                    elif t.text == ">":
                        depth -= 1
                        if depth == 0:
                            break
            return Comment("# template declaration (no Python equivalent)")

        # Distinguish function vs variable by scanning for '(' before ';' or '='
        save = self.pos
        type_tokens: list[str] = []
        while not self.at(";") and not self.at_kind(TokenKind.EOF):
            t = self.peek()
            if t.text == "(":
                break
            if t.text == "=":
                break
            if t.text == "{":
                break
            type_tokens.append(self.advance().text)

        # Function?  type ... name ( params ) [const] { body } or ;
        # OR constructor-style variable declaration:  ClassName name(args);
        if self.at("(") and type_tokens and type_tokens[-1] not in ("return", "sizeof"):
            # If the "return type" is a single token that names a known class,
            # and the "name" is a plain identifier, this is a variable
            # declaration like `Point p(1, 2);`, not a function prototype.
            if (
                len(type_tokens) == 2
                and type_tokens[0] in self.known_classes
                and type_tokens[1].isidentifier()
            ):
                self.pos = save
                return self._parse_variable(top_level)
            return self._parse_function(type_tokens)

        # Otherwise: variable declaration
        self.pos = save
        return self._parse_variable(top_level)

    def _parse_class_or_enum(self) -> Node:
        kind = self.advance().text
        # optional enum class / enum struct
        if kind == "enum" and self.at("class", "struct"):
            self.advance()
        name_tok = self.peek()
        name = name_tok.text if name_tok.kind == TokenKind.IDENT else ""
        if name:
            self.advance()
        bases: list[str] = []
        if self.at(":"):
            self.advance()
            while not self.at("{") and not self.at_kind(TokenKind.EOF):
                tok = self.advance()
                if tok.kind == TokenKind.IDENT:
                    bases.append(tok.text)
        if kind == "enum":
            if self.at("{"):
                self._skip_balanced_braces()
            if self.at(";"):
                self.advance()
            return ClassDecl(kind="enum", name=name, bases=[], members=[])
        self.expect("{")
        members: list[Node] = []
        while not self.at("}") and not self.at_kind(TokenKind.EOF):
            if self.at("public", "private", "protected"):
                self.advance()
                self.expect(":")
                continue
            try:
                m = self._parse_declaration(top_level=False)
                if m is not None:
                    members.append(m)
            except ParseError:
                self._recover()
                members.append(Comment("# parse error in class body"))
        self.expect("}")
        if self.at(";"):
            self.advance()
        result = ClassDecl(kind=kind, name=name, bases=bases, members=members)
        if name:
            self.known_classes.add(name)
        return result

    def _parse_function(self, type_tokens: list[str]) -> FuncDecl:
        # type_tokens is everything before '('; last one is the function name
        is_static = "static" in type_tokens
        is_const = False
        # name is last identifier token
        name = type_tokens[-1] if type_tokens else ""
        ret_parts = [t for t in type_tokens[:-1] if t not in ("static", "inline", "explicit", "virtual")]
        return_type = " ".join(ret_parts)

        is_constructor = False
        is_destructor = False
        is_operator = False
        if name.startswith("operator"):
            is_operator = True
        if name.startswith("~"):
            is_destructor = True

        # consume '(' params ')'
        self.expect("(")
        params = self._parse_params()
        self.expect(")")

        while self.at("const", "noexcept", "override", "final"):
            if self.advance().text == "const":
                is_const = True

        body: Optional[list[Node]] = None
        if self.at("{"):
            body = self._parse_block()
        elif self.at(";"):
            self.advance()
        else:
            raise ParseError("expected function body or ';'", self.peek())

        # Constructor detection: if we have a body and no return type, and the
        # name matches a known class, treat it as a constructor. Caller handles.
        if not return_type:
            is_constructor = True

        return FuncDecl(
            return_type=return_type,
            name=name,
            params=params,
            body=body,
            is_static=is_static,
            is_const=is_const,
            is_constructor=is_constructor,
            is_destructor=is_destructor,
            is_operator=is_operator,
        )

    def _parse_params(self) -> list[tuple[str, str, Optional[str]]]:
        params: list[tuple[str, str, Optional[str]]] = []
        if self.at(")"):
            return params
        if self.at("void") and self.peek(1).text == ")":
            self.advance()
            return params
        while True:
            # Collect type text and name
            type_parts: list[str] = []
            while not self.at(",") and not self.at(")") and not self.at_kind(TokenKind.EOF):
                tok = self.peek()
                if tok.kind == TokenKind.IDENT and self.peek(1).text in (",", ")", "="):
                    break
                if tok.text in ("const", "volatile"):
                    self.advance()
                    continue
                type_parts.append(self.advance().text)
            name = ""
            if self.at_kind(TokenKind.IDENT):
                name = self.advance().text
            default: Optional[str] = None
            if self.at("="):
                self.advance()
                default = self._collect_until(",", ")")
            params.append((" ".join(type_parts), name, default))
            if self.at(","):
                self.advance()
                continue
            break
        return params

    def _parse_variable(self, top_level: bool) -> Optional[Node]:
        # type [*|&] name [= expr | {init} | (args)] ;
        type_parts: list[str] = []
        while not self.at(";") and not self.at("=") and not self.at("{") and not self.at("(") and not self.at_kind(TokenKind.EOF):
            type_parts.append(self.advance().text)
        if not type_parts:
            raise ParseError("empty declaration", self.peek())
        name = type_parts[-1]
        type_text = _render_expr(type_parts[:-1])

        init: Optional[str] = None
        if self.at("="):
            self.advance()
            if self.at("{"):
                init = self._collect_brace_init()
            else:
                init = self._collect_until(";")
        elif self.at("{"):
            init = self._collect_brace_init()
        elif self.at("("):
            self.advance()
            args = self._collect_until(")")
            self.expect(")")
            init = f"{type_text.strip().split()[-1] if type_text.strip() else 'None'}({args})"
        self.expect(";")
        return VarDecl(type_text=type_text.strip(), name=name, init=init)

    def _collect_brace_init(self) -> str:
        """Collect `{...}` including nested braces, return as `[...]` list literal."""
        self.expect("{")
        parts: list[str] = ["["]
        depth = 1
        first = True
        while depth > 0 and not self.at_kind(TokenKind.EOF):
            tok = self.peek()
            if tok.text == "{":
                self.advance()
                depth += 1
                parts.append("[")
                first = False
            elif tok.text == "}":
                self.advance()
                depth -= 1
                if depth == 0:
                    parts.append("]")
                else:
                    parts.append("]")
                first = False
            elif tok.text == ",":
                self.advance()
                parts.append(", ")
                first = True
            else:
                if not first:
                    parts.append(" ")
                parts.append(self.advance().text)
                first = False
        return "".join(parts)

    # ---- blocks / statements ----
    def _parse_block(self) -> list[Node]:
        self.expect("{")
        stmts: list[Node] = []
        while not self.at("}") and not self.at_kind(TokenKind.EOF):
            s = self._parse_statement()
            if s is not None:
                stmts.append(s)
        self.expect("}")
        return stmts

    def _parse_statement(self) -> Optional[Node]:
        tok = self.peek()

        if tok.kind == TokenKind.PREPROCESSOR:
            self.advance()
            return Preprocessor(tok.text)

        if tok.text == "{":
            return self._parse_block()  # nested block, caller wraps

        if tok.text == "if":
            return self._parse_if()
        if tok.text == "for":
            return self._parse_for()
        if tok.text == "while":
            return self._parse_while()
        if tok.text == "do":
            return self._parse_do_while()
        if tok.text == "switch":
            return self._parse_switch()
        if tok.text == "try":
            return self._parse_try()
        if tok.text == "return":
            self.advance()
            if self.at(";"):
                self.advance()
                return Return(None)
            val = self._collect_until(";")
            self.expect(";")
            return Return(val)
        if tok.text == "break":
            self.advance()
            self.expect(";")
            return Break()
        if tok.text == "continue":
            self.advance()
            self.expect(";")
            return Continue()
        if tok.text == "throw":
            self.advance()
            val = self._collect_until(";")
            self.expect(";")
            return Throw(val)
        if tok.text == "delete":
            self.advance()
            if self.at("["):
                self.advance()
                self.expect("]")
            val = self._collect_until(";")
            self.expect(";")
            return ExprStmt(f"del {val}")
        if tok.text == "using":
            return self._parse_using()
        if tok.text in ("class", "struct", "union", "enum", "typedef", "template"):
            return self._parse_declaration(top_level=False)

        # Try declaration vs expression: scan ahead for a type-like shape.
        if self._looks_like_declaration():
            return self._parse_declaration(top_level=False)

        # Expression statement
        text = self._collect_until(";")
        self.expect(";")
        return ExprStmt(text)

    def _looks_like_declaration(self) -> bool:
        """Heuristic: keyword type, two identifiers in a row, or std::-qualified."""
        first = self.peek()
        second = self.peek(1)
        third = self.peek(2)
        # std::-qualified type (excluding stream objects)
        if first.text == "std" and second.text == "::":
            if third.text in ("cout", "cin", "cerr", "clog", "endl", "flush"):
                return False
            return True
        if first.text in ("int", "float", "double", "char", "bool", "long", "short",
                          "unsigned", "signed", "auto", "void", "size_t", "const",
                          "static", "struct", "class", "string", "vector", "map",
                          "set", "pair", "queue", "stack", "deque", "list",
                          "unique_ptr", "shared_ptr", "weak_ptr", "wstring"):
            return True
        if first.kind == TokenKind.IDENT and second.kind == TokenKind.IDENT:
            return True
        return False

    def _parse_if(self) -> Node:
        self.expect("if")
        self.expect("(")
        cond = self._collect_until(")")
        self.expect(")")
        then = self._parse_statement_or_block()
        orelse: list[Node] = []
        if self.at("else"):
            self.advance()
            if self.at("if"):
                orelse = [self._parse_if()]
            else:
                orelse = self._parse_statement_or_block()
        return If(cond=cond, then=then, orelse=orelse)

    def _parse_for(self) -> Node:
        self.expect("for")
        self.expect("(")
        header_tokens: list[str] = []
        depth = 0
        while not self.at_kind(TokenKind.EOF):
            tok = self.peek()
            if depth == 0 and tok.text == ")":
                break
            if tok.text == "(":
                depth += 1
            elif tok.text == ")":
                depth -= 1
            header_tokens.append(self.advance().text)
        self.expect(")")

        header = _render_expr(header_tokens)

        # Iterator:  auto it = v.begin(); it != v.end(); ++it
        import re as _re
        m = _re.match(
            r"(?:auto|[\w:<>,\s\*&]+?)\s+(\w+)\s*=\s*(\w+)\.begin\s*\(\s*\)\s*;"
            r"\s*\1\s*!=\s*\2\.end\s*\(\s*\)\s*;\s*(?:\+\+\s*\1|\1\s*\+\+)\s*$",
            header,
        )
        if m:
            var, coll = m.groups()
            body = self._parse_statement_or_block()
            return ForRange(var=var, iterable=coll, body=body)
        m = _re.match(
            r"(?:auto|[\w:<>,\s\*&]+?)\s+(\w+)\s*=\s*(\w+)\.rbegin\s*\(\s*\)\s*;"
            r"\s*\1\s*!=\s*\2\.rend\s*\(\s*\)\s*;\s*(?:\+\+\s*\1|\1\s*\+\+)\s*$",
            header,
        )
        if m:
            var, coll = m.groups()
            body = self._parse_statement_or_block()
            return ForRange(var=var, iterable=f"reversed({coll})", body=body)

        # Range-for:  for (T x : iterable)
        if ":" in header_tokens and ";" not in header_tokens:
            colon_idx = header_tokens.index(":")
            var = header_tokens[colon_idx - 1]
            iterable = " ".join(header_tokens[colon_idx + 1:])
            body = self._parse_statement_or_block()
            return ForRange(var=var, iterable=iterable, body=body)

        # Classic for: split on ';'
        parts = header.split(";")
        if len(parts) == 3:
            init, cond, incr = (p.strip() for p in parts)
        else:
            init = cond = incr = ""
        body = self._parse_statement_or_block()
        return For(init=init, cond=cond, incr=incr, body=body)

    def _parse_while(self) -> Node:
        self.expect("while")
        self.expect("(")
        cond = self._collect_until(")")
        self.expect(")")
        body = self._parse_statement_or_block()
        return While(cond=cond, body=body)

    def _parse_do_while(self) -> Node:
        self.expect("do")
        body = self._parse_statement_or_block()
        self.expect("while")
        self.expect("(")
        cond = self._collect_until(")")
        self.expect(")")
        self.expect(";")
        return DoWhile(body=body, cond=cond)

    def _parse_switch(self) -> Node:
        self.expect("switch")
        self.expect("(")
        subject = self._collect_until(")")
        self.expect(")")
        self.expect("{")
        cases: list[tuple[Optional[str], list[Node]]] = []
        while not self.at("}") and not self.at_kind(TokenKind.EOF):
            if self.at("case"):
                self.advance()
                label = self._collect_until(":")
                self.expect(":")
                body: list[Node] = []
                while not self.at("case", "default", "}") and not self.at_kind(TokenKind.EOF):
                    s = self._parse_statement()
                    if s is not None:
                        body.append(s)
                cases.append((label, body))
            elif self.at("default"):
                self.advance()
                self.expect(":")
                body = []
                while not self.at("case", "}") and not self.at_kind(TokenKind.EOF):
                    s = self._parse_statement()
                    if s is not None:
                        body.append(s)
                cases.append((None, body))
            else:
                self.advance()
        self.expect("}")
        return Switch(subject=subject, cases=cases)

    def _parse_try(self) -> Node:
        self.expect("try")
        body = self._parse_block()
        catches: list[tuple[str, str, list[Node]]] = []
        while self.at("catch"):
            self.advance()
            self.expect("(")
            spec_tokens: list[str] = []
            while not self.at(")") and not self.at_kind(TokenKind.EOF):
                spec_tokens.append(self.advance().text)
            self.expect(")")
            # Filter out qualifiers and reference markers.
            words = [w for w in spec_tokens if w not in ("const", "&", "*")]
            if len(words) >= 2:
                var = words[-1]
                exc_type = _render_expr(words[:-1])
            elif words:
                var = ""
                exc_type = words[0]
            else:
                var = ""
                exc_type = "Exception"
            cbody = self._parse_block()
            catches.append((exc_type, var, cbody))
        return Try(body=body, catches=catches)

    def _parse_statement_or_block(self) -> list[Node]:
        if self.at("{"):
            return self._parse_block()
        s = self._parse_statement()
        return [s] if s is not None else []

    def _collect_until(self, *terminators: str) -> str:
        """Collect tokens into a space-joined string until a terminator at depth 0."""
        parts: list[str] = []
        depth = 0
        while not self.at_kind(TokenKind.EOF):
            tok = self.peek()
            if depth == 0 and tok.text in terminators:
                break
            if tok.text in ("(", "[", "{"):
                depth += 1
            elif tok.text in (")", "]", "}"):
                if depth > 0:
                    depth -= 1
                # Do not go negative — avoids runaway consumption on stray closers.
            parts.append(self.advance().text)
        return _render_expr(parts)


def _render_expr(parts: list[str]) -> str:
    """Join token texts with sensible spacing."""
    if not parts:
        return ""
    out = [parts[0]]
    for prev, cur in zip(parts, parts[1:]):
        no_space_before = cur in (")", "]", ",", ";", ".", "::", "->", "++", "--", "(")
        no_space_after_prev = prev in ("(", "[", ".", "::", "->", "!", "~")
        if no_space_before or no_space_after_prev:
            out.append(cur)
        else:
            out.append(" " + cur)
    return "".join(out)


def parse(tokens: list[Token]) -> Program:
    return Parser(tokens).parse_program()
