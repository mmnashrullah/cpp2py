"""Lexing helpers shared by the converter.

These are deliberately char-scan based, not a full C++ lexer. Their job is
just to make the statement-level rewriting in ``converter`` reliable enough
to handle real-world snippets.
"""

from __future__ import annotations

import re


def strip_comments(code: str) -> str:
    """Remove ``//`` and ``/* */`` comments while preserving string literals."""
    out: list[str] = []
    i, n = 0, len(code)
    while i < n:
        c = code[i]
        if c in "\"'":
            q = c
            out.append(c)
            i += 1
            while i < n:
                out.append(code[i])
                if code[i] == "\\" and i + 1 < n:
                    i += 1
                    out.append(code[i])
                elif code[i] == q:
                    i += 1
                    break
                i += 1
            continue
        if c == "/" and i + 1 < n:
            if code[i + 1] == "/":
                while i < n and code[i] != "\n":
                    i += 1
                continue
            if code[i + 1] == "*":
                i += 2
                while i + 1 < n and not (code[i] == "*" and code[i + 1] == "/"):
                    i += 1
                i += 2
                continue
        out.append(c)
        i += 1
    return "".join(out)


_ACCESS_RE = re.compile(
    r"(?<!\S)(public:|private:|protected:|case\b[^:]*?:|default:)"
)
_SPECIFIER_FULLMATCH = re.compile(
    r"(public:|private:|protected:|case\b[^:]*?:|default:)"
)


def _append_statement(stmts: list[str], raw: str) -> None:
    """Append ``raw`` to ``stmts``, splitting off access specifiers and
    ``case`` / ``default`` labels that got glued onto following content
    because the splitter only breaks on ``;`` ``{`` ``}``."""
    raw = raw.strip()
    if not raw or raw == ";":
        return
    parts = _ACCESS_RE.split(raw)
    buf = ""
    for piece in parts:
        if not piece:
            continue
        if _SPECIFIER_FULLMATCH.fullmatch(piece):
            if buf.strip():
                stmts.append(buf.strip())
            stmts.append(piece)
            buf = ""
        else:
            buf += piece
    if buf.strip():
        stmts.append(buf.strip())


def split_statements(code: str) -> list[str]:
    """Split into ``;``-terminated statements and single ``{``/``}`` tokens.

    Brace-init lists (``= {1, 2, 3}``) are kept in a single token, so
    ``_try_declaration`` can see them. Access specifiers and ``case`` labels
    are split out of merged tokens by :func:`_append_statement`.
    """
    stmts: list[str] = []
    buf = ""
    i, n = 0, len(code)
    dp = db = 0
    dbi = 0  # brace-init depth
    in_str, q = False, ""
    while i < n:
        c = code[i]
        if in_str:
            buf += c
            if c == "\\" and i + 1 < n:
                buf += code[i + 1]
                i += 2
                continue
            if c == q:
                in_str = False
            i += 1
            continue
        if c in "\"'":
            in_str, q = True, c
            buf += c
            i += 1
            continue
        if c == "(":
            dp += 1
            buf += c
        elif c == ")":
            dp -= 1
            buf += c
        elif c == "[":
            db += 1
            buf += c
        elif c == "]":
            db -= 1
            buf += c
        elif c == ";" and dp == 0 and db == 0 and dbi == 0:
            buf += ";"
            _append_statement(stmts, buf)
            buf = ""
        elif c == "{" and dp == 0 and db == 0:
            prev_non_ws = buf.rstrip()[-1:] if buf.strip() else ""
            if dbi > 0 or prev_non_ws in ("=", ",", "(", "{"):
                dbi += 1
                buf += c
            else:
                _append_statement(stmts, buf)
                stmts.append("{")
                buf = ""
        elif c == "}" and dp == 0 and db == 0:
            if dbi > 0:
                dbi -= 1
                buf += c
            else:
                _append_statement(stmts, buf)
                stmts.append("}")
                buf = ""
        else:
            buf += c
        i += 1
    if buf.strip():
        _append_statement(stmts, buf)
    return stmts


def split_top_level(s: str, sep: str) -> list[str]:
    """Split ``s`` on ``sep`` only at bracket depth 0, respecting strings."""
    parts: list[str] = []
    buf = ""
    i, n = 0, len(s)
    depth = 0
    in_str, q = False, ""
    while i < n:
        c = s[i]
        if in_str:
            buf += c
            if c == "\\" and i + 1 < n:
                buf += s[i + 1]
                i += 2
                continue
            if c == q:
                in_str = False
            i += 1
            continue
        if c in "\"'":
            in_str, q = True, c
            buf += c
            i += 1
            continue
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        if depth == 0 and s[i : i + len(sep)] == sep:
            parts.append(buf)
            buf = ""
            i += len(sep)
            continue
        buf += c
        i += 1
    if buf.strip() or parts:
        parts.append(buf)
    return parts
