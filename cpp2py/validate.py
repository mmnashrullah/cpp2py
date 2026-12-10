"""Post-conversion Python AST validation."""

from __future__ import annotations

import ast


def validate_python(py: str) -> tuple[bool, list[tuple[int, str, str]]]:
    """Return ``(ok, errors)``.

    ``errors`` is a list of ``(lineno, line, message)`` tuples. On success it
    is empty. On failure we first try the whole file, then fall back to
    per-line checks so callers get a useful localization.
    """
    try:
        ast.parse(py)
        return True, []
    except SyntaxError as e:
        errors: list[tuple[int, str, str]] = [
            (e.lineno or 0, (e.text or "").rstrip("\n"), str(e.msg))
        ]

    seen: set[int] = {e[0] for e in errors}
    for ln, line in enumerate(py.splitlines(), 1):
        if ln in seen:
            continue
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        try:
            ast.parse(stripped)
        except SyntaxError as le:
            errors.append((ln, line, str(le.msg)))
        except Exception:  # noqa: BLE001
            pass
    return False, errors
