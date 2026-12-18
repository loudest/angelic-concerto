#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC_CPP="$ROOT_DIR/engine/orchestra_engine.cpp"
RUST_DIR="$ROOT_DIR/engine/rust"
GO_DIR="$ROOT_DIR/engine/go"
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
        rust|rs|go|golang|cpp|cpp20|all|auto)
            BACKEND="$1"
            shift
            ;;
        -h|--help)
            echo "Usage: bash engine/build_engine.sh [--backend auto|rust|go|cpp|all]"
            echo "Priority in auto mode: Rust > Go > C++20"
            exit 0
            ;;
        *)
            echo "Unknown option: $1 (expected --backend auto|rust|go|cpp|all)" >&2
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

OUT_RUST="$OUT_DIR/liborchestra_engine_rust.$EXT"
OUT_GO="$OUT_DIR/liborchestra_engine_go.$EXT"
OUT_CPP="$OUT_DIR/liborchestra_engine_cpp.$EXT"
OUT_DEFAULT="$OUT_DIR/liborchestra_engine.$EXT"

sync_default_lib() {
    # Enforce default priority order: Rust > Go > C++20
    if [[ -f "$OUT_RUST" ]]; then
        cp -f "$OUT_RUST" "$OUT_DEFAULT"
    elif [[ -f "$OUT_GO" ]]; then
        cp -f "$OUT_GO" "$OUT_DEFAULT"
    elif [[ -f "$OUT_CPP" ]]; then
        cp -f "$OUT_CPP" "$OUT_DEFAULT"
    fi
}

build_rust() {
    if command -v cargo >/dev/null 2>&1; then
        echo "Compiling Angelic Concerto native Rust SFZ DSP engine ($OS / cargo --release)..."
        cargo build --release --manifest-path "$RUST_DIR/Cargo.toml"
        local built="$RUST_DIR/target/release/liborchestra_engine_rust.$EXT"
        if [[ ! -f "$built" ]]; then
            echo "Expected Rust cdylib not found at $built" >&2
            return 1
        fi
        cp -f "$built" "$OUT_RUST"
    elif command -v rustc >/dev/null 2>&1; then
        echo "Compiling Angelic Concerto native Rust SFZ DSP engine ($OS / rustc -O)..."
        rustc --edition 2021 -C opt-level=3 -C lto=thin -C codegen-units=1 -C panic=abort \
            --crate-type=cdylib "$RUST_DIR/src/lib.rs" -o "$OUT_RUST"
    else
        echo "Rust toolchain ('cargo' or 'rustc') not found on PATH." >&2
        return 1
    fi
    echo "Built Rust engine: $OUT_RUST"
}

build_go() {
    if ! command -v go >/dev/null 2>&1; then
        echo "Go toolchain ('go') not found on PATH." >&2
        return 1
    fi
    echo "Compiling Angelic Concerto native Go SFZ DSP engine ($OS / go -buildmode=c-shared)..."
    (cd "$GO_DIR" && CGO_ENABLED=1 go build -trimpath -buildmode=c-shared -o "$OUT_GO" .)
    rm -f "${OUT_GO%.$EXT}.h"
    echo "Built Go engine: $OUT_GO"
}

build_cpp() {
    if ! command -v "$CXX" >/dev/null 2>&1; then
        echo "C++20 compiler '$CXX' not found on PATH." >&2
        return 1
    fi
    echo "Compiling Angelic Concerto native C++20 SFZ DSP engine ($OS / $CXX)..."
    local harden_flags=(-O3 -std=c++20 -shared -fPIC -fstack-protector-strong -Wall -Wextra -Wconversion -Wsign-conversion -Wformat -Wformat-security)
    if [[ "$OS" == "Linux" ]]; then
        harden_flags+=(-D_FORTIFY_SOURCE=2 -Wl,-z,relro,-z,now -Wl,-z,noexecstack)
    fi
    "$CXX" "${harden_flags[@]}" "$SRC_CPP" -o "$OUT_CPP"
    echo "Built C++20 engine: $OUT_CPP"
}

case "$BACKEND" in
    rust|rs)
        build_rust
        sync_default_lib
        ;;
    go|golang)
        build_go
        sync_default_lib
        ;;
    cpp|cpp20)
        build_cpp
        sync_default_lib
        ;;
    all)
        build_rust
        build_go
        build_cpp
        sync_default_lib
        ;;
    auto)
        built_any=0
        if command -v cargo >/dev/null 2>&1 || command -v rustc >/dev/null 2>&1; then
            build_rust
            built_any=1
        fi
        if command -v go >/dev/null 2>&1; then
            build_go
            built_any=1
        fi
        if command -v "$CXX" >/dev/null 2>&1; then
            build_cpp
            built_any=1
        fi
        if [[ "$built_any" -eq 0 ]]; then
            echo "No native toolchain found on PATH (need Rust 'cargo'/'rustc', Go 'go', or C++20 '$CXX')." >&2
            exit 1
        fi
        sync_default_lib
        ;;
    *)
        echo "Unsupported backend '$BACKEND' (expected auto, rust, go, cpp, or all)." >&2
        exit 1
        ;;
esac
