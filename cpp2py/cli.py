"""Command-line entry point: ``cpp2py``."""

from __future__ import annotations

import argparse
import sys

from . import __version__
from .converter import cpp_to_python
from .validate import validate_python

_DEMO = r'''
#include <iostream>
#include <vector>
#include <stdexcept>
using namespace std;

class Point {
    int x;
    int y;
public:
    Point(int a, int b) { x = a; y = b; }
    void move(int dx, int dy) { x += dx; y += dy; }
};

int main() {
    vector<int> nums = {1, 2, 3, 4, 5};
    for (auto it = nums.begin(); it != nums.end(); ++it) {
        cout << *it << endl;
    }
    Point p(1, 2);
    p.move(3, 4);
    try {
        throw out_of_range("bad index");
    } catch (const std::out_of_range& e) {
        cout << "caught" << endl;
    }
    return 0;
}
'''


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="cpp2py",
        description="Best-effort C++ to Python source converter.",
    )
    p.add_argument("input", nargs="?", help="C++ source file ('-' for stdin)")
    p.add_argument("-o", "--output", help="Write to this file instead of stdout")
    p.add_argument("--demo", action="store_true", help="Run the built-in demo")
    p.add_argument(
        "--follow",
        action="store_true",
        help='Inline local #include "..." from the source directory',
    )
    p.add_argument(
        "--validate",
        action="store_true",
        help="AST-check the output and report issues on stderr",
    )
    p.add_argument(
        "--version",
        action="version",
        version=f"cpp2py {__version__}",
    )
    return p


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)

    if not args.demo and not args.input:
        _build_parser().print_help()
        return 0
    if args.demo:
        code, source_path = _DEMO, None
    elif args.input == "-":
        code, source_path = sys.stdin.read(), None
    else:
        try:
            with open(args.input, encoding="utf-8", errors="replace") as f:
                code = f.read()
        except OSError as e:
            print(f"cpp2py: {e}", file=sys.stderr)
            return 2
        source_path = args.input if args.follow else None

    py = cpp_to_python(code, source_path=source_path)

    if args.validate:
        ok, errs = validate_python(py)
        if ok:
            print("# AST validation: OK", file=sys.stderr)
        else:
            print(f"# AST validation: {len(errs)} issue(s)", file=sys.stderr)
            for ln, line, msg in errs[:20]:
                print(f"#   line {ln}: {msg}", file=sys.stderr)
                print(f"#     {line}", file=sys.stderr)

    if args.output:
        try:
            with open(args.output, "w", encoding="utf-8") as f:
                f.write(py)
        except OSError as e:
            print(f"cpp2py: {e}", file=sys.stderr)
            return 2
        print(f"Wrote {args.output}", file=sys.stderr)
    else:
        print(py)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
