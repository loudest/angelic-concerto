# Angelic Concerto

**An autonomous AI orchestration harness and compositional skill suite for generating realistic concert grand masterpieces.**

> **Reference Master Sample:** Listen to [**Chronicles of the Mana Tree — Echoes Across Time (7:00)**](https://soundcloud.com/wonaldo/chronicles-of-the-mana-tree) on SoundCloud — composed, rendered across 38 real studio-sampled orchestral stems, mixed on a 49-track **ArtCraft SoundCraft** console, and verified end-to-end by this harness.

---

## Why Angelic Concerto?

Standard MIDI-to-audio pipelines sound thin and mechanical because they rely on compressed General MIDI banks, rigid quantized tempos, single-voice patches, and flat algorithmic reverb. **Angelic Concerto** bridges AI composition with real-world concert hall physics:

1. **Real Studio-Recorded Multi-Articulation Samples (SFZ / WAV / FLAC):** Native support for the open-source **Sonatina Symphonic Orchestra (SSO)** (`3,827` stereo recordings) with dedicated **Legato/Sustain**, **2× Round-Robin Staccato/Spiccato**, **Tremolo**, **Pizzicato**, **Soloists**, **4-Velocity-Layer Concert Grand Piano**, **5-Rank Cathedral Pipe Organ**, **Chromatic Male & Female Opera Choirs**, and **Real Timpani Hits, Rolls & Crescendo Rolls**.
2. **Native C++17 Multi-Desk 200-Person Symphonic DSP Engine (`engine/orchestra_engine.cpp`):** Scales studio recordings to a breathing 200-musician orchestra using multi-desk divisi layering (`desks=2..3`), human onset micro-timing, micro-intonation drift, delayed organic vibrato bloom, Catmull-Rom cubic interpolation, equal-power Hann sustain looping, and dynamic `CC1/CC11` acoustic brightness filtering.
3. **Physical 5-Tier Concert Hall 3D Acoustics (`acoustics.py`):** Applies stage-depth early reflections and stereo hall convolution across 5 tiers (`stage_spotlight`, `front_strings`, `mid_winds_keys`, `rear_brass_perc`, `cathedral_loft`) before unified concert hall mixing.
4. **Autonomous ArtCraft SoundCraft Mixing & Mastering Bridge (`soundcraft_bridge.py`):** Drives SoundCraft headlessly over TCP JSON-RPC (`--no-audio --control 0`) to construct a color-coded 49-track multi-bus console, run a 5-stage true-peak-safe cinema mastering chain (`<= -1.0 dBTP`), verify `session.audio_health`, bounce 48 kHz / 24-bit WAV, encode 320 kbps MP3, and launch the finished `.scraft` session cleanly.
5. **Drop-In Compositional AI Agent Skill Suite (`skills/` + `plugin.json`):** Four modular `SKILL.md` skills (`concert-orchestrator`, `jrpg-symphonic-composer`, `acoustic-hall-engineer`, `symphonic-mastering-qc`) ready for Antigravity, Claude Code, Codex, and custom agent harnesses.

---

## Architecture

```mermaid
flowchart LR
    A["AI Agent + Skill Suite\n(skills/*/SKILL.md)"] --> B["Python Composition API\n(ConductorMap · OrchTrack)"]
    B --> C["Score JSON\n(Multi-Tempo · Rubato · CC1/CC11)"]
    C --> D["Native C++17 SFZ Engine\n(Multi-Desk · Cubic · Vibrato)"]
    S["Real Studio Samples\n(Sonatina SFZ · WAV/FLAC)"] --> D
    D --> E["5-Tier Concert Hall IR\n(FFT Depth Convolution)"]
    E --> F["ArtCraft SoundCraft RPC\n(49-Track Console · 5-Stage Master)"]
    F --> G["Acoustic & Visual QC\n(LUFS · dBTP · Phase · Spectrogram)"]
    G --> H["Deliverables\n(.scraft · 48k/24b WAV · 320k MP3)"]
```

---

## Reference Sample: *Chronicles of the Mana Tree* (`7:00.000`)

Listen on SoundCloud: **[https://soundcloud.com/wonaldo/chronicles-of-the-mana-tree](https://soundcloud.com/wonaldo/chronicles-of-the-mana-tree)**

Reproducible directly from [`presets/chronicles_of_the_mana_tree.py`](presets/chronicles_of_the_mana_tree.py) — an 8-movement, 7-minute *Chrono Trigger × Secret of Mana* symphonic suite (`38` real audio stems → `49`-track SoundCraft console):

| Movement | Time | Tempo & Key | Measured RMS | Orchestration Highlight |
| :--- | :--- | :--- | ---: | :--- |
| **I. Dawn Beneath the Mana Tree** | `0:00.0–0:48.0` | `80 BPM` · D Dorian/Dm | `-21.72 dBFS` | Concert Grand Piano, Solo Flute, Principal Solo Cello, Harp & whispering Strings |
| **II. Wind Scene: 600 AD Ballad** | `0:48.0–1:48.0` | `96 BPM` · A Minor | `-18.22 dBFS` | Piano & Solo Cello handing off to Solo Flute, Oboe, Pizzicato, Marimba & Congas |
| **III. Corridors of the Mana Forest** | `1:48.0–2:36.0` | `120 BPM` · E Dorian/Em | `-14.92 dBFS` | Interlocking 183-sample Marimba, Vibraphone, Celesta, Harp, Piano & Angelic Choir |
| **IV. Scars of Time: Across Eras** | `2:36.0–3:36.0` | `128 BPM` · D Minor | `-14.11 dBFS` | 200-person heroic surge: Concertmaster Violin, Piano, Staccato Strings & Grand Brass |
| **Va–b. Dance of the Eclipse** | `3:36.0–4:36.0` | `144 BPM` · **Em → F♯m** | **`-13.14 dBFS`** | Full symphonic storm + 5-Rank Cathedral Pipe Organ + 80-Voice Choir across key lift |
| **VI. Nocturne: To Far Away Times** | `4:36.0–5:24.0` | `80 BPM` · G Major | `-18.69 dBFS` | Intimate moonlight Concert Grand Piano, Solo Cello, Solo Flute & Cor Anglais duet |
| **VII. Legend of the Mana Tree** | `5:24.0–6:24.0` | `96 BPM` · **D Major** | `-13.40 dBFS` | Radiant D Major sunrise apotheosis uniting all 200 musicians, Piano & Mana Ensemble |
| **VIII. Epilogue: Seed of the World** | `6:24.0–7:00.0` | `60 BPM` · D Major | `-20.70 dBFS` | Gradual sunset taper to Piano, Harp, Celesta & Flute dissolving to `-112.03 dBFS` |

**Verified Master Specs:** `420.000 s` (`20,160,000` samples @ `48 kHz / 24-bit`) · **`-12.30 LUFS`** · Sample Peak **`-1.70 dBFS`** · True Peak **`-1.63 dBTP`** · Crest Factor **`13.97 dB`** · **`0` clips** · `session.audio_health: healthy=true`.

---

## Quickstart

### 1. Clone, Build Engine & Install
```bash
git clone git@github.com:loudest/angelic-concerto.git
cd angelic-concerto

# Compile the native C++17 multi-desk SFZ DSP engine (macOS clang++ / Linux g++)
bash engine/build_engine.sh

# Install the Python package & CLI
python3 -m pip install -e .
```

### 2. Download Open-Source Studio Orchestral Samples
```bash
# Clones Sonatina Symphonic Orchestra (peastman/sso) into ./samples/sso
bash scripts/setup_samples.sh
```

### 3. Run the Autonomous End-to-End Pipeline
```bash
# Reproduces Chronicles of the Mana Tree (7:00):
# compose -> render 38 stems -> mix & bounce in ArtCraft SoundCraft -> QC -> 320k MP3
angelic-concerto run --preset chronicles_of_the_mana_tree --out-dir output/chronicles --open
```

Or run individual stages:
```bash
angelic-concerto compose --preset chronicles_of_the_mana_tree --out output/score.json
angelic-concerto render  --score output/score.json --out-dir output/stems --workers 8
angelic-concerto mix     --score output/score.json --stems output/stems \
                         --session output/master.scraft --wav output/master_48k24b.wav --mp3 output/master_320k.mp3
angelic-concerto qc      --wav output/master_48k24b.wav --score output/score.json --png output/master_qc.png
```

---

## Compositional AI Skill Suite

Angelic Concerto ships as a native **Antigravity Plugin** (`plugin.json` + `rules/AGENTS.md` + `skills/`) and auto-discovered **Workspace Skill Suite** (`.agents/skills.json`):

| Skill | Purpose |
| :--- | :--- |
| [`concert-orchestrator`](skills/concert-orchestrator/SKILL.md) | Master 5-stage autonomous production runbook from concept to verified WAV/MP3/`.scraft` |
| [`jrpg-symphonic-composer`](skills/jrpg-symphonic-composer/SKILL.md) | Multi-tempo `ConductorMap`, rubato, modal harmony, articulation splitting & thematic continuity |
| [`acoustic-hall-engineer`](skills/acoustic-hall-engineer/SKILL.md) | 200-musician multi-desk humanization, SFZ parsing safety & 5-tier concert hall convolution |
| [`symphonic-mastering-qc`](skills/symphonic-mastering-qc/SKILL.md) | ArtCraft SoundCraft RPC console routing, 5-stage true-peak-safe mastering & spectrogram QC |

To use the skills in your agent workspace, open this repository directly (auto-discovered via `.agents/skills.json`) or install it as a plugin pointing to `https://github.com/loudest/angelic-concerto`.

---

## Running Tests

```bash
make test
```

Runs the full automated unit & integration suite (`tests/test_harness.py`), verifying C++ engine compilation, SFZ parsing (`#define`, `#include`, note names, loop regions), native C++ ctypes rendering on synthetic WAV fixtures, 5-tier concert hall IR convolution, exact 420.000 s `ConductorMap` precision for the flagship preset, and acoustic QC reporting.

---

## Documentation
- [Architecture Deep-Dive](docs/ARCHITECTURE.md)
- [200-Person Orchestration & Acoustic Guide](docs/ORCHESTRATION_GUIDE.md)
- [ArtCraft SoundCraft Headless Automation Reference](docs/SOUNDCRAFT_AUTOMATION.md)

## License

Licensed under the [Apache License 2.0](LICENSE). Orchestral samples downloaded via `scripts/setup_samples.sh` are governed by Sonatina Symphonic Orchestra's upstream license (`peastman/sso`).
