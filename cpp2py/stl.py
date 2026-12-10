"""C++ STL ↔ Python builtin lookup tables."""

from __future__ import annotations

CPP_TYPE_WORDS: set[str] = {
    "int", "long", "short", "double", "float", "char", "bool", "void",
    "unsigned", "signed", "size_t", "ssize_t", "auto", "wchar_t",
    "int8_t", "int16_t", "int32_t", "int64_t",
    "uint8_t", "uint16_t", "uint32_t", "uint64_t",
    "string", "wstring",
}

STL_CONTAINERS: dict[str, str] = {
    "vector": "list",
    "deque": "list",
    "list": "list",
    "map": "dict",
    "unordered_map": "dict",
    "set": "set",
    "unordered_set": "set",
    "multiset": "set",
    "multimap": "dict",
    "stack": "list",
    "queue": "list",
    "priority_queue": "list",
    "array": "list",
    "pair": "tuple",
}

# ``{o}`` is the object expression, ``{a}`` the translated arg list.
STL_METHOD_TABLE: dict[str, str] = {
    "push_back": "{o}.append({a})",
    "emplace_back": "{o}.append({a})",
    "pop_back": "{o}.pop()",
    "size": "len({o})",
    "length": "len({o})",
    "empty": "(not {o})",
    "clear": "{o}.clear()",
    "front": "{o}[0]",
    "back": "{o}[-1]",
    "at": "{o}[{a}]",
    "c_str": "{o}",
    "find": "{o}.find({a})",
    "count": "{o}.count({a})",
    "contains": "({a} in {o})",
    "insert": "{o}.insert({a})",
    "erase": "{o}.pop({a})",
    "first": "{o}[0]",
    "second": "{o}[1]",
    "reset": "{o} = None",
}
