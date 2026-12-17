#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC_CPP="$ROOT_DIR/engine/orchestra_engine.cpp"
RUST_DIR="$ROOT_DIR/engine/rust"
OUT_DIR="$ROOT_DIR/src/angelic_concerto/_native"
mkdir -p "$OUT_DIR"

BACKEND="${ANGELIC_ENGINE_BACKEND:-auto}"
while [[ $# -gt 0 ]]; do
    case "$1" in
        --backend)
            BACKEND="${2:-auto}"
            shift 2
            ;;
        --backend=*)
            BACKEND="${1#*=}"
            shift
            ;;
        cpp|cpp20|rust|all|auto)
            BACKEND="$1"
            shift
            ;;
        -h|--help)
            echo "Usage: bash engine/build_engine.sh [--backend auto|cpp|rust|all]"
            exit 0
            ;;
        *)
            echo "Unknown option: $1 (expected --backend auto|cpp|rust|all)" >&2
            exit 1
            ;;
    esac
done

OS="$(uname -s)"
if [[ "$OS" == "Darwin" ]]; then
    EXT="dylib"
    DEFAULT_CXX="clang++"
else
    EXT="so"
    DEFAULT_CXX="g++"
fi
CXX="${CXX:-$DEFAULT_CXX}"

build_cpp() {
    if ! command -v "$CXX" >/dev/null 2>&1; then
        echo "C++20 compiler '$CXX' not found on PATH." >&2
        return 1
    fi
    local out_cpp="$OUT_DIR/liborchestra_engine_cpp.$EXT"
    local out_default="$OUT_DIR/liborchestra_engine.$EXT"
    echo "Compiling Angelic Concerto native C++20 SFZ DSP engine ($OS / $CXX)..."
    "$CXX" -O3 -std=c++20 -shared -fPIC "$SRC_CPP" -o "$out_cpp"
    cp -f "$out_cpp" "$out_default"
    echo "Built C++20 engine: $out_cpp"
}

build_rust() {
    local out_rust="$OUT_DIR/liborchestra_engine_rust.$EXT"
    local out_default="$OUT_DIR/liborchestra_engine.$EXT"
    if command -v cargo >/dev/null 2>&1; then
        echo "Compiling Angelic Concerto native Rust SFZ DSP engine ($OS / cargo --release)..."
        cargo build --release --manifest-path "$RUST_DIR/Cargo.toml"
        local built="$RUST_DIR/target/release/liborchestra_engine_rust.$EXT"
        if [[ ! -f "$built" ]]; then
            echo "Expected Rust cdylib not found at $built" >&2
            return 1
        fi
        cp -f "$built" "$out_rust"
    elif command -v rustc >/dev/null 2>&1; then
        echo "Compiling Angelic Concerto native Rust SFZ DSP engine ($OS / rustc -O)..."
        rustc --edition 2021 -C opt-level=3 -C lto=thin -C codegen-units=1 -C panic=abort \
            --crate-type=cdylib "$RUST_DIR/src/lib.rs" -o "$out_rust"
    else
        echo "Rust toolchain ('cargo' or 'rustc') not found on PATH." >&2
        return 1
    fi
    if [[ ! -f "$out_default" ]]; then
        cp -f "$out_rust" "$out_default"
    fi
    echo "Built Rust engine: $out_rust"
}

case "$BACKEND" in
    cpp|cpp20)
        build_cpp
        ;;
    rust)
        build_rust
        ;;
    all)
        build_cpp
        build_rust
        ;;
    auto)
        built_any=0
        if command -v "$CXX" >/dev/null 2>&1; then
            build_cpp
            built_any=1
        fi
        if command -v cargo >/dev/null 2>&1 || command -v rustc >/dev/null 2>&1; then
            build_rust
            built_any=1
        fi
        if [[ "$built_any" -eq 0 ]]; then
            echo "Neither a C++20 compiler ('$CXX') nor Rust ('cargo'/'rustc') was found on PATH." >&2
            exit 1
        fi
        ;;
    *)
        echo "Unsupported backend '$BACKEND' (expected auto, cpp, rust, or all)." >&2
        exit 1
        ;;
esac
