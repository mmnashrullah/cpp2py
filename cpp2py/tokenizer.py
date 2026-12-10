"""A small C++ lexer.

Produces a flat list of :class:`Token` objects. Not a full C++ lexer — no
template angle-bracket disambiguation, no `>>` splitting, no trigraphs — but
enough to tokenize tutorial-level and algorithmic C++ correctly.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum, auto


class TokenKind(Enum):
    KEYWORD = auto()
    IDENT = auto()
    INT = auto()
    FLOAT = auto()
    STRING = auto()
    CHAR = auto()
    OP = auto()
    PUNCT = auto()
    PREPROCESSOR = auto()
    EOF = auto()


KEYWORDS = {
    "alignas", "alignof", "and", "and_eq", "asm", "auto", "bitand", "bitor",
    "bool", "break", "case", "catch", "char", "char16_t", "char32_t", "class",
    "compl", "const", "constexpr", "const_cast", "continue", "decltype",
    "default", "delete", "do", "double", "dynamic_cast", "else", "enum",
    "explicit", "export", "extern", "false", "float", "for", "friend", "goto",
    "if", "inline", "int", "long", "mutable", "namespace", "new", "noexcept",
    "not", "not_eq", "nullptr", "operator", "or", "or_eq", "private",
    "protected", "public", "register", "reinterpret_cast", "return", "short",
    "signed", "sizeof", "static", "static_assert", "static_cast", "struct",
    "switch", "template", "this", "thread_local", "throw", "true", "try",
    "typedef", "typeid", "typename", "union", "unsigned", "using", "virtual",
    "void", "volatile", "wchar_t", "while", "xor", "xor_eq",
}

# Two-char and three-char operators, longest first.
OPS = [
    "<<=", ">>=", "...", "->*", "->", "++", "--", "<<", ">>", "<=", ">=",
    "==", "!=", "&&", "||", "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=",
    "::", ".*",
    "+", "-", "*", "/", "%", "&", "|", "^", "~", "!", "=", "<", ">", "?",
    ":", ".", "(", ")", "[", "]", "{", "}", ",", ";",
]

PUNCT = {"(", ")", "[", "]", "{", "}", ",", ";", ":", "?", "."}


@dataclass
class Token:
    kind: TokenKind
    text: str
    line: int
    col: int

    def __repr__(self) -> str:
        return f"Token({self.kind.name}, {self.text!r}, {self.line}:{self.col})"


class TokenizeError(Exception):
    pass


_IDENT_RE = re.compile(r"[A-Za-z_]\w*")
_INT_RE = re.compile(r"(?:0[xX][0-9a-fA-F]+|0[0-7]*|[1-9]\d*)[uUlL]*")
_FLOAT_RE = re.compile(
    r"(?:\d+\.\d*|\.\d+)(?:[eE][+-]?\d+)?[fFlL]?"
    r"|\d+[eE][+-]?\d+[fFlL]?"
)


def tokenize(code: str) -> list[Token]:
    """Tokenize C++ source. Comments become ``PREPROCESSOR`` tokens with
    text ``# comment`` so downstream code can ignore them uniformly."""
    tokens: list[Token] = []
    i, n = 0, len(code)
    line, col = 1, 1

    def advance(k: int = 1) -> None:
        nonlocal i, col, line
        for _ in range(k):
            if i < n and code[i] == "\n":
                line += 1
                col = 1
            else:
                col += 1
            i += 1

    while i < n:
        c = code[i]

        # Whitespace
        if c in " \t\r\n":
            advance()
            continue

        # Preprocessor: consume whole logical line (support line continuation)
        if c == "#":
            start_line, start_col = line, col
            buf = []
            while i < n:
                ch = code[i]
                buf.append(ch)
                if ch == "\n":
                    # Check line continuation
                    if len(buf) >= 2 and buf[-2] == "\\":
                        advance()
                        continue
                    advance()
                    break
                advance()
            tokens.append(Token(TokenKind.PREPROCESSOR, "".join(buf).rstrip("\n"), start_line, start_col))
            continue

        # Line comment
        if c == "/" and i + 1 < n and code[i + 1] == "/":
            while i < n and code[i] != "\n":
                advance()
            continue

        # Block comment
        if c == "/" and i + 1 < n and code[i + 1] == "*":
            start_line = line
            advance(2)
            while i + 1 < n and not (code[i] == "*" and code[i + 1] == "/"):
                advance()
            if i + 1 >= n:
                raise TokenizeError(f"unterminated block comment at line {start_line}")
            advance(2)
            continue

        # String literal
        if c == '"':
            start_line, start_col = line, col
            buf = [c]
            advance()
            while i < n:
                ch = code[i]
                buf.append(ch)
                if ch == "\\" and i + 1 < n:
                    advance()
                    buf.append(code[i])
                    advance()
                    continue
                if ch == '"':
                    advance()
                    break
                if ch == "\n":
                    raise TokenizeError(f"newline in string literal at line {start_line}")
                advance()
            tokens.append(Token(TokenKind.STRING, "".join(buf), start_line, start_col))
            continue

        # Char literal
        if c == "'":
            start_line, start_col = line, col
            buf = [c]
            advance()
            while i < n:
                ch = code[i]
                buf.append(ch)
                if ch == "\\" and i + 1 < n:
                    advance()
                    buf.append(code[i])
                    advance()
                    continue
                if ch == "'":
                    advance()
                    break
                advance()
            tokens.append(Token(TokenKind.CHAR, "".join(buf), start_line, start_col))
            continue

        # Identifier / keyword
        if c.isalpha() or c == "_":
            m = _IDENT_RE.match(code, i)
            if m:
                text = m.group(0)
                kind = TokenKind.KEYWORD if text in KEYWORDS else TokenKind.IDENT
                tokens.append(Token(kind, text, line, col))
                advance(len(text))
                continue

        # Float (must come before int because of "1.5")
        m = _FLOAT_RE.match(code, i)
        if m and (c.isdigit() or c == "."):
            text = m.group(0)
            tokens.append(Token(TokenKind.FLOAT, text, line, col))
            advance(len(text))
            continue

        # Int
        if c.isdigit():
            m = _INT_RE.match(code, i)
            if m:
                text = m.group(0)
                tokens.append(Token(TokenKind.INT, text, line, col))
                advance(len(text))
                continue

        # Operators / punctuation (longest match first)
        for op in OPS:
            if code.startswith(op, i):
                kind = TokenKind.PUNCT if op in PUNCT else TokenKind.OP
                tokens.append(Token(kind, op, line, col))
                advance(len(op))
                break
        else:
            raise TokenizeError(f"unexpected character {c!r} at {line}:{col}")

    tokens.append(Token(TokenKind.EOF, "", line, col))
    return tokens
