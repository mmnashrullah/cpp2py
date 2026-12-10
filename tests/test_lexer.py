from cpp2py.lexer import split_statements, split_top_level, strip_comments


def test_strip_line_comment():
    assert strip_comments("int x = 5; // hi") == "int x = 5; "


def test_strip_block_comment():
    src = "a /* x */ b\nc /* y\nz */ d"
    out = strip_comments(src)
    assert "x" not in out
    assert "y" not in out
    assert "z */" not in out


def test_strip_preserves_strings():
    src = 'cout << "a // b /* c */";'
    out = strip_comments(src)
    assert "a // b /* c */" in out


def test_split_statements_basic():
    out = split_statements("int a = 1; int b = 2;")
    assert out == ["int a = 1;", "int b = 2;"]


def test_split_statements_braces():
    out = split_statements("if (x) { y(); }")
    flat = [s.strip() for s in out]
    assert "{" in flat and "}" in flat
    assert "if (x)" in flat


def test_split_top_level_ignores_nested():
    parts = split_top_level("f(a, b), c, d(e, f)", ",")
    assert [p.strip() for p in parts] == ["f(a, b)", "c", "d(e, f)"]
