#!/bin/sh
set -eu
rm -rf build dist src/*.egg-info
python -m pytest tests/ -q
python -m build --wheel
pip install --force-reinstall --no-cache-dir dist/cpp2py-0.3.0-py3-none-any.whl
cpp2py --demo --validate
