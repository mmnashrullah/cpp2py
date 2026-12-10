from cpp2py.cli import _DEMO
from cpp2py.converter import cpp_to_python
from cpp2py.validate import validate_python


def test_demo_validates():
    py = cpp_to_python(_DEMO)
    ok, errs = validate_python(py)
    assert ok, f"invalid output:\n{py}\n{errs}"


def test_demo_expected_lines():
    py = cpp_to_python(_DEMO)
    assert "class Point:" in py
    assert "def __init__(self, a, b):" in py
    assert "self.x = a" in py
    assert "def move(self, dx, dy):" in py
    assert "self.x += dx" in py
    assert "for it in nums:" in py
    assert "p = Point(1, 2)" in py
    assert "p.move(3, 4)" in py
    assert 'raise IndexError("bad index")' in py
    assert "except IndexError as e:" in py
