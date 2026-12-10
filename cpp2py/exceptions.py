"""Public exception types and C++ → Python exception name mapping."""

from __future__ import annotations


class ConversionError(Exception):
    """Raised when the converter cannot make forward progress."""


CPP_EXCEPTION_MAP: dict[str, str] = {
    "std::out_of_range": "IndexError",
    "out_of_range": "IndexError",
    "std::invalid_argument": "ValueError",
    "invalid_argument": "ValueError",
    "std::runtime_error": "RuntimeError",
    "runtime_error": "RuntimeError",
    "std::logic_error": "RuntimeError",
    "logic_error": "RuntimeError",
    "std::overflow_error": "OverflowError",
    "overflow_error": "OverflowError",
    "std::length_error": "ValueError",
    "length_error": "ValueError",
    "std::domain_error": "ValueError",
    "domain_error": "ValueError",
    "std::bad_alloc": "MemoryError",
    "bad_alloc": "MemoryError",
    "std::bad_cast": "TypeError",
    "bad_cast": "TypeError",
    "std::exception": "Exception",
    "exception": "Exception",
    "const char*": "Exception",
    "const char *": "Exception",
    "char*": "Exception",
    "string": "Exception",
}
