#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC="$ROOT_DIR/engine/orchestra_engine.cpp"
OUT_DIR="$ROOT_DIR/src/angelic_concerto/_native"
mkdir -p "$OUT_DIR"

OS="$(uname -s)"
if [[ "$OS" == "Darwin" ]]; then
    EXT="dylib"
    CXX="${CXX:-clang++}"
    FLAGS="-O3 -std=c++20 -shared -fPIC"
else
    EXT="so"
    CXX="${CXX:-g++}"
    FLAGS="-O3 -std=c++20 -shared -fPIC"
fi

OUT_LIB="$OUT_DIR/liborchestra_engine.$EXT"
echo "Compiling Angelic Concerto native C++20 SFZ DSP engine ($OS / $CXX)..."
"$CXX" $FLAGS "$SRC" -o "$OUT_LIB"
echo "Built: $OUT_LIB"
