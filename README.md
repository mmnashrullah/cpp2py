# cpp2py

Best-effort **C++ → Python** source converter. Pure Python, no external deps.

> **Not a compiler.** The output is a *draft* you will need to review and
> fix by hand. See "Supported / Not supported" below.

## Install

```bash
pip install -e ".[dev]"
```

## Use

```bash
cpp2py input.cpp                    # print to stdout
cpp2py input.cpp -o out.py          # write to file
cpp2py input.cpp --follow           # inline #include "..." from source dir
cpp2py input.cpp --validate         # AST-check the output
cpp2py - < input.cpp                # read stdin
cpp2py --demo --validate            # built-in demo + AST check
cpp2py --version
```

Library:

```python
from cpp2py import cpp_to_python, validate_python

py = cpp_to_python(open("main.cpp").read())
ok, errors = validate_python(py)
```

## Sanity check

After install, this should print the generated Python for the built-in demo
followed by `# AST validation: OK` on stderr:

```bash
cpp2py --demo --validate
```

If that works, the converter is healthy. Anything else means the package
did not install cleanly — re-run `pip install --force-reinstall`.

## Supported

The converter is built on a proper tokenizer + recursive-descent parser.
These constructs are handled:

- `class` / `struct` with fields, constructors (`__init__`), methods with
  automatic `self.` prefixing, destructors (`__del__`), and `operator==`,
  `!=`, `<`, `>`, `<=`, `>=`, `+`, `-`, `*`, `/`, `[]` mapped to dunders.
- Basic control flow: `if` / `else if` / `else`, `while`, `do-while`,
  `for` (both C-style and range-for), iterator-based loops
  (`for (auto it = v.begin(); it != v.end(); ++it)` → `for it in v:`),
  and `switch` → `match`/`case` (Python 3.10+).
- `try` / `catch` / `throw` with C++ → Python exception name mapping
  (`std::out_of_range` → `IndexError`, `std::invalid_argument` → `ValueError`,
  etc.).
- STL containers in declarations and initialiser lists:
  `vector`, `deque`, `list`, `map`, `unordered_map`, `set`,
  `unordered_set`, `multiset`, `multimap`, `stack`, `queue`,
  `priority_queue`, `array`, `pair`.
- `std::cout << ...` → `print(...)`, `std::cin >> x` → `x = input()`,
  `getline(cin, s)` → `s = input()`.
- Simple functions and constructor-call variable declarations
  (`Point p(1, 2);` → `p = Point(1, 2)`).
- `new` / `delete` / `unique_ptr` / `shared_ptr` / `weak_ptr` with plain
  reference emission (semantics differ — see Limits).
- `using namespace X;`, `using alias = type;`, `typedef` declarations.
- Function-like and object-like `#define` macros (simple forms only).
- Comments and whitespace are ignored during conversion; strings and char
  literals are preserved verbatim.
- Opt-in local `#include "..."` inlining via `--follow`.
- `--validate` runs `ast.parse` on the generated output and reports
  per-line syntax errors on stderr.

## Not supported

These are either emitted as comments or left as-is. **Do not assume the
output for these constructs is correct.**

- `template<...>` declarations and template metaprogramming.
- Raw pointers, pointer arithmetic, `&x`, `*p` in arithmetic.
  (`*it` inside a converted loop body *is* stripped to `it`, but
  `*p + 1` and similar are not handled reliably.)
- `union`, `goto`, `setjmp` / `longjmp`, `volatile`, `constexpr`
  evaluation, virtual base classes.
- Multiple inheritance with virtual dispatch (bases are emitted, but
  Python's MRO differs from C++'s).
- Lambdas with captures: `[capture](params){ body }` is not translated;
  the test `test_lambda` is marked `xfail` for this reason.
- Preprocessor conditionals (`#if` / `#ifdef` / `#else` / `#endif`):
  every branch is emitted as a comment, and both branches will appear in
  the output.
- `#define` macros with side effects, recursive macros, `__COUNTER__`,
  token-pasting (`##`) and stringifying (`#`).
- `reinterpret_cast`, `dynamic_cast`, and `const_cast` (emitted as-is,
  semantically wrong).
- `std::function`, `std::optional`, `std::variant`, and other advanced
  library types.
- RAII / deterministic destructor timing — Python's `__del__` is not RAII.
- Non-ASCII identifiers, trigraphs, and digraphs.
- `operator<<`, `operator>>`, and `operator()` overloads beyond what the
  stream and call rewrites happen to catch.
- Templates with explicit instantiation, SFINAE, `constexpr` metaprogramming.
- Exception specifications (`throw()`, `noexcept`).

## Design

- `tokenizer.py` — hand-written lexer; produces typed tokens with line and
  column information.
- `parser.py` — recursive-descent parser; builds a small AST
  (`Program`, `ClassDecl`, `FuncDecl`, `VarDecl`, `If`, `For`, `ForRange`,
  `Try`, `Switch`, etc.).
- `codegen.py` — walks the AST and emits Python.
- `converter.py` — orchestrates tokenize → parse → generate; falls back to
  a comment-only file on tokenisation or codegen errors rather than crashing.
- `lexer.py` — holds `strip_comments` and `split_top_level` helpers.
- `stl.py` — C++ ↔ Python container and method name tables.
- `exceptions.py` — `CPP_EXCEPTION_MAP` and `ConversionError`.
- `validate.py` — `ast.parse`-based output validation.
- `cli.py` — the `cpp2py` command.

## Testing

```bash
pip install -e ".[dev]"
pytest tests/ -q
```

The suite currently reports `19 passed, 1 xfailed`. The xfail is
`test_lambda`, which documents that lambdas are not supported.

If you're touching the parser or codegen, run `pytest` before and after.
Regressions in the demo show up as failing tests within a fraction of a
second rather than as silently broken output.

## Limits and honest framing

This is a *rule-based* converter, not a compiler. It works well on the
subset of C++ it was designed for: tutorial-style and algorithm-style code
that uses classes, basic STL containers, standard control flow, and
`try`/`catch`. It does **not** attempt to model C++'s memory model,
template instantiation, virtual dispatch, or preprocessor expansion.

For anything beyond the "Supported" list above, treat the output as a
starting draft. The `--validate` flag is a first filter, not a guarantee of
correctness — you should always read the generated file before running it.

If you find a bug in a pattern that *is* listed as supported, the right
place to report it is with a failing test case (see `tests/test_converter.py`
for examples). Bugs in unsupported patterns are out of scope.

## License

MIT.
