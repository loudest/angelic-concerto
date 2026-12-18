# Native SFZ DSP Engines (Rust, Go, and C++20)

Angelic Concerto ships three zero-dependency, ABI-identical native multi-desk SFZ DSP backends that share the exact same `ctypes` C interface (`render_sfz_track`) and DSP mathematics (Catmull-Rom cubic resampling, equal-power sine/cosine crossfade looping, velocity/CC1 crossfading, deterministic per-note micro-variation, multi-desk phase decorrelation, dynamic 1/2-pole brightness filtering, and delayed vibrato bloom).

---

## Automatic Priority Order: `Rust > Go > C++20`

When `--backend auto` (the default) is active, both `engine/build_engine.sh` and `angelic_concerto.renderer` select backends in strict priority order:

| Priority | Backend | CLI / Env Names | Source | Output Library (`src/angelic_concerto/_native/`) | `engine_backend_id()` | Build Toolchain |
| :---: | :--- | :--- | :--- | :--- | :---: | :--- |
| **1st** | **Rust** | `rust`, `rs` | `engine/rust/src/lib.rs` | `liborchestra_engine_rust.{dylib,so}` | `2` (`"rust"`) | `cargo` (edition 2021, release + thin LTO) or `rustc` |
| **2nd** | **Go (Golang)** | `go`, `golang` | `engine/go/{engine.go,dsp.go}` | `liborchestra_engine_go.{dylib,so}` | `3` (`"go"`) | `go` (`CGO_ENABLED=1 go build -buildmode=c-shared`) |
| **3rd** | **C++20** | `cpp`, `cpp20` | `engine/orchestra_engine.cpp` | `liborchestra_engine_cpp.{dylib,so}` | `1` (`"cpp20"`) | `clang++` (macOS) or `g++` (Linux) with `-O3 -std=c++20` |

`engine/build_engine.sh` also syncs the highest-priority built artifact to `liborchestra_engine.{dylib,so}` so legacy callers always pick up the top-ranked backend automatically.

---

## Building the Engines

### Build All Available Toolchains (`auto`)
```bash
bash engine/build_engine.sh
# or via CLI / Make:
angelic-concerto build-engine
make build-engine
```

### Build a Specific Backend (or All Three)
```bash
# Rust (1st priority)
bash engine/build_engine.sh --backend rust
make build-engine-rust

# Go / Golang (2nd priority)
bash engine/build_engine.sh --backend go
make build-engine-go

# C++20 (3rd priority)
bash engine/build_engine.sh --backend cpp
make build-engine-cpp

# Require and build all three backends together
bash engine/build_engine.sh --backend all
make build-engine-all
```

---

## Selecting a Backend at Runtime

### 1. CLI Flag (`--backend`)
Supported on `build-engine`, `render`, `run`, and `agent`:
```bash
# Use Rust explicitly (also the automatic 1st choice when built)
angelic-concerto render --score output/score.json --out-dir output/stems --backend rust

# Use Go (Golang) explicitly
angelic-concerto render --score output/score.json --out-dir output/stems --backend go

# Use C++20 explicitly
angelic-concerto render --score output/score.json --out-dir output/stems --backend cpp

# Use Go or Rust inside full end-to-end pipelines
angelic-concerto run --preset chronicles_of_the_mana_tree --out-dir output/chronicles --backend rust
angelic-concerto agent "4-minute nostalgic winter symphony" --provider local --out-dir output/winter --backend go
```

### 2. Environment Variable (`ANGELIC_ENGINE_BACKEND`)
Override the default backend process-wide without changing CLI commands:
```bash
ANGELIC_ENGINE_BACKEND=rust angelic-concerto render --score output/score.json --out-dir output/stems
ANGELIC_ENGINE_BACKEND=golang angelic-concerto render --score output/score.json --out-dir output/stems
ANGELIC_ENGINE_BACKEND=cpp20 angelic-concerto render --score output/score.json --out-dir output/stems
```

### 3. Programmatic Python API
```python
from angelic_concerto import ENGINE_BACKEND_PRIORITY, get_engine_backend_info
from angelic_concerto.renderer import render_score

print("Auto priority:", ENGINE_BACKEND_PRIORITY)        # ('rust', 'go', 'cpp')
print("Active auto:", get_engine_backend_info())        # picks Rust > Go > C++20
print("Go backend:", get_engine_backend_info("go"))     # {'backend': 'go', 'backend_id': 3, ...}
print("C++20 backend:", get_engine_backend_info("cpp")) # {'backend': 'cpp20', 'backend_id': 1, 'cpp_standard': 202002, ...}

render_score("output/score.json", out_dir="output/stems", backend="rust")
```

---

## Shared C ABI Contract & Audio Parity

Every backend exports identical C symbols with matching `#[repr(C)]` / `typedef struct` layouts (`SampleBuf`, `RegionDesc`, `VoiceEvent`):

- `void render_sfz_track(...)`: Multi-desk SFZ stereo float32 synthesizer (zero external runtime dependencies; safe for concurrent `ThreadPoolExecutor` calls with the GIL released).
- `int32_t engine_backend_id()`: Returns `2` (Rust), `3` (Go), or `1` (C++20).
- `const char* engine_backend_name()`: Returns static NUL-terminated `"rust"`, `"go"`, or `"cpp20"`.
- `int32_t engine_cpp_standard()` *(C++20 only)*: Returns `__cplusplus` (`>= 202002`).

### Memory Safety, FFI Validation & Compiler Hardening

All three native engines enforce identical defensive checks at the C ABI boundary (`render_sfz_track`):
- **Pointer & Range Guards**: Reject null required pointers, `num_samples <= 0`, `num_regions <= 0`, `num_events <= 0`, `total_frames <= 0`, `total_frames > INT32_MAX / 2` (preventing stereo buffer index overflow), and `out_sr <= 0` or `out_sr > 384000`.
- **Asymmetric CC Buffer Safety**: Passing only `cc1_curve` or only `cc11_curve` (with the other pointer null) safely clamps each active curve independently without null dereferences or panics.
- **Non-Finite (`NaN`/`Inf`) Sanitization**: Non-finite envelope times, vibrato rates/phases, detune cents, CC values, and playback positions are sanitized to safe finite defaults, and playback loops check `std::isfinite(pos)` / `pos.is_finite()` / `!math.IsNaN(pos) && !math.IsInf(pos, 0)` so `NaN` can never bypass array bounds.
- **64-Bit Frame Index Arithmetic & Hardened Compiler Flags**: C++20 uses 64-bit arithmetic for frame offsets and envelope frame lengths (eliminating 32-bit signed integer overflow UB) and builds with `-O3 -std=c++20 -shared -fPIC -fstack-protector-strong -Wall -Wextra -Wformat -Wformat-security` (plus `-D_FORTIFY_SOURCE=2` on Linux). Rust is verified clean with `cargo clippy --all-targets -- -D warnings`, and Go with `go vet ./...`.

### Running Native & 3-Way Parity Tests
```bash
# Rust crate unit tests (5 tests, including asymmetric CC & NaN/Inf FFI safety) + Clippy
make test-rust
cargo clippy --manifest-path engine/rust/Cargo.toml --all-targets -- -D warnings

# Go package unit tests (4 tests, including asymmetric CC & NaN/Inf FFI safety) + go vet
make test-go
(cd engine/go && go vet ./...)

# Full Python harness test suite (includes Rust > Go > C++20 priority, 3-way audio parity
# max sample diff < 1e-4 & RMS diff < 1e-5, and cross-backend FFI fuzz/safety checks)
make test
```

---

## Related Guides
- [Architecture Deep-Dive](ARCHITECTURE.md)
- [Security Policy](../SECURITY.md)
- [Back to README](../README.md)
