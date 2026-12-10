"""Walk the AST from parser.py and emit Python."""

from __future__ import annotations

from typing import Optional

from .exceptions import CPP_EXCEPTION_MAP
from .parser import (
    Break, ClassDecl, Comment, Continue, DoWhile, ExprStmt, FieldDecl, For,
    ForRange, FuncDecl, If, Node, Preprocessor, Program, Return, Switch, Throw,
    Try, Typedef, UsingNamespace, VarDecl, While,
)
from .stl import STL_CONTAINERS


class CodeGen:
    IND = "    "

    def __init__(self) -> None:
        self.lines: list[str] = []
        self.indent = 0
        self.class_name: Optional[str] = None
        self.fields: set[str] = set()
        self.methods: set[str] = set()
        self.all_classes: dict[str, set[str]] = {}

    def ind(self) -> str:
        return self.IND * self.indent

    def emit(self, line: str) -> None:
        if line:
            self.lines.append(self.ind() + line)
        else:
            self.lines.append("")

    # ---- Program ----
    def generate(self, prog: Program) -> str:
        # First pass: collect class field names for `self.` prefixing
        for d in prog.decls:
            if isinstance(d, ClassDecl) and d.kind != "enum":
                fields: set[str] = set()
                methods: set[str] = set()
                for m in d.members:
                    if isinstance(m, FieldDecl):
                        fields.add(m.name)
                    elif isinstance(m, VarDecl):
                        fields.add(m.name)
                    elif isinstance(m, FuncDecl):
                        methods.add(m.name)
                self.all_classes[d.name] = fields
                self.fields = fields
                self.methods = methods

        for d in prog.decls:
            self.gen_decl(d)
        return "\n".join(self.lines)

    def gen_decl(self, d: Node) -> None:
        if isinstance(d, Preprocessor):
            text = d.text.strip()
            if text.startswith("#include") or text.startswith("#pragma") \
                    or text.startswith("#if") or text.startswith("#define"):
                self.emit("# " + text)
            else:
                self.emit("# " + text)
        elif isinstance(d, UsingNamespace):
            self.emit(f"# from {d.name} import *")
        elif isinstance(d, Typedef):
            self.emit(f"{d.alias} = {self.expr(d.target)}")
        elif isinstance(d, ClassDecl):
            self.gen_class(d)
        elif isinstance(d, FuncDecl):
            self.gen_function(d)
        elif isinstance(d, VarDecl):
            self.emit(self.gen_var(d))
        elif isinstance(d, Comment):
            self.emit(d.text)
        else:
            self.emit(f"# unsupported: {type(d).__name__}")

    # ---- Class ----
    def gen_class(self, c: ClassDecl) -> None:
        if c.kind == "enum":
            self.emit(f"# enum {c.name} — use IntEnum / Enum manually")
            return
        bases = f"({', '.join(c.bases)})" if c.bases else ""
        self.emit(f"class {c.name}{bases}:")
        self.indent += 1
        old_class = self.class_name
        old_fields = self.fields
        self.class_name = c.name
        self.fields = self.all_classes.get(c.name, set())

        emitted_anything = False
        for m in c.members:
            if isinstance(m, FieldDecl):
                # Class-level attribute annotations only; skip = None
                self.emit(f"# field: {m.name}")
                emitted_anything = True
            elif isinstance(m, VarDecl):
                self.emit(f"# field: {m.name}")
                emitted_anything = True
            elif isinstance(m, FuncDecl):
                self.gen_function(m)
                emitted_anything = True
            elif isinstance(m, ClassDecl):
                self.gen_class(m)
                emitted_anything = True
            elif isinstance(m, Comment):
                self.emit(m.text)
                emitted_anything = True
        if not emitted_anything:
            self.emit("pass")
        self.indent -= 1
        self.emit("")
        self.class_name = old_class
        self.fields = old_fields

    # ---- Function ----
    def gen_function(self, f: FuncDecl) -> None:
        params = [name for _, name, _ in f.params if name]
        # Constructor
        if f.is_constructor and f.body is not None:
            sig = f"def __init__(self{', ' + ', '.join(params) if params else ''}):"
            self.emit(sig)
            self.indent += 1
            self.gen_body(f.body)
            self.indent -= 1
            self.emit("")
            return
        if f.is_destructor:
            self.emit("def __del__(self):")
            self.indent += 1
            self.emit("pass")
            self.indent -= 1
            self.emit("")
            return
        if f.is_operator:
            op = f.name[len("operator"):].strip()
            dunder = {
                "==": "__eq__", "!=": "__ne__", "<": "__lt__",
                ">": "__gt__", "<=": "__le__", ">=": "__ge__",
                "+": "__add__", "-": "__sub__", "*": "__mul__", "/": "__truediv__",
                "[]": "__getitem__",
            }.get(op, "__" + op.strip("_") + "__")
            self.emit(f"def {dunder}(self{', ' + ', '.join(params) if params else ''}):")
            self.indent += 1
            if f.body:
                self.gen_body(f.body)
            else:
                self.emit("pass")
            self.indent -= 1
            self.emit("")
            return

        is_method = self.class_name is not None and not f.is_static
        py_name = "main" if f.name == "main" else f.name
        if is_method:
            self.emit(f"def {py_name}(self{', ' + ', '.join(params) if params else ''}):")
        else:
            if f.is_static:
                self.emit("@staticmethod")
            self.emit(f"def {py_name}({', '.join(params)}):")
        self.indent += 1
        if f.body:
            self.gen_body(f.body)
        else:
            self.emit("pass")
        self.indent -= 1
        self.emit("")

    def gen_body(self, stmts: list[Node]) -> None:
        if not stmts:
            self.emit("pass")
            return
        for s in stmts:
            self.gen_stmt(s)

    # ---- Statements ----
    def gen_stmt(self, s: Node) -> None:
        if isinstance(s, VarDecl):
            self.emit(self.gen_var(s))
        elif isinstance(s, ExprStmt):
            self.emit(self.expr_stmt(s.text))
        elif isinstance(s, Return):
            if s.value is None:
                self.emit("return")
            else:
                self.emit(f"return {self.expr(s.value)}")
        elif isinstance(s, If):
            self.gen_if(s)
        elif isinstance(s, For):
            self.gen_for(s)
        elif isinstance(s, ForRange):
            self.emit(f"for {s.var} in {self.expr(s.iterable)}:")
            self.indent += 1
            self.gen_body(s.body)
            self.indent -= 1
        elif isinstance(s, While):
            self.emit(f"while {self.expr(s.cond)}:")
            self.indent += 1
            self.gen_body(s.body)
            self.indent -= 1
        elif isinstance(s, DoWhile):
            self.emit("while True:")
            self.indent += 1
            self.gen_body(s.body)
            self.emit(f"if not ({self.expr(s.cond)}):")
            self.indent += 1
            self.emit("break")
            self.indent -= 2
        elif isinstance(s, Switch):
            self.gen_switch(s)
        elif isinstance(s, Try):
            self.gen_try(s)
        elif isinstance(s, Throw):
            self.gen_throw(s)
        elif isinstance(s, Break):
            self.emit("break")
        elif isinstance(s, Continue):
            self.emit("continue")
        elif isinstance(s, Comment):
            self.emit(s.text)
        elif isinstance(s, Preprocessor):
            self.emit("# " + s.text.strip())
        elif isinstance(s, FuncDecl):
            self.gen_function(s)
        elif isinstance(s, ClassDecl):
            self.gen_class(s)
        elif isinstance(s, Typedef):
            self.emit(f"{s.alias} = {self.expr(s.target)}")
        elif isinstance(s, UsingNamespace):
            self.emit(f"# from {s.name} import *")
        else:
            self.emit(f"# unsupported: {type(s).__name__}")

    def gen_if(self, s: If) -> None:
        self.emit(f"if {self.expr(s.cond)}:")
        self.indent += 1
        self.gen_body(s.then)
        self.indent -= 1
        orelse = s.orelse
        while orelse:
            if len(orelse) == 1 and isinstance(orelse[0], If):
                elif_node = orelse[0]
                self.emit(f"elif {self.expr(elif_node.cond)}:")
                self.indent += 1
                self.gen_body(elif_node.then)
                self.indent -= 1
                orelse = elif_node.orelse
            else:
                self.emit("else:")
                self.indent += 1
                self.gen_body(orelse)
                self.indent -= 1
                orelse = []

    def gen_for(self, s: For) -> None:
        # Try to convert classic for to range
        py_for = self.convert_classic_for(s.init, s.cond, s.incr)
        self.emit(py_for)
        self.indent += 1
        self.gen_body(s.body)
        self.indent -= 1

    def convert_classic_for(self, init: str, cond: str, incr: str) -> str:
        # init like "int i = 0" or "int i = 0 "
        # cond like "i < 10"
        # incr like "i ++" or "++ i" or "i += 1"
        import re
        init = init.strip()
        cond = cond.strip()
        incr = incr.strip()
        mi = re.match(r"(?:\w[\w\s:<>,\*&]*?\s+)?(\w+)\s*=\s*(.+)", init)
        mc = re.match(r"(\w+)\s*(<=?|>=?|!=|==)\s*(.+)", cond)
        mn = re.match(r"(\w+)\s*(\+\+|--|\+=|-=)\s*(.*)|(\+\+|--)\s*(\w+)", incr)
        if mi and mc and mn:
            var, start = mi.group(1), self.expr(mi.group(2).strip())
            _, op, end = mc.groups()
            end = self.expr(end.strip())
            if mn.group(1):
                v2, step_op, step_val = mn.group(1), mn.group(2), mn.group(3)
            else:
                v2, step_op, step_val = mn.group(5), mn.group(4), ""
            step_val = step_val.strip()
            if step_op == "++":
                step = 1
            elif step_op == "--":
                step = -1
            elif step_op == "+=":
                step = int(step_val) if step_val.isdigit() else 1
            else:
                step = -int(step_val) if step_val.isdigit() else -1
            if step > 0:
                end_p = f"({end}) + 1" if op == "<=" else end
                return f"for {var} in range({start}, {end_p}, {step}):"
            end_p = f"({end}) - 1" if op == ">=" else end
            return f"for {var} in range({start}, {end_p}, {step}):"
        return f"# TODO: for({init}; {cond}; {incr})"

    def gen_switch(self, s: Switch) -> None:
        self.emit(f"match {self.expr(s.subject)}:")
        self.indent += 1
        for label, body in s.cases:
            if label is None:
                self.emit("case _:")
            else:
                self.emit(f"case {self.expr(label)}:")
            self.indent += 1
            self.gen_body(body)
            self.indent -= 1
        self.indent -= 1

    def gen_try(self, s: Try) -> None:
        self.emit("try:")
        self.indent += 1
        self.gen_body(s.body)
        self.indent -= 1
        for exc_type, var, body in s.catches:
            py_exc = CPP_EXCEPTION_MAP.get(exc_type.strip(), "Exception")
            if var:
                self.emit(f"except {py_exc} as {var}:")
            else:
                self.emit(f"except {py_exc}:")
            self.indent += 1
            self.gen_body(body)
            self.indent -= 1

    def gen_throw(self, s: Throw) -> None:
        text = s.text.strip()
        import re
        m = re.match(r"(\w[\w:]*)\((.*)\)$", text)
        if m and m.group(1) in CPP_EXCEPTION_MAP:
            self.emit(f"raise {CPP_EXCEPTION_MAP[m.group(1)]}({self.expr(m.group(2))})")
        else:
            self.emit(f"raise Exception({self.expr(text)})")

    # ---- Var declarations ----
    def gen_var(self, v: VarDecl) -> str:
        import re
        type_text = v.type_text.strip()
        m = re.match(r"(?:std::)?(\w+)\s*<\s*[\w:,\s\*&]+\s*>", type_text)
        container = m.group(1) if m else None

        if container in STL_CONTAINERS:
            py_container = STL_CONTAINERS[container]
            if v.init is None:
                return f"{self.maybe_self(v.name)} = {py_container}()"
            # Map init is a list-of-pairs; convert to dict literal.
            if container in ("map", "unordered_map", "multimap") and v.init.startswith("["):
                init = v.init.strip()
                # v.init is like "[[\"a\", 1], [\"b\", 2]]"
                pairs = _split_bracket_pairs(init)
                if pairs:
                    return f"{self.maybe_self(v.name)} = {{{pairs}}}"
            return f"{self.maybe_self(v.name)} = {self.expr(v.init)}"

        if v.init is None:
            return f"{self.maybe_self(v.name)} = None"
        return f"{self.maybe_self(v.name)} = {self.expr(v.init)}"

    def maybe_self(self, name: str) -> str:
        if self.class_name and name in self.fields:
            return f"self.{name}"
        return name

    # ---- Expression rewriting ----
    def expr(self, e: str) -> str:
        if e is None:
            return ""
        e = e.strip()
        # Strip C++ casts
        import re
        e = re.sub(r"\b(?:static|dynamic|reinterpret|const)_cast\s*<[^<>]+>\s*\((.*?)\)", r"\1", e)
        # Literals / keywords
        e = re.sub(r"\bnullptr\b|\bNULL\b", "None", e)
        e = re.sub(r"\btrue\b", "True", e)
        e = re.sub(r"\bfalse\b", "False", e)
        # this->
        e = re.sub(r"this\s*->\s*", "self.", e)
        # Pointer / arrow
        e = re.sub(r"([\w\)\]])\s*->\s*", r"\1.", e)
        # Dereference *ident at start-of-expr (safe: not after operator)
        e = re.sub(r"(<<|\(|=|,)\s*\*\s*(\w+)", r"\1 \2", e)
        e = re.sub(r"^\*\s*(\w+)", r"\1", e)
        # Logical ops
        e = e.replace("&&", " and ").replace("||", " or ")
        e = re.sub(r"!(?!=)", " not ", e)
        # sizeof
        e = re.sub(r"sizeof\s*\([^)]*\)", "8", e)
        # STL method rewrites
        e = re.sub(r"([\w\.]+)\.size\(\)", r"len(\1)", e)
        e = re.sub(r"([\w\.]+)\.length\(\)", r"len(\1)", e)
        e = re.sub(r"([\w\.]+)\.empty\(\)", r"(not \1)", e)
        e = re.sub(r"([\w\.]+)\.push_back\(([^)]*)\)", r"\1.append(\2)", e)
        e = re.sub(r"([\w\.]+)\.pop_back\(\)", r"\1.pop()", e)
        e = re.sub(r"([\w\.]+)\.c_str\(\)", r"\1", e)
        # String conversions
        e = re.sub(r"\bto_string\s*\(", "str(", e)
        e = re.sub(r"\bstoi\s*\(", "int(", e)
        e = re.sub(r"\bstod\s*\(|\bstof\s*\(", "float(", e)
        # Prefix field access with self if inside a class
        if self.class_name:
            for f in self.fields:
                # word-boundary match not preceded by "." or self.
                e = re.sub(rf"(?<![\w.]){re.escape(f)}\b(?!\s*\()", f"self.{f}", e)
                # Undo double self. if we already had self.f
                e = e.replace(f"self.self.{f}", f"self.{f}")
        return e

    def expr_stmt(self, text: str) -> str:
        text = text.strip()
        import re
        # ++/-- on identifier
        m = re.match(r"(\w+)\s*(\+\+|--)$", text)
        if m:
            lhs = self.maybe_self(m.group(1))
            op = "+" if m.group(2) == "++" else "-"
            return f"{lhs} {op}= 1"
        # cout << ...;
        if "cout" in text and "<<" in text:
            parts = _split_top_level(text, "<<")
            # first part is "std :: cout" or "cout"
            pieces = []
            for i, p in enumerate(parts):
                p = p.strip()
                if i == 0:
                    continue  # that's cout itself
                if p in ("endl", "std :: endl", "std::endl"):
                    continue
                pieces.append(self.expr(p))
            return "print(" + ", ".join(pieces) + ")"
        # cin >> x;
        if "cin" in text and ">>" in text:
            parts = [p.strip() for p in _split_top_level(text, ">>") if p.strip()]
            if len(parts) >= 2:
                targets = [self.maybe_self(p) for p in parts[1:]]
                if len(targets) == 1:
                    return f"{targets[0]} = input()"
                return f"{', '.join(targets)} = input().split()"
        # Normalise spacing around operators
        return self.expr(text)


def _split_top_level(s: str, sep: str) -> list[str]:
    parts: list[str] = []
    buf = ""
    depth = 0
    i = 0
    while i < len(s):
        c = s[i]
        if c in "([{":
            depth += 1
            buf += c
            i += 1
        elif c in ")]}":
            depth -= 1
            buf += c
            i += 1
        elif depth == 0 and s[i:i+len(sep)] == sep:
            parts.append(buf)
            buf = ""
            i += len(sep)
        else:
            buf += c
            i += 1
    if buf.strip():
        parts.append(buf)
    return parts


def generate(prog: Program) -> str:
    return CodeGen().generate(prog)


def _split_bracket_pairs(s: str) -> str:
    """Turn `[["a", 1], ["b", 2]]` into `'"a": 1, "b": 2'`."""
    inner = s.strip()
    if not (inner.startswith("[") and inner.endswith("]")):
        return ""
    inner = inner[1:-1].strip()
    # Split on top-level ", " between pairs
    pairs = []
    buf = ""
    depth = 0
    i = 0
    while i < len(inner):
        c = inner[i]
        if c == "[":
            depth += 1
            buf += c
        elif c == "]":
            depth -= 1
            buf += c
        elif c == "," and depth == 0:
            pairs.append(buf.strip())
            buf = ""
        else:
            buf += c
        i += 1
    if buf.strip():
        pairs.append(buf.strip())
    result = []
    for p in pairs:
        p = p.strip()
        if p.startswith("[") and p.endswith("]"):
            kv = p[1:-1].strip()
            # Split "key, value"
            parts = kv.split(",", 1)
            if len(parts) == 2:
                result.append(f"{parts[0].strip()}: {parts[1].strip()}")
    return ", ".join(result)
    