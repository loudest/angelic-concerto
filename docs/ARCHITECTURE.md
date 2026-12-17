# Angelic Concerto Architecture

Angelic Concerto decouples **musical intelligence**, **real-time-quality offline DSP**, **3D room acoustics**, **DAW mixing/mastering**, and **objective audio verification** into five reproducible stages.

## Stage 1: Expressive Score Composition (`composer.py`)
- **`ConductorMap`** maps musical beats to exact 48 kHz sample offsets across multi-tempo movements while injecting organic sinusoidal phrase rubato (`±4–26 ms`) that always resolves cleanly at bar boundaries.
- **`OrchTrack`** enforces real instrument pitch compasses (`key_range`), humanizes onset timing and velocity, and writes continuous `CC1` (dynamics/timbre) and `CC11` (expression) swell curves.
- Output is a portable, inspectable JSON score (`score.json`) specifying tracks, SFZ mappings, acoustic tier assignments, mixer bus routing, EQ strips, key changes, and cue markers.

## Stage 2: Native Rust / Go / C++20 Multi-Desk SFZ Engine (`engine/rust`, `engine/go`, `engine/orchestra_engine.cpp` + `renderer.py`)
- **`sfz_parser.py`** resolves `#define`, recursive `#include`, `<control>`, `<global>`, `<group>`, `<region>`, velocity/CC1 crossfade zones (`xfin`/`xfout`), round-robin cycling (`seq_position`/`seq_length`), and RIFF `smpl` WAV loop markers. Stereo `.wav` and `.flac` files are cached in RAM via `soundfile`.
- **`render_sfz_track`** (built as a zero-dependency Rust `cdylib`, Go `c-shared`, or C++20 `-O3 -std=c++20` shared library via `bash engine/build_engine.sh`, with automatic runtime preference **Rust > Go > C++20** or explicit `--backend rust|go|cpp` / `ANGELIC_ENGINE_BACKEND`; see [NATIVE_ENGINES.md](NATIVE_ENGINES.md)) runs across Python `ThreadPoolExecutor` workers (releasing the GIL inside `ctypes`) to synthesize all 38+ tracks simultaneously:
  - Exposes uniform backend introspection (`engine_backend_id`, `engine_backend_name`, plus `engine_cpp_standard` on C++20) and passes automated 3-way Rust vs Go vs C++20 audio parity checks (`max_diff < 1e-4`, `rms_diff < 1e-5`).
  - Expands each note into `desks` independent acoustic voices with subtle spread in stage pan, onset timing, detune cents, and delayed vibrato bloom.
  - Uses 4-point Catmull-Rom cubic interpolation for artifact-free resampling (`44.1 kHz -> 48 kHz`) and pitch shifting.
  - Applies equal-power Hann crossfade looping (`3072` samples) so sustained chords hold indefinitely without clicks.
  - Shapes every voice through a live 1-pole / 2-pole dynamic acoustic low-pass filter controlled by `CC1`, `CC11`, velocity, and pitch keytracking.

## Stage 3: 5-Tier Physical Concert Hall Acoustics (`acoustics.py`)
- Generates 5 deterministic 48 kHz stereo impulse responses (`stage_spotlight`, `front_strings`, `mid_winds_keys`, `rear_brass_perc`, `cathedral_loft`) combining early stage reflections with low-mid-coherent, high-decorrelated velvet diffuse tails and air-absorption filtering.
- Convolves each stem via `scipy.signal.fftconvolve` before peak normalization to `target_db` and 24-bit PCM export.

## Stage 4: ArtCraft SoundCraft Console & Mastering (`soundcraft_bridge.py`)
- Spawns ArtCraft SoundCraft in `--no-audio --control 0` mode, connects over loopback TCP JSON-RPC, constructs the color-coded multi-bus mixer, imports all 24-bit stems, inserts per-track EQ/compression, wires Hall Reverb & Crystal Echo sends, applies the 5-stage true-peak-safe Master chain, saves a self-contained `.scraft` project, verifies `session.audio_health`, bounces 48 kHz / 24-bit stereo WAV, and cleanly quits.

## Stage 5: Acoustic & Visual QC (`qc.py`)
- Measures sample duration, peak dBFS, RMS dBFS, crest factor, clip count, NaN/Inf integrity, silent final 0.2s floor, per-movement stereo phase correlation, and 5-band PSD energy (`Sub`, `Low`, `Mid`, `Hi-Mid`, `Air`), exporting a publication-grade waveform + spectrogram PNG for visual audit.
