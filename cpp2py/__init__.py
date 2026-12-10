"""cpp2py — best-effort C++ to Python source converter."""

from .converter import Converter, cpp_to_python
from .exceptions import ConversionError
from .validate import validate_python

__all__ = [
    "Converter",
    "cpp_to_python",
    "validate_python",
    "ConversionError",
    "__version__",
]

#__version__ = "0.3.0"
from importlib.metadata import version as _version
__version__ = _version("cpp2py")
