# Angelic Concerto Architecture

Angelic Concerto decouples **musical intelligence**, **N-size orchestral scaling**, **real-time-quality offline DSP**, **3D room acoustics**, **DAW mixing/mastering**, **objective audio verification**, and **sheet music / live-score video publishing** into six reproducible stages.

## Stage 1: Expressive Score Composition & N-Size Scaling (`composer.py`, `blueprint_compiler.py`, `symphony_size.py`)
- **`ConductorMap`** maps musical beats to exact 48 kHz sample offsets across multi-tempo movements while injecting organic multi-scale phrase rubato (`±4-26 ms`) that stays strictly monotonic and always resolves to `0.000 s` at movement boundaries.
- **`OrchTrack`** enforces real instrument pitch compasses (`key_range`), humanizes onset timing and velocity, and writes continuous `CC1` (dynamics/timbre) and `CC11` (expression) swell curves.
- **`symphony_size.py`** scales any blueprint or compiled score to an exact `N`-musician orchestra (`16` minimum 4-family chamber symphony to `200` maximum grand symphony; presets `small=35`, `medium=65`, `large=100`, `x-large=200`), Hamilton-apportioning section rosters and smoothly adjusting multi-desk counts, stereo spread, intonation detune, timing jitter, hall wetness, and chamber instrumentation.
- Output is a portable, inspectable JSON score (`score.json`) specifying tracks, SFZ mappings, symphony roster profile, acoustic tier assignments, mixer bus routing, EQ strips, key changes, and cue markers.

## Stage 2: Native Rust / Go / C++20 Multi-Desk SFZ Engine (`engine/rust`, `engine/go`, `engine/orchestra_engine.cpp` + `renderer.py`)
- **`sfz_parser.py`** resolves single-pass `#define`, confined recursive `#include` and `sample=` paths (`allowed_root`), `<control>`, `<global>`, `<group>`, `<region>` (capped at `8,192` regions), velocity/CC1 crossfade zones (`xfin`/`xfout`), round-robin cycling (`seq_position`/`seq_length`), sanitized numeric opcodes (`_safe_sfz_float`/`_safe_sfz_int32`), and bounded 60-byte RIFF `smpl` WAV loop markers. Stereo `.wav` and `.flac` files are validated for frame limits and cached in a thread-safe 1 GiB LRU cache via `soundfile`.
- **`render_sfz_track`** (built as a zero-dependency Rust `cdylib`, Go `c-shared`, or hardened C++20 `-O3 -std=c++20 -fstack-protector-strong` shared library via `bash engine/build_engine.sh`, with automatic runtime preference **Rust > Go > C++20** or explicit `--backend rust|go|cpp` / `ANGELIC_ENGINE_BACKEND`; see [NATIVE_ENGINES.md](NATIVE_ENGINES.md)) runs across Python `ThreadPoolExecutor` workers (releasing the GIL inside `ctypes`) to synthesize all 38+ tracks simultaneously:
  - Validates FFI pointers, rejects out-of-range frame counts (`> INT32_MAX / 2`) and sample rates (`> 384 kHz`), handles asymmetric null `cc1`/`cc11` pointers, and sanitizes non-finite inputs across all three backends.
  - Exposes uniform backend introspection (`engine_backend_id`, `engine_backend_name`, plus `engine_cpp_standard` on C++20) and passes automated 3-way Rust vs Go vs C++20 audio parity checks (`max_diff < 1e-4`, `rms_diff < 1e-5`).
  - Expands each note into `desks` independent acoustic voices with subtle spread in stage pan, onset timing, detune cents, and delayed vibrato bloom.
  - Uses 4-point Catmull-Rom cubic interpolation for artifact-free resampling (`44.1 kHz -> 48 kHz`) and pitch shifting.
  - Applies equal-power sine/cosine crossfade looping (`3072` samples) so sustained chords hold indefinitely without clicks.
  - Shapes every voice through a live 1-pole / 2-pole dynamic acoustic low-pass filter controlled by `CC1`, `CC11`, velocity, and pitch keytracking.

## Stage 3: 5-Tier Physical Concert Hall Acoustics (`acoustics.py`)
- Generates 5 deterministic 48 kHz stereo impulse responses (`stage_spotlight`, `front_strings`, `mid_winds_keys`, `rear_brass_perc`, `cathedral_loft`) combining early stage reflections with low-mid-coherent, high-decorrelated velvet diffuse tails and air-absorption filtering.
- Convolves each stem via `scipy.signal.fftconvolve` before peak normalization to `target_db` and 24-bit PCM export.

## Stage 4: ArtCraft SoundCraft Console & Mastering (`soundcraft_bridge.py`)
- Spawns ArtCraft SoundCraft in `--no-audio --control 0` mode with bounded control-port parsing (`1..65535`), connects over loopback TCP JSON-RPC (`allow_nan=False`, 16 MiB response cap), constructs the color-coded multi-bus mixer, imports canonicalized 24-bit stems (`safe_stem_filename`/`safe_child_path`), inserts per-track EQ/compression, wires Hall Reverb & Crystal Echo sends, applies the 5-stage true-peak-safe Master chain, saves a self-contained `.scraft` project, verifies `session.audio_health`, bounces 48 kHz / 24-bit stereo WAV, encodes 320 kbps MP3 via validated FFmpeg bitrates and ID3 tag allowlists, and cleanly quits.

## Stage 5: Acoustic & Visual QC (`qc.py`)
- Validates non-empty WAV inputs (`sr > 0`, `frames > 0`), skips symlinked stems during separation analysis, isolates Matplotlib cache state inside a private `0700` per-process temporary directory (`MPLCONFIGDIR`), and measures sample duration, peak dBFS, RMS dBFS, crest factor, clip count, NaN/Inf integrity, silent final 0.2s floor, per-movement stereo phase correlation, and 5-band PSD energy (`Sub`, `Low`, `Mid`, `Hi-Mid`, `Air`), exporting a publication-grade waveform + spectrogram PNG for visual audit.

## Stage 6: Sheet Music Engraving & Live-Score Video Export (`sheet_music.py` + `video_export.py`)
- **`sheet_music.py`** exports measure-balanced MusicXML 4.0 (`.musicxml`), compressed `.mxl` (with `ElementTree`-serialized `META-INF/container.xml`), multi-track Standard MIDI (`.mid`), and vector `.pdf` scores (`full`, `condensed`, and `piano` layouts) with sanitized prefixes, layout allowlists, `MAX_TOTAL_BARS=2048`, and custom physical print/tablet page sizes (`--page-size letter|a4|a3|tabloid|concert|conductor|ipad|WxH[in|mm|cm|pt]`).
- **`video_export.py`** renders sample-locked synchronized MP4 videos pairing a live scrolling 3-staff engraved score (with glowing active noteheads, pitch pills, and live key signatures) directly above ArtCraft SoundCraft multitrack waveforms, stereo VU meters, a 48-band FFT spectrum analyzer, and the bus console. Enforces resolution (`<= 7680x4320`), FPS (`1..120`), strip canvas (`<= 120000 px`), bar (`<= 2048`), and icon (`<= 4096 px`) bounds, `x264` preset allowlists, subprocess timeouts, and `os.path.abspath()` FFmpeg path hygiene alongside `--fit contain|cover|stretch` and 2-pass `--max-size-mb` compression.

## Stage-by-Stage CLI Commands
Run any individual stage directly instead of `angelic-concerto run`:
```bash
angelic-concerto setup-sso --dir samples/sso
angelic-concerto compose --preset aeterna_fantasia_ff200 --out output/score.json --symphony-size large
angelic-concerto sheet   --score output/score.json --out-dir output/sheet_music --formats musicxml mxl pdf mid
angelic-concerto render  --score output/score.json --out-dir output/stems --sso-dir "samples/sso/Sonatina Symphonic Orchestra" --workers 8 --backend rust
angelic-concerto mix     --score output/score.json --stems output/stems --soundcraft-bin /Applications/Artcraft/SoundCraft.app/Contents/MacOS/SoundCraft \
                         --session output/master.scraft --wav output/master_48k24b.wav --mp3 output/master_320k.mp3
angelic-concerto qc      --wav output/master_48k24b.wav --score output/score.json --png output/master_qc.png
angelic-concerto video   --score output/score.json --stems output/stems --wav output/master_48k24b.wav \
                         --out output/live_score_1080p.mp4 --dimensions 1920x1080 --fps 30 --icon /path/to/icon.png
```

### Environment Variables
- `ANGELIC_SSO_DIR`: Default path to `Sonatina Symphonic Orchestra` (overridden by `--sso-dir`).
- `ANGELIC_ENGINE_BACKEND`: Default native backend (`auto`, `rust`, `go`, `cpp`; overridden by `--backend`).
- `ANGELIC_SOUNDCRAFT_BIN`: Default ArtCraft SoundCraft executable path (overridden by `--soundcraft-bin`).

## Defense-in-Depth & Security Architecture
- See [`SECURITY.md`](../SECURITY.md) for the complete threat model and security control matrix covering bundled-only preset sandboxing (`--allow-external-preset`), canonical path confinement, SFZ/RIFF hardening, native FFI validation, HTTPS-only/no-redirect LLM clients (`x-goog-api-key` + isolated `LMSTUDIO_API_KEY`), and pinned-commit SSO sample verification.

---

## Related Guides
- [Autonomous AI Maestro Agent](MAESTRO_AGENT.md)
- [Native DSP Engines (Rust, Go, C++20)](NATIVE_ENGINES.md)
- [ArtCraft SoundCraft Automation](SOUNDCRAFT_AUTOMATION.md)
- [Sheet Music & Live-Score Video Export](SHEET_MUSIC_AND_VIDEO.md)
- [Back to README](../README.md)
