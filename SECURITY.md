# Security Policy

## Threat Model

Angelic Concerto processes untrusted or semi-trusted inputs across five boundaries:

1. **CLI & Preset Loading (`cli.py`)**: Score blueprints, compiled `score.json` files, CLI arguments, and optional preset scripts.
2. **SFZ & Sample Ingestion (`sfz_parser.py`, `renderer.py`)**: Third-party SFZ instruments (`#include`, `#define`, `sample=`, numeric opcodes) and WAV/FLAC PCM files with RIFF `smpl` headers.
3. **Native DSP Engines (`engine/rust/`, `engine/go/`, `engine/orchestra_engine.cpp`)**: C-ABI FFI boundaries receiving raw pointers, frame counts, region descriptors, voice events, and CC automation curves.
4. **External Integrations (`agent.py`, `soundcraft_bridge.py`, `video_export.py`, `sheet_music.py`, `qc.py`)**: Outbound LLM HTTP APIs, local headless ArtCraft SoundCraft JSON-RPC, `ffmpeg`/`ffprobe`/`sips` subprocesses, ZIP/XML `.mxl` packaging, and matplotlib/Pillow rendering.
5. **Sample Library Acquisition (`scripts/setup_samples.sh`)**: Downloading the open-source Sonatina Symphonic Orchestra (SSO) repository from GitHub.

## Implemented Security Controls

### 1. CLI Preset Sandboxing & Path Confinement
- **Bundled-Only Presets by Default**: `angelic-concerto compose --preset` only executes modules located inside the repository's `presets/` directory. Loading an external Python file requires explicit opt-in via `--allow-external-preset`.
- **Canonical Path Confinement**: `safe_child_path()`, `safe_stem_filename()`, and `sanitize_filename_prefix()` in `src/angelic_concerto/validator.py` resolve symlinks via `os.path.realpath`, reject null bytes, directory traversal (`..`), path separators, and leading dashes (`-`) across stem outputs, SFZ lookups, SoundCraft imports, and sheet music exports.

### 2. SFZ Parser & PCM Sample Hardening
- **Directory Confinement**: Both `#include` directives and `sample=` paths are resolved and confined under the active sample library root (`allowed_root`); absolute include/sample paths outside the root are rejected.
- **Macro & Structural Resource Caps**: `#define` expansion uses single-pass compiled regex substitution (preventing exponential macro bombs) with strict caps (`MAX_SFZ_DEPTH=12`, `MAX_SFZ_DEFINES=256`, `MAX_SFZ_DEFINE_LEN=512`, `MAX_SFZ_LINE_LEN=16384`, `MAX_SFZ_TOTAL_LINES=100000`, `MAX_SFZ_INCLUDES=256`, `MAX_SFZ_REGIONS=8192`).
- **Numeric Opcode Sanitization**: `_safe_sfz_float()` and `_safe_sfz_int32()` sanitize `NaN`, `Inf`, non-numeric strings, and out-of-range values before building C-ABI `RegionDescC` structs.
- **Safe RIFF `smpl` & Bounded Sample Cache**: `read_wav_smpl_loop()` reads at most 60 bytes of the `smpl` chunk (bounded by `MAX_RIFF_CHUNKS=4096`), validates loop bounds against `MAX_SAMPLE_FRAMES`, and never allocates buffers from untrusted chunk sizes. `load_sample_cached()` verifies `sf.info(key).frames` before decoding and enforces a thread-safe 1 GiB LRU cache cap (`MAX_SAMPLE_CACHE_BYTES`).

### 3. Native Engine Memory & FFI Safety (Rust, Go, C++20)
- **Strict FFI Input Validation**: All three native engines validate pointer nullness, reject `total_frames <= 0` or `total_frames > INT32_MAX / 2` (preventing stereo index multiplication overflow), validate `out_sr` in `(0, 384000]`, clamp/sanitize non-finite (`NaN`/`Inf`) envelope, vibrato, detune, and playback position values, and handle asymmetric null `cc1`/`cc11` pointers safely.
- **Compiler & Static Analysis Hardening**:
  - **Rust** (`engine/rust/`): Zero-warning `cargo clippy --all-targets -- -D warnings`, checked bounds before indexing, explicit finite-value guards.
  - **Go** (`engine/go/`): Clean `go vet ./...`, bounds-checked slices via `unsafe.Slice`, finite-value guards matching Rust/C++20.
  - **C++20** (`engine/orchestra_engine.cpp`, `engine/build_engine.sh`): Compiled with `-fstack-protector-strong -Wall -Wextra -Wformat -Wformat-security` (plus `-D_FORTIFY_SOURCE=2` on Linux), 64-bit frame index arithmetic to prevent signed 32-bit overflow UB, and verified clean under `-Wpedantic -Wconversion -Wsign-conversion -Werror`.
- **Python Bridge Guards**: `build_cc_curve()` sanitizes `NaN`/`Inf` CC points prior to interpolation; `render_one_track()` validates finite track DSP parameters and enforces `MAX_DESKS=16`, `MAX_SFZ_FILES_PER_TRACK=32`, and `MAX_VOICE_EVENTS_PER_TRACK=500000`.

### 4. Outbound LLM & Local SoundCraft RPC Security
- **URL, Redirect & Scheme Enforcement (`agent.py`)**: `_validate_api_url()` requires `https://` for all remote LLM endpoints, blocks embedded URL credentials, and permits cleartext `http://` only on loopback hosts (`127.0.0.1`, `localhost`, `::1`) when `--provider lmstudio` is explicitly chosen. `_build_safe_opener()` excludes `file://`/`ftp://` handlers and installs `_NoRedirectHandler` to prevent 3xx redirect SSRF or HTTPS downgrade.
- **Credential Isolation & Transport Hygiene**:
  - Gemini authenticates via the `x-goog-api-key` HTTP header (never in URL query strings).
  - LM Studio uses `LMSTUDIO_API_KEY` (default `"lm-studio"`) and never forwards `OPENAI_API_KEY` to local/plaintext servers.
  - Model identifiers are validated against `_MODEL_NAME_RE` (`^[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}$`).
  - HTTP responses are capped at `MAX_HTTP_RESPONSE_BYTES` (4 MiB), and JSON serialization uses `allow_nan=False`.
- **SoundCraft Localhost RPC & Cache Hygiene (`soundcraft_bridge.py`)**:
  - Control port parsing is bounded (`readline(8192)`, port validated in `1..65535`); JSON-RPC responses are capped at 16 MiB (`MAX_RPC_LINE_BYTES`) and serialized with `allow_nan=False`.
  - `_clear_cached_session_audio_files()` refuses symlinked `Audio Files/` directories and deletes only regular `.wav` files (never recursing or following symlinks).
  - `open_session_in_soundcraft()` validates the `.scraft` extension and target existence before invoking macOS `open`.
  - `encode_mp3()` passes absolute paths, validates bitrates (`^[0-9]{2,3}k$`), and restricts FFmpeg ID3 tags to an explicit 9-key allowlist (`ALLOWED_MP3_METADATA_KEYS`).

### 5. Export, Visualization & Supply-Chain Hardening
- **Sheet Music & `.mxl` Safety (`sheet_music.py`)**: `META-INF/container.xml` is serialized via `xml.etree.ElementTree` (preventing XML attribute injection), prefixes are sanitized with `sanitize_filename_prefix()`, layout parameters are checked against `VALID_SHEET_LAYOUTS`, and total bar counts are capped at `MAX_TOTAL_BARS=2048`.
- **Video & Subprocess Safety (`video_export.py`)**: Enforces upper bounds on video dimensions (`7680x4320`), FPS (`1..120`), strip canvas width (`120000 px`), bar count (`MAX_VIDEO_BARS=2048`), and icon image dimensions (`MAX_ICON_DIM=4096`); validates `x264` presets against `VALID_X264_PRESETS`; adds timeouts to `sips`/`ffprobe`/`ffmpeg` probe subprocesses; and resolves input/output paths with `os.path.abspath()`.
- **QC & Temporary Directories (`qc.py`)**: Matplotlib uses a private `0700` per-process temporary `MPLCONFIGDIR` (replacing shared `/tmp/mpl`); `analyze_master()` rejects zero-frame or invalid sample-rate WAVs; `analyze_stem_separation()` skips symlinked `.wav` files.
- **Pinned Sample Library Supply Chain (`scripts/setup_samples.sh`)**: Fetches Sonatina Symphonic Orchestra (`peastman/sso`) at pinned commit `825e240ee518103e11903c49f42983914ed713cc` into an isolated `mktemp -d` staging directory, verifies the checked-out commit hash matches before moving it atomically into place, and cleans up automatically on error.

## Verification

Run the full security and verification suite locally:

```bash
bash engine/build_engine.sh --backend all
cargo test --manifest-path engine/rust/Cargo.toml
cargo clippy --manifest-path engine/rust/Cargo.toml --all-targets -- -D warnings
(cd engine/go && go test -v ./... && go vet ./...)
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

## Reporting a Vulnerability

If you discover a security vulnerability in Angelic Concerto, please do not disclose it in a public GitHub issue before maintainers have had a chance to investigate and patch it. Report vulnerabilities privately via GitHub Security Advisories on `loudest/angelic-concerto` with reproduction steps, affected files, and impact assessment.
