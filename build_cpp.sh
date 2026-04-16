#!/bin/bash

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR/backend"

echo "Installing pybind11..."
pip install pybind11

echo "Finding Python include and library paths..."
PYTHON_INCLUDE=$(python3 -c "import sysconfig; print(sysconfig.get_path('include'))")
PYTHON_LIB=$(python3 -c "import sysconfig; print(sysconfig.get_config_var('LIBDIR'))")
PYTHON_EXT_SUFFIX=$(python3 -c "import sysconfig; print(sysconfig.get_config_var('SO'))")

echo "Python include: $PYTHON_INCLUDE"
echo "Python extension suffix: $PYTHON_EXT_SUFFIX"

PYBIND11_INCLUDES=$(python3 -m pybind11 --includes)
echo "pybind11 includes: $PYBIND11_INCLUDES"

echo "Compiling cpp_algorithms.cpp..."
g++ -O3 -shared -std=c++17 -fPIC \
    -I"$PYTHON_INCLUDE" \
    $PYBIND11_INCLUDES \
    cpp_algorithms.cpp \
    -o cpp_algorithms$PYTHON_EXT_SUFFIX

echo "Build successful! Output: cpp_algorithms$PYTHON_EXT_SUFFIX"