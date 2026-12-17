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
2. **5-Tier Physical Stage Depth (`hall_tier`)**:
   - `stage_spotlight` (`wet=0.11`, `pre=4.5 ms`, `RT60=0.78 s`): Concert Grand Piano & front soloists.
   - `front_strings` (`wet=0.16`, `pre=7.5 ms`, `RT60=0.95 s`): Strings (preserves crisp bow rosin).
   - `mid_winds_keys` (`wet=0.21`, `pre=13.0 ms`, `RT60=1.25 s`): Woodwinds, Harp, Marimba, Vibraphone, Celesta.
   - `rear_brass_perc` (`wet=0.26`, `pre=19.0 ms`, `RT60=1.60 s`): Wagnerian Brass, Timpani, Gran Cassa, Snare, Cymbals, Tam-Tam.
   - `cathedral_loft` (`wet=0.33`, `pre=26.0 ms`, `RT60=2.15 s`): 80-Voice Double Opera Choir & 5-Rank Cathedral Pipe Organ.
3. **SFZ Gotchas to Prevent Artifacts**:
   - Always skip `trigger=release*` and `locc64 > 0` pedal-resonance groups in `parse_sfz`.
   - Never stack two instruments with overlapping key ranges unless intended (e.g., Cathedral Pipe Organ stops stack intentionally; never stack `Chimes.sfz` with `Cymbals & Tamtam.sfz` on `48..60`).
   - Enable `auto_sustain_loop=True` for unlooped SSO sustain strings (`1st/2nd Violins, Violas, Celli, Basses, Solo Violin/Cello`) so long 6–12 second chords loop seamlessly via equal-power Hann crossfading.
   - Keep `release_override=0.85..0.95` on Grand Piano & Pipe Organ and `attack_override=0.055`, `release_override=0.36`, `offset_override=55000` on Staccato Choir shouts.
4. **Fast Partial Re-Renders & Backend Selection (`Rust > Go > C++20`)**:
   - In default `auto` mode, rendering automatically prefers **Rust > Go > C++20**. Override anytime via `--backend rust|go|cpp` or `ANGELIC_ENGINE_BACKEND=rust|go|cpp`.
   - When revising 1-3 instruments, re-render only the changed stems with:
     ```bash
     angelic-concerto render --score output/score.json --out-dir output/stems --only 01_concert_grand_piano.wav --backend rust
     ```
