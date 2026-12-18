---
name: concert-orchestrator
description: >-
  End-to-end autonomous symphonic production workflow for Angelic Concerto.
  Use when asked to compose, render, mix, master, verify, and export a realistic
  multi-movement concert grand orchestral soundtrack from scratch or from a preset.
---

# Concert Orchestrator

Drives the full **Angelic Concerto** pipeline from compositional concept to verified 48 kHz / 24-bit WAV, 320 kbps MP3, spectrogram QC, and self-contained ArtCraft SoundCraft `.scraft` session.

## Prerequisites

1. Verify the native SFZ DSP engine is compiled with hardened flags (auto preference: **Rust > Go > C++20**):
   ```bash
   bash engine/build_engine.sh                 # builds all available toolchains (Rust, Go, C++20)
   bash engine/build_engine.sh --backend rust  # or --backend go | --backend cpp | --backend all
   ```
2. Verify the Sonatina Symphonic Orchestra (SSO) sample library is present (or download it at its verified pinned commit via atomic staging; override path with `ANGELIC_SSO_DIR` or `--sso-dir`):
   ```bash
   bash scripts/setup_samples.sh
   # or: angelic-concerto setup-sso --dir samples/sso
   ```

## Autonomous 6-Stage Production Workflow

1. **Design the Symphonic Blueprint** *(activate `jrpg-symphonic-composer`)*:
   - Lock exact target duration (e.g., `240.000 s` or `420.000 s`) using `ConductorMap` with clean integer BPMs and expressive rubato per movement.
   - Choose target orchestra size via `--symphony-size` (`small=35`, `medium=65`, `large=100`, `x-large=200`, or any integer `16..200`).
   - Define harmonic modulations, key lifts (`+2`, `+4`), dynamic breathing drops (`6-8 dB` contrast between intimate solo interludes and tutti climaxes), and exact lead-instrument handoffs.
   - Write a Python preset inside `presets/` using `angelic_concerto.composer` and run (external scripts outside `presets/` require explicit `--allow-external-preset`):
     ```bash
     angelic-concerto compose --preset <bundled_preset_name> --out output/score.json --symphony-size large
     ```
2. **Render Real Multi-Desk Orchestral Stems** *(activate `acoustic-hall-engineer`)*:
   - Render all stems in parallel across CPU cores via the compiled Rust, Go, or C++20 engine (auto prefers `Rust > Go > C++20`, override with `--backend rust|go|cpp` or `ANGELIC_ENGINE_BACKEND`) + 5-tier physical concert hall convolution:
     ```bash
     angelic-concerto render --score output/score.json --out-dir output/stems
     ```
   - Inspect per-stem peak and RMS printouts; verify zero silent tracks (`rms > -45 dB`).
3. **Build, Mix & Master in ArtCraft SoundCraft** *(activate `symphonic-mastering-qc`)*:
   - Spawn headless-audio SoundCraft (`--no-audio --control 0`), route all stems to color-coded section buses, apply scoring-stage EQ/compression/sends and the 5-stage true-peak-safe master chain, verify `session.audio_health`, save `.scraft`, and bounce 48 kHz / 24-bit WAV:
     ```bash
     angelic-concerto mix --score output/score.json --stems output/stems \
       --session output/master.scraft --wav output/master_48k24b.wav --mp3 output/master_320k.mp3
     ```
4. **Acoustic & Visual Spectrogram QC**:
   - Run automated verification and inspect the generated waveform/spectrogram image:
     ```bash
     angelic-concerto qc --wav output/master_48k24b.wav --score output/score.json --png output/master_qc.png
     ```
   - Confirm: exact duration, `0` clips (`>= 0.999`), `true_peak_db <= -1.0 dBTP`, loudness in target `-13.5..-11.5 LUFS` (automated gate band `-16.5..-10.5 LUFS`), positive stereo correlation (`>= +0.15`, target `+0.20..+0.75`), clear movement dynamic range (`crest >= 9.5 dB`), and silent final `0.2 s` tail (`<= -55.0 dBFS`, target `<= -60 dBFS`).
   - If any movement feels muddy, harsh, or unbalanced, adjust faders/EQ and re-run `mix` (delete overwritten stem files from `Audio Files/` if any stem was re-rendered!).
5. **Export Sheet Music & Live-Score Video (Optional)** *(activate `sheet-music-and-video-export`)*:
   - Export engraved orchestral or piano sheet music (`.musicxml`, `.mxl`, custom-page `.pdf`, `.mid`) via `angelic-concerto sheet` and synchronized Live-Score + SoundCraft MP4 videos (portrait Reels, landscape, or any custom `--dimensions WxH` with `--max-size-mb`) via `angelic-concerto video`.
6. **Present & Launch**:
   - Open the finished session cleanly in SoundCraft (`open -n -a /Applications/Artcraft/SoundCraft.app --args output/master.scraft`).
   - Report deliverables, orchestra size (`16..200`), active native DSP backend (`rust`, `go`, or `cpp20`), movement timeline, verified loudness/headroom metrics, and session health.
