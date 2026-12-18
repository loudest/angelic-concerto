---
name: acoustic-hall-engineer
description: >-
  Acoustic realism and multi-desk SFZ rendering skill for scaling studio samples into
  a breathing 200-person symphony orchestra. Use when configuring desks, vibrato bloom,
  SFZ overrides, pitch-range safety, or 5-tier concert hall depth convolution.
---

# Acoustic Hall & Multi-Desk SFZ Engineer

Transforms individual studio SFZ recordings into a cohesive, photorealistic 200-musician Suntory Hall / Abbey Road Studio 1 recording using the ABI-compatible native SFZ DSP engine (`engine/rust` 1st priority, `engine/go` 2nd priority, `engine/orchestra_engine.cpp` 3rd priority), `sfz_parser.py`, and `acoustics.py`.

## Ensemble Scaling Rules (16 to 200 Musicians)

0. **N-Size Symphony Presets (`symphony_size.py` / `--symphony-size`)**:
   - Range: `MIN_SYMPHONY_SIZE = 16` (minimum complete 4-family chamber symphony) to `MAX_SYMPHONY_SIZE = 200` (`x-large` grand symphony).
   - Named presets: `small` (`35`), `medium` (`65`), `large` (`100`), `x-large` (`200`), or any integer `N` in `[16, 200]`.
   - Scales multi-desk counts (`1` desk for small/chamber up to 40, `2` for medium/large 41-120, `3` for x-large 121-200 strings), `pan_spread`, `detune_cents`, `timing_ms`, and `hall_wet_scale` smoothly while keeping soloists at `1` desk.

1. **Multi-Desk Divisi Layering (`desks`)**:
   - **Large String Sections (20–32 players):** `desks=3`, `pan_spread=0.16..0.20`, `detune_cents=4.5..5.2`. Use `timing_ms=13..14` on legato swells and tighter `timing_ms=5.5..6.0` on staccato ostinatos so rhythmic attacks stay razor-sharp.
   - **Grand Brass (6–8 Horns/Trumpets/Trombones) & 80-Voice Choir:** `desks=2`, `pan_spread=0.20..0.45`, `detune_cents=4.2..6.0`.
   - **Featured Soloists (Concert Grand Piano, Solo Violin, Solo Cello, Solo Flute, Cor Anglais, Timpani):** `desks=1`, tight timing (`3.0..5.0 ms`), subtle vibrato on bowed/wind leads (`vib_depth=13..18 cents`, `vib_delay=0.18..0.22 s`).
2. **5-Tier Physical Stage Depth (`hall_tier` in `acoustics.py`)**:
   - Stage-depth early reflections + tight high-passed diffuse body (`185..260 Hz` HPF), calibrated so SoundCraft's unified concert hall reverb supplies the cohesive hall tail without double-reverb wash:
   - `stage_spotlight` (`wet=0.065`, `pre=3.2 ms`, `RT60=0.36 s`, `HPF=185 Hz`): Concert Grand Piano & front soloists.
   - `front_strings` (`wet=0.095`, `pre=6.5 ms`, `RT60=0.48 s`, `HPF=200 Hz`): Strings (preserves crisp bow rosin).
   - `mid_winds_keys` (`wet=0.125`, `pre=11.5 ms`, `RT60=0.64 s`, `HPF=220 Hz`): Woodwinds, Harp, Marimba, Vibraphone, Celesta.
   - `rear_brass_perc` (`wet=0.155`, `pre=17.5 ms`, `RT60=0.84 s`, `HPF=240 Hz`): Wagnerian Brass, Timpani, Gran Cassa, Snare, Cymbals, Tam-Tam.
   - `cathedral_loft` (`wet=0.180`, `pre=23.5 ms`, `RT60=1.05 s`, `HPF=260 Hz`): 80-Voice Double Opera Choir & 5-Rank Cathedral Pipe Organ.
3. **SFZ Gotchas to Prevent Artifacts**:
   - Always skip `trigger=release*` and `locc64 > 0` pedal-resonance groups in `parse_sfz`.
   - Never stack two instruments with overlapping key ranges unless intended (e.g., Cathedral Pipe Organ stops stack intentionally; never stack `Chimes.sfz` with `Cymbals & Tamtam.sfz` on `48..60`).
   - Enable `auto_sustain_loop=True` for unlooped SSO sustain strings (`1st/2nd Violins, Violas, Celli, Basses, Solo Violin/Cello`) so long 6-12 second chords loop seamlessly via equal-power sine/cosine crossfading.
   - Keep `release_override=0.85..0.95` on Grand Piano & Pipe Organ and `attack_override=0.055`, `release_override=0.36`, `offset_override=55000` on Staccato Choir shouts.
4. **SFZ Parser & Native FFI Security Invariants**:
   - `parse_sfz(..., allowed_root=sso_dir)` confines all `#include` and `sample=` paths canonically inside the sample library root, expands `#define` macros in a single pass (caps: depth `12`, defines `256`, lines `100,000`, includes `256`, regions `8,192`), sanitizes non-finite/out-of-range numeric opcodes (`_safe_sfz_float`/`_safe_sfz_int32`), caps RIFF `smpl` reads to 60 bytes, validates WAV frame counts against `MAX_SAMPLE_FRAMES`, and enforces a thread-safe 1 GiB LRU sample cache.
   - `render_one_track()` validates stem filenames (`safe_stem_filename`), enforces `desks` in `[1, 16]`, caps `sfz_files` (`<= 32`) and expanded voice events (`<= 500,000`), sanitizes `NaN`/`Inf` CC automation points in `build_cc_curve()`, and passes validated buffers to Rust, Go, or C++20 engines that guard against null/asymmetric CC pointers, frame/SR overflow, and non-finite inputs.
5. **Fast Partial Re-Renders & Backend Selection (`Rust > Go > C++20`)**:
   - In default `auto` mode, rendering automatically prefers **Rust > Go > C++20**. Override anytime via `--backend rust|go|cpp` or `ANGELIC_ENGINE_BACKEND=rust|go|cpp`.
   - When revising 1-3 instruments, re-render only the changed stems with:
     ```bash
     angelic-concerto render --score output/score.json --out-dir output/stems --only 01_concert_grand_piano.wav --backend rust
     ```
