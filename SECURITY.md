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
- **Bundled-Only Presets by Default**: `angelic-concerto compose --preset` only executes `.py` modules located inside the repository's `presets/` directory. Loading an external Python file requires explicit opt-in via `--allow-external-preset`.
- **Canonical Path Confinement & Bounded JSON**: `safe_child_path()`, `safe_stem_filename()`, `sanitize_filename_prefix()`, and `load_json_bounded()` (64 MiB regular-file cap rejecting non-standard `NaN`/`Infinity` JSON constants) in `src/angelic_concerto/validator.py` resolve symlinks via `os.path.realpath`, reject null bytes, directory traversal (`..`), path separators, and leading dashes (`-`) across stem outputs, SFZ lookups, SoundCraft imports, and sheet music exports. `render_score()` ignores untrusted embedded `out_dir` paths inside `score.json` and caps track counts (`MAX_SCORE_TRACKS=128`).

### 2. SFZ Parser & PCM Sample Hardening
- **Directory Confinement**: Both `#include` directives, `default_path`, and `sample=` paths are resolved and confined under the active sample library root (`allowed_root`); absolute or escaping paths are rejected.
- **Macro & Structural Resource Caps**: `_preprocess_sfz()` verifies regular-file status and file size (`MAX_SFZ_FILE_BYTES=8 MiB`), reads lines via bounded `readline(MAX_SFZ_LINE_LEN + 1)`, and expands `#define` macros via single-pass compiled regex substitution (`MAX_SFZ_DEPTH=12`, `MAX_SFZ_DEFINES=256`, `MAX_SFZ_DEFINE_LEN=512`, `MAX_SFZ_LINE_LEN=16384`, `MAX_SFZ_TOTAL_LINES=100000`, `MAX_SFZ_INCLUDES=256`, `MAX_SFZ_REGIONS=8192`).
- **Numeric Opcode Sanitization**: `_safe_sfz_float()`, `_safe_sfz_int32()`, and bounded-digit `parse_note()` sanitize `NaN`, `Inf`, booleans, overflows, non-numeric strings, and out-of-range values before building C-ABI `RegionDescC` structs.
- **Safe RIFF `smpl` & Bounded Sample Cache**: `read_wav_smpl_loop()` reads at most 60 bytes of the `smpl` chunk (bounded by `MAX_RIFF_CHUNKS=4096`) and validates loop bounds against `MAX_SAMPLE_FRAMES`. `load_sample_cached()` verifies `info.frames` (`<= MAX_SAMPLE_FRAMES`), `info.channels` (`1..8`, blocking multi-channel FLAC/WAV decompression bombs), and `info.samplerate` (`8000..384000`) before decoding, scrubs non-finite float32 PCM samples, and enforces a thread-safe 1 GiB LRU cache cap (`MAX_SAMPLE_CACHE_BYTES`).

### 3. Native Engine Memory & FFI Safety (Rust, Go, C++20)
- **Strict FFI Input Validation & Arithmetic Safety**: All three native engines validate pointer nullness (plus pointer alignment in Rust), cap element counts (`MAX_FFI_SAMPLES=65536`, `MAX_FFI_REGIONS=262144`, `MAX_FFI_EVENTS=2000000`), cap CC block slices to `(total_frames >> 6) + 2`, reject `total_frames <= 0` or `total_frames > INT32_MAX / 2`, validate `out_sr` in `(0, 384000]`, use overflow-safe loop range checks (`loop_end > loop_start && (loop_end - loop_start) > 512`), clamp `sample_cubic()` positions, sanitize `cc1`/`cc11` before `calc_xf()`, scrub non-finite PCM samples before IIR filter updates (preventing permanent filter poisoning), and handle asymmetric null `cc1`/`cc11` pointers safely.
- **Compiler & Static Analysis Hardening**:
  - **Rust** (`engine/rust/`): Zero-warning `cargo clippy --all-targets -- -D warnings`, checked bounds & alignment before `from_raw_parts`, explicit finite-value guards.
  - **Go** (`engine/go/`): Built with `-trimpath`, clean `go vet ./...`, bounded slices via `unsafe.Slice`, finite-value guards matching Rust/C++20.
  - **C++20** (`engine/orchestra_engine.cpp`, `engine/build_engine.sh`): Compiled with `-fstack-protector-strong -Wall -Wextra -Wconversion -Wsign-conversion -Wformat -Wformat-security` (plus `-D_FORTIFY_SOURCE=2 -Wl,-z,relro,-z,now -Wl,-z,noexecstack` on Linux), unsigned/64-bit arithmetic preventing signed 32-bit overflow UB, and verified clean under `-Wpedantic -Werror`.
- **Python Bridge Guards**: `get_native_lib()` uses a thread-safe cache lock; `build_cc_curve()` bounds point counts and sanitizes `NaN`/`Inf`; `render_one_track()` validates bounded track DSP parameters/overrides and enforces `MAX_DESKS=16`, `MAX_SFZ_FILES_PER_TRACK=32`, and `MAX_VOICE_EVENTS_PER_TRACK=500000`.

### 4. Outbound LLM & Local SoundCraft RPC Security
- **URL, TLS, Redirect & Scheme Enforcement (`agent.py`)**: `_validate_api_url()` requires `https://` for all remote LLM endpoints, rejects control characters, embedded credentials, query/fragment suffixes, and cloud metadata / link-local / unspecified / multicast hosts (`169.254.169.254`, `metadata.google.internal`, `fe80::/10`, `0.0.0.0`, etc.), and permits cleartext `http://` only on loopback hosts (`127.0.0.1`, `localhost`, `::1`) when `--provider lmstudio` is explicitly chosen. `_build_safe_opener()` enforces TLS 1.2+ (`ssl.TLSVersion.TLSv1_2`), excludes `file://`/`ftp://` handlers, and installs `_NoRedirectHandler` to prevent 3xx redirect SSRF or HTTPS downgrade.
- **Credential Isolation & Transport Hygiene**:
  - Gemini authenticates via the `x-goog-api-key` HTTP header (never in URL query strings) and validates models against a strict path-safe regex (`^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$`, blocking `/` and `:`).
  - LM Studio uses `LMSTUDIO_API_KEY` (default `"lm-studio"`) and never forwards `OPENAI_API_KEY` to local/plaintext servers; API keys are checked against CR/LF/NUL header injection.
  - HTTP responses are capped at `MAX_HTTP_RESPONSE_BYTES` (4 MiB), JSON extraction scans fences linearly (preventing ReDoS), JSON serialization uses `allow_nan=False`, and `max_qc_passes` is bounded to `[1, 5]`.
- **SoundCraft Localhost RPC & Cache Hygiene (`soundcraft_bridge.py`)**:
  - Control port startup enforces the 30-second deadline with `select.select()`, reaps timed-out subprocesses, and drains stdout in a background thread to avoid pipe deadlocks. JSON-RPC responses are capped at 16 MiB (`MAX_RPC_LINE_BYTES`), checked for dict type and matching request `id`, and serialized with `allow_nan=False`.
  - `_clear_cached_session_audio_files()` refuses symlinked `Audio Files/` directories and deletes only regular `.wav` files (never recursing or following symlinks).
  - `open_session_in_soundcraft()` validates `.scraft` and `.app` paths plus target existence before invoking macOS `open` with a 30-second timeout.
  - `encode_mp3()` passes absolute paths with `-protocol_whitelist file`, validates bitrates (`^[0-9]{2,3}k$`), enforces a 600-second timeout, and restricts FFmpeg ID3 tags to an explicit 9-key allowlist (`ALLOWED_MP3_METADATA_KEYS`, capped at 512 chars).

### 5. Export, Visualization & Supply-Chain Hardening
- **Sheet Music & `.mxl` Safety (`sheet_music.py`)**: `META-INF/container.xml` is serialized via `xml.etree.ElementTree` (preventing XML attribute injection), XML 1.0 control characters are stripped from text nodes, prefixes are sanitized with `sanitize_filename_prefix()`, layouts are checked against `VALID_SHEET_LAYOUTS`, BPM (`10..400`), MIDI tempo (`1..0xFFFFFF`), and bar counts (`MAX_TOTAL_BARS=2048`) are bounded.
- **Video & Subprocess Safety (`video_export.py`)**: Enforces upper bounds on video dimensions (`7680x4320`), FPS (`1..120`), strip canvas width (`120000 px`), bar count (`MAX_VIDEO_BARS=2048`), icon dimensions (`MAX_ICON_DIM=4096`), audio channel/frame limits, and finite `start_sec`/`duration_sec`/`fader_db`; validates `x264` presets against `VALID_X264_PRESETS`; restricts FFmpeg inputs via per-input `-protocol_whitelist pipe,fd` / `-protocol_whitelist file`; guarantees temp-directory cleanup and process reaping on error.
- **QC & Temporary Directories (`qc.py`)**: Matplotlib uses a private `0700` per-process temporary `MPLCONFIGDIR`; `analyze_master()` and `analyze_stem_separation()` validate WAV headers via `sf.info()` (sample rate, frames, channels) before decoding, clamp segment slices cleanly, and skip symlinked `.wav` files.
- **Pinned Sample Library Supply Chain (`scripts/setup_samples.sh`)**: Rejects invalid, leading-dash, root, or pre-existing symlink/target paths, fetches Sonatina Symphonic Orchestra (`peastman/sso`) at pinned commit `825e240ee518103e11903c49f42983914ed713cc` into an isolated `mktemp -d` staging directory with git hooks/symlinks/submodules/file-protocol disabled (`-c core.hooksPath=/dev/null -c core.symlinks=false -c submodule.recurse=false -c protocol.file.allow=never`), verifies `FETCH_HEAD` matches the pinned SHA **before** checkout, and moves atomically into place.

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
