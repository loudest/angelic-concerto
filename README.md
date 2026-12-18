# Angelic Concerto

**An autonomous AI orchestration harness, Maestro agent, and compositional skill suite for generating realistic concert grand masterpieces.**

> **Reference Master Sample:** Watch the full 7-minute [**Live-Score + ArtCraft SoundCraft Video on YouTube**](https://www.youtube.com/watch?v=Ekl1jKp4d5w) or listen to [**Chronicles of the Mana Tree: Echoes Across Time (7:00)**](https://soundcloud.com/wonaldo/chronicles-of-the-mana-tree) on SoundCloud, composed, rendered across 38 real studio-sampled orchestral stems, mixed on a 49-track **ArtCraft SoundCraft** console, and verified end-to-end by this harness.

---

## Why Angelic Concerto?

Standard MIDI-to-audio pipelines sound thin and mechanical because they rely on compressed General MIDI banks, rigid quantized tempos, single-voice patches, and flat algorithmic reverb. **Angelic Concerto** combines an **Autonomous AI Maestro Agent**, **real studio-recorded orchestral samples**, and **concert hall physics**:

1. **Autonomous AI Maestro Agent (`agent.py`, `angelic-concerto agent`, `agents/angelic-maestro.md`):** Takes any natural-language musical brief, dynamically loads the full 6-skill compositional suite (`rules/AGENTS.md` + `skills/*/SKILL.md`), plans an original multi-movement **Symphonic Blueprint** via **Gemini, OpenAI, Anthropic, local LM Studio, or zero-key offline mode**, scales to any orchestra size `N` (`16..200`: `small`, `medium`, `large=100`, `x-large=200`), compiles safely with zero `exec()`, renders all stems via native **Rust > Go > C++20**, mixes & masters in SoundCraft, runs quantitative QC, and auto-polishes failing mastering gates in a closed loop.
2. **Real Studio-Recorded Multi-Articulation Samples (SFZ / WAV / FLAC):** Native support for the open-source **Sonatina Symphonic Orchestra (SSO)** (`3,827` stereo recordings) with dedicated **Legato/Sustain**, **2× Round-Robin Staccato/Spiccato**, **Tremolo**, **Pizzicato**, **Soloists**, **4-Velocity-Layer Concert Grand Piano**, **5-Rank Cathedral Pipe Organ**, **Chromatic Male & Female Opera Choirs**, and **Real Timpani Hits, Rolls & Crescendo Rolls**.
3. **Native Rust / Go / C++20 Multi-Desk 200-Person Symphonic DSP Engine (`engine/rust`, `engine/go`, & `engine/orchestra_engine.cpp`):** Scales studio recordings to a breathing 200-musician orchestra using multi-desk divisi layering (`desks=2..3`), human onset micro-timing, micro-intonation drift, delayed organic vibrato bloom, Catmull-Rom cubic interpolation, equal-power Hann sustain looping, and dynamic `CC1/CC11` acoustic brightness filtering. Automatic backend preference order is **Rust > Go > C++20**, or override explicitly via `--backend rust|go|cpp` or `ANGELIC_ENGINE_BACKEND`.
4. **Physical 5-Tier Concert Hall 3D Acoustics (`acoustics.py`):** Applies stage-depth early reflections and stereo hall convolution across 5 tiers (`stage_spotlight`, `front_strings`, `mid_winds_keys`, `rear_brass_perc`, `cathedral_loft`) before unified concert hall mixing.
5. **Autonomous ArtCraft SoundCraft Mixing & Mastering Bridge (`soundcraft_bridge.py`):** Drives SoundCraft headlessly over TCP JSON-RPC (`--no-audio --control 0`) to construct a color-coded multi-bus console, run a 5-stage true-peak-safe cinema mastering chain (`<= -1.0 dBTP`), verify `session.audio_health`, bounce 48 kHz / 24-bit WAV, encode 320 kbps MP3, and launch the finished `.scraft` session cleanly.
6. **Drop-In Native Plugin Agent & 6-Skill Suite (`plugin.json` + `agents/` + `skills/`):** Ships with the native `angelic-maestro` subagent definition, vector plugin icon (`assets/logo.svg`), workspace rules, and 6 modular `SKILL.md` skills (including sheet music & custom-dimension live-score video export) ready for Antigravity, Claude Code, Codex, and custom harnesses.

---

## Architecture

```mermaid
flowchart LR
    U["Natural-Language Brief\nor Flagship Preset"] --> A["Angelic Maestro Agent\n(Gemini / OpenAI / Claude / LM Studio / Local)"]
    K["Plugin Skill Suite\n(rules/AGENTS.md · 6 skills/*/SKILL.md)"] --> A
    A --> V["Blueprint Validator & N-Size Scaler\n(16..200 Musicians · Zero exec)"]
    V --> C["Score JSON\n(ConductorMap · Rubato · CC1/CC11)"]
    C --> D["Native Rust / Go / C++20 SFZ Engine\n(Multi-Desk · Cubic · Vibrato)"]
    S["Real Studio Samples\n(Sonatina SFZ · WAV/FLAC)"] --> D
    D --> E["5-Tier Concert Hall IR\n(FFT Depth Convolution)"]
    E --> F["ArtCraft SoundCraft RPC\n(Multi-Bus Console · 5-Stage Master)"]
    F --> G["Acoustic & Visual QC Critic\n(LUFS · dBTP · Phase · Spectrogram)"]
    G -- "Auto-Polish Bus Deltas\n(Pass 2+)" --> F
    G -- "Verified" --> H["Audio Deliverables\n(.scraft · WAV · MP3 · MAESTRO_NOTES.md)"]
    C --> X["Sheet Music & Live-Score Export\n(MusicXML · MXL · PDF · MIDI · MP4)"]
    H --> X
```

---

## Autonomous AI Maestro Agent

Compose, render, mix, verify, and auto-polish an original 200-piece symphonic work directly from a prompt:

```bash
# Offline deterministic mode (zero API key required, great for quick tests or air-gapped runs)
angelic-concerto agent "5-minute nostalgic Chrono Trigger snow village symphony with grand piano and cello" \
  --provider local \
  --out-dir output/snow_village \
  --open

# Plan, validate & compile blueprint.json + score.json + MAESTRO_NOTES.md in <1 second
angelic-concerto agent "6-minute Final Fantasy crystal airship overture" \
  --provider gemini \
  --plan-only \
  --out-dir output/crystal_airship
```

### Supported LLM Providers (Zero Extra Dependencies)

| Provider | Flag | Environment Variable / Endpoint | Default Model |
| :--- | :--- | :--- | :--- |
| **Google Gemini** | `--provider gemini` | `GEMINI_API_KEY` | `gemini-2.5-pro` |
| **OpenAI** | `--provider openai` | `OPENAI_API_KEY` (optional `OPENAI_BASE_URL`) | `gpt-4.1` |
| **Anthropic Claude** | `--provider anthropic` | `ANTHROPIC_API_KEY` | `claude-sonnet-4-20250514` |
| **LM Studio (Local)** | `--provider lmstudio` | `LMSTUDIO_URL` (default `http://127.0.0.1:1234/v1`, optional `LMSTUDIO_API_KEY`) | `local-model` |
| **Offline Local** | `--provider local` | *(none)* | deterministic maestro planner |

### Closed-Loop Acoustic QC Auto-Polish
After SoundCraft bounces `master_48k24b.wav`, `validator.evaluate_qc_gates()` audits:
- **Zero clipping & NaN/Inf** (`clips == 0`)
- **True Peak ceiling** (`<= -1.0 dBTP`) and **Integrated Loudness** (`-16.5` to `-10.5 LUFS`, target `-13.0` to `-11.5 LUFS`)
- **Concert dynamic range** (`crest >= 9.5 dB`), **positive stereo phase correlation**, **low-mid spectral balance** (`< 45%`), and **silent ending tail** (`<= -55.0 dBFS`)

If any headroom, loudness, or low-mid mud threshold trips, the agent automatically computes targeted bus fader adjustments, clears SoundCraft's cached `Audio Files/`, re-bounces Pass 2, re-verifies QC, encodes 320 kbps MP3, and emits `MAESTRO_NOTES.md` and `agent_session_report.json`.

---

## Reproducible Flagship Masterpieces

### 1. *Chronicles of the Mana Tree: Echoes Across Time* (`7:00.000`)

- **Watch Live-Score + SoundCraft Video (YouTube):** [https://www.youtube.com/watch?v=Ekl1jKp4d5w](https://www.youtube.com/watch?v=Ekl1jKp4d5w)
- **Listen on SoundCloud:** [https://soundcloud.com/wonaldo/chronicles-of-the-mana-tree](https://soundcloud.com/wonaldo/chronicles-of-the-mana-tree)

[![Watch Chronicles of the Mana Tree Live-Score + SoundCraft Export on YouTube](https://img.youtube.com/vi/Ekl1jKp4d5w/hqdefault.jpg)](https://www.youtube.com/watch?v=Ekl1jKp4d5w)

Reproducible from [`presets/chronicles_of_the_mana_tree.py`](presets/chronicles_of_the_mana_tree.py), an 8-movement, 7-minute *Chrono Trigger x Secret of Mana* symphonic suite (`38` real audio stems -> `49`-track SoundCraft console):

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

### 2. *Aeterna Fantasia: 200-Piece Final Fantasy Symphony* (`4:00.000`)

Reproducible from [`presets/aeterna_fantasia_ff200.py`](presets/aeterna_fantasia_ff200.py), a 6-movement, 4-minute Nobuo Uematsu-inspired 200-piece orchestral epic (`36` real audio stems -> `46`-track SoundCraft console):

- **Movements:** *I. Crystal Prelude* (`80 BPM`, Cm) -> *II. Omen of the Eclipse* (`80 BPM`, Cm Phrygian/tritone) -> *III. Clash of the Espers* (`140 BPM`, Dm) -> *IV. Memory of Aerith* (`80 BPM`, F Major nocturne) -> *V. Apotheosis: One-Winged Ascension* (`144 BPM`, Em -> F♯m key lift with 5-rank Cathedral Pipe Organ & 80-voice Opera Choir) -> *VI. Aeterna Fantasia Finale* (`80 BPM`, D Major sunrise).
- **Verified Master Specs:** `240.000 s` (`11,520,000` samples @ `48 kHz / 24-bit`) · **`-11.97 LUFS`** · Sample Peak **`-1.70 dBFS`** · True Peak **`-1.64 dBTP`** · Stereo Correlation **`+0.36..+0.45`** · **`0` clips** · `session.audio_health: healthy=true`.

---

## Quickstart

### 1. Clone, Build Engine & Install
```bash
git clone git@github.com:loudest/angelic-concerto.git
cd angelic-concerto

# Compile the native SFZ DSP engine (builds available toolchains; prefers Rust > Go > C++20)
bash engine/build_engine.sh

# Or build a specific backend explicitly:
bash engine/build_engine.sh --backend rust   # 1st priority (make build-engine-rust)
bash engine/build_engine.sh --backend go     # 2nd priority (make build-engine-go)
bash engine/build_engine.sh --backend cpp    # 3rd priority (make build-engine-cpp)

# Install the Python package & CLI
python3 -m pip install -e .
```

### 2. Download Open-Source Studio Orchestral Samples
```bash
# Clones Sonatina Symphonic Orchestra (peastman/sso) into ./samples/sso
bash scripts/setup_samples.sh
```

### 3. Run the Autonomous End-to-End Pipeline or AI Maestro Agent
```bash
# Option A: Let the Autonomous AI Maestro compose from any prompt
angelic-concerto agent "4-minute soaring Final Fantasy sky citadel symphony" --provider gemini --out-dir output/sky_citadel --open

# Option B: Reproduce Chronicles of the Mana Tree (7:00)
angelic-concerto run --preset chronicles_of_the_mana_tree --out-dir output/chronicles --open

# Option C: Reproduce Aeterna Fantasia: 200-Piece Final Fantasy Symphony (4:00)
angelic-concerto run --preset aeterna_fantasia_ff200 --out-dir output/aeterna_fantasia --open
```

Or run individual stages:
```bash
angelic-concerto compose --preset aeterna_fantasia_ff200 --out output/score.json --symphony-size large
angelic-concerto sheet   --score output/score.json --out-dir output/sheet_music --formats musicxml mxl pdf mid
angelic-concerto render  --score output/score.json --out-dir output/stems --workers 8 --backend rust  # auto prefers rust > go > cpp
angelic-concerto mix     --score output/score.json --stems output/stems \
                         --session output/master.scraft --wav output/master_48k24b.wav --mp3 output/master_320k.mp3
angelic-concerto qc      --wav output/master_48k24b.wav --score output/score.json --png output/master_qc.png
angelic-concerto video   --score output/score.json --stems output/stems --wav output/master_48k24b.wav \
                         --out output/live_score_1080p.mp4 --dimensions 1920x1080 --fps 30
```

### Native DSP Engine Backends (`Rust > Go > C++20`)
Angelic Concerto includes three zero-dependency, ABI-identical native SFZ DSP backends (`engine/rust`, `engine/go`, and `engine/orchestra_engine.cpp`). In default `auto` mode, runtime selection strictly prefers **Rust > Go > C++20**, or you can select any backend explicitly via `--backend rust|go|cpp` or `ANGELIC_ENGINE_BACKEND=rust|go|cpp`:

| Priority | Backend | Source | Build Command | Native Test Command |
| :---: | :--- | :--- | :--- | :--- |
| **1st** | **Rust** (`rust`, `rs`) | [`engine/rust/src/lib.rs`](engine/rust/src/lib.rs) | `make build-engine-rust` | `make test-rust` |
| **2nd** | **Go / Golang** (`go`, `golang`) | [`engine/go/dsp.go`](engine/go/dsp.go) | `make build-engine-go` | `make test-go` |
| **3rd** | **C++20** (`cpp`, `cpp20`) | [`engine/orchestra_engine.cpp`](engine/orchestra_engine.cpp) | `make build-engine-cpp` | `make test` |

See [Native DSP Engines (Rust, Go, C++20)](docs/NATIVE_ENGINES.md) for full ABI, build, and runtime selection details.

### Configurable N-Size Symphony Orchestra (`16` to `200` Musicians)
Scale any AI Maestro brief, preset, or `score.json` cleanly to an exact orchestra size `N` (`MIN_SYMPHONY_SIZE = 16` minimum complete 4-family chamber symphony, `MAX_SYMPHONY_SIZE = 200` maximum grand symphony) via `--symphony-size` on `compose`, `render`, `run`, or `agent`:

| Option | Musicians (`N`) | Ensemble Archetype | Strings (Vln I/II, Vla, Cel, Bass) | Multi-Desk & Acoustic Profile |
| :--- | :---: | :--- | :--- | :--- |
| *(min)* | `16` | Minimum Chamber Symphony | `7` (`2 / 2 / 1 / 1 / 1`) | 1 desk, tight chamber seating & acoustics |
| `small` | `35` | Modern Chamber / Classical Symphony | `21` (`6 / 5 / 4 / 4 / 2`) | 1 desk, intimate stage spread, no cathedral organ/choir |
| `medium` | `65` | Film / Studio Scoring Symphony | `38` (`12 / 10 / 6 / 6 / 4`) | 2 desks, balanced studio orchestral seating |
| `large` | `100` | Full Modern Concert Philharmonic | `60` (`16 / 14 / 12 / 10 / 8`) | 2 desks, full concert hall philharmonic width |
| `x-large` | `200` | Monumental Grand Symphony + Choir | `120` (`32 / 28 / 24 / 20 / 16`) | 2-3 desks, full Suntory / Abbey Road 200-piece scale |
| Custom `N` | `16..200` | Any exact integer `N` (e.g. `45`, `80`, `150`) | Exact Hamilton-apportioned roster summing to `N` | Smoothly interpolated desks, spread, detune, timing & hall wet |

```bash
angelic-concerto agent "5-minute winter starlight symphony" --provider local --symphony-size large --out-dir output/winter_100
angelic-concerto compose --preset chronicles_of_the_mana_tree --out output/chronicles_medium.json --symphony-size medium
angelic-concerto run --preset aeterna_fantasia_ff200 --out-dir output/aeterna_75 --symphony-size 75
```

### Sheet Music Export (MusicXML, MXL, Engraved PDF, MIDI)
Export any compiled `score.json` into printable and editable orchestral sheet music, including custom PDF page sizes (`letter`, `a4`, `a4-landscape`, `a3`, `tabloid`, `concert`, `conductor`, `ipad`, or custom `WxH` in inches/mm/cm/pt):
```bash
# Full 29-part orchestral MusicXML/MXL, landscape condensed PDF, and multi-track MIDI
angelic-concerto sheet --score output/score.json --out-dir output/sheet_music \
  --formats musicxml mxl pdf mid --layout full --pdf-layout condensed

# Playable solo piano reduction on custom A4 or concert 9x12in pages
angelic-concerto sheet --score output/score.json --out-dir output/sheet_music \
  --formats musicxml pdf --layout piano --pdf-layout piano --page-size 9x12in
```
Pass `--sheet-music` to `angelic-concerto run` or `angelic-concerto agent` to generate sheet music automatically alongside the audio master. Compatible with MuseScore, Dorico, Sibelius, Finale, Logic Pro, and Flat.io.

### Live-Score + SoundCraft Video Export (Reels, Full-Song Landscape & Custom Dimensions)
Render synchronized MP4 videos displaying a 3-staff live glowing sheet music score directly above ArtCraft SoundCraft multitrack waveforms, stereo VU meters, a 48-band FFT spectrum analyzer, and the symphonic bus console at any custom pixel resolution (`--dimensions WxH`, device presets, or `--width`/`--height`) with automatic portrait/landscape layout matching and aspect-safe `--fit contain|cover|stretch` (example output: [Watch Full 7:00 Export on YouTube](https://www.youtube.com/watch?v=Ekl1jKp4d5w)):
```bash
# 45-second Portrait Instagram / TikTok Reel (1080x1920 @ 60 fps, starting at 5:00)
angelic-concerto video --score output/score.json --stems output/stems --wav output/master_48k24b.wav \
  --out output/reel_5m00_45s.mp4 --mode portrait --start 300 --duration 45 --fps 60

# Full-Song Landscape Video (2868x1320 flagship ultrawide @ 30 fps, auto-compressed under 200 MB)
angelic-concerto video --score output/score.json --stems output/stems --wav output/master_48k24b.wav \
  --out output/full_landscape_under200mb.mp4 --mode landscape --fps 30 --max-size-mb 200

# Custom dimensions (e.g. 1920x1080 16:9, 4k, 4:5 Instagram feed, 1:1 square, or any even WxH)
angelic-concerto video --score output/score.json --stems output/stems --wav output/master_48k24b.wav \
  --out output/symphony_1080p.mp4 --dimensions 1920x1080 --fit contain --fps 30
```

---

## Native AI Agent & Compositional Skill Suite

Angelic Concerto ships as a native **Antigravity / Claude Code Plugin** (`plugin.json` + `agents/` + `rules/AGENTS.md` + `skills/` + `assets/logo.svg`) and auto-discovered **Workspace Skill Suite** (`.agents/skills.json`):

### Bundled Agent
| Agent | Purpose |
| :--- | :--- |
| [`angelic-maestro`](agents/angelic-maestro.md) | Autonomous symphonic director coordinating planning, 200-piece SFZ rendering, ArtCraft SoundCraft mastering, and closed-loop QC auto-polish |

### Bundled Skills
| Skill | Purpose |
| :--- | :--- |
| [`concert-orchestrator`](skills/concert-orchestrator/SKILL.md) | Master 5-stage autonomous production runbook from concept to verified WAV/MP3/`.scraft` |
| [`autonomous-maestro-agent`](skills/autonomous-maestro-agent/SKILL.md) | Multi-provider `angelic-concerto agent` / `AngelicMaestroAgent` workflow, safe declarative blueprint schema & QC auto-polish |
| [`jrpg-symphonic-composer`](skills/jrpg-symphonic-composer/SKILL.md) | Multi-tempo `ConductorMap`, rubato, modal harmony, articulation splitting & thematic continuity |
| [`acoustic-hall-engineer`](skills/acoustic-hall-engineer/SKILL.md) | 200-musician multi-desk humanization, SFZ parsing safety & 5-tier concert hall convolution |
| [`symphonic-mastering-qc`](skills/symphonic-mastering-qc/SKILL.md) | ArtCraft SoundCraft RPC console routing, 5-stage true-peak-safe mastering & spectrogram QC |
| [`sheet-music-and-video-export`](skills/sheet-music-and-video-export/SKILL.md) | Engraved sheet music export (MusicXML 4.0, MXL, vector PDF with custom page sizes, MIDI) and synchronized Live-Score + SoundCraft MP4 videos (portrait Reels, landscape full-song, or custom WxH dimensions with aspect-safe fit & 2-pass compression) |

To use the agent and skills in your workspace, open this repository directly or install it as a plugin pointing to `https://github.com/loudest/angelic-concerto`.

---

## Security & Safety Controls

Angelic Concerto enforces defense-in-depth across score planning, sample parsing, native DSP rendering, LLM API calls, and export subprocesses (see [`SECURITY.md`](SECURITY.md) for the full threat model and control matrix):

- **Preset Sandboxing:** `compose --preset` and `run --preset` execute only bundled presets inside `presets/` by default; external Python files require explicit opt-in via `--allow-external-preset`. Autonomous agent planning compiles declarative JSON blueprints with zero `exec()`.
- **Path Confinement & SFZ Hardening:** Canonical `realpath`-based confinement blocks path traversal (`..`), null bytes, and symlink escapes across stem filenames, SFZ `#include`/`sample=` directives, SoundCraft `Audio Files/` cache cleanup, and sheet music `--prefix` sanitization. SFZ parsing enforces single-pass `#define` expansion, structural/region caps (`8,192` regions), finite opcode sanitization, 60-byte RIFF `smpl` reads, and a bounded 1 GiB LRU sample cache.
- **Native Engine FFI & Memory Safety:** Rust, Go, and C++20 engines validate pointers, reject out-of-range frame counts (`> INT32_MAX / 2`) and sample rates (`> 384 kHz`), sanitize `NaN`/`Inf` FFI inputs, handle asymmetric null `cc1`/`cc11` pointers, and build cleanly with `cargo clippy --all-targets -- -D warnings`, `go vet`, and `-fstack-protector-strong -Wall -Wextra -Wformat -Wformat-security`.
- **LLM & Local RPC Hygiene:** Remote LLM providers enforce `https://`, disable HTTP redirects (`_NoRedirectHandler`), strip `file://`/`ftp://` URL handlers, authenticate Gemini via `x-goog-api-key` header, isolate LM Studio (`LMSTUDIO_API_KEY` never leaks `OPENAI_API_KEY`), cap HTTP/RPC response sizes, and serialize JSON with `allow_nan=False`.
- **Pinned Sample Supply Chain:** `scripts/setup_samples.sh` fetches Sonatina Symphonic Orchestra (`peastman/sso`) at a pinned commit hash inside an isolated staging directory and verifies the commit SHA before moving it into place.

---

## Running Tests

```bash
make test       # Build available engines + run full Python integration, security & 3-way parity suite
make test-rust  # Run native Rust DSP crate unit tests (cargo test)
make test-go    # Run native Go DSP package unit tests (go test)
```

Runs the full automated unit, integration, and security regression suite (`tests/test_harness.py`), verifying native Rust, Go, and C++20 engine compilation, automatic `Rust > Go > C++20` backend priority, 3-way Rust vs Go vs C++20 audio parity (`max_diff < 1e-4`), FFI non-finite/asymmetric-CC safety, SFZ parsing (`#define`, `#include`, note names, traversal/macro/opcode guards, loop regions), 5-tier concert hall IR convolution, both flagship presets (`chronicles_of_the_mana_tree` `420.000 s` & `aeterna_fantasia_ff200` `240.000 s`), sheet music & live-score video exports (including custom dimensions & bounds checks), declarative blueprint validation & compilation, LLM URL/redirect/key-isolation guards, symlink-safe QC & SoundCraft cache hygiene, QC gate self-critique, and the closed-loop `AngelicMaestroAgent` + CLI harness.

---

## Documentation
- [Security Policy & Controls](SECURITY.md)
- [Architecture Deep-Dive](docs/ARCHITECTURE.md)
- [Native DSP Engines (Rust, Go, C++20)](docs/NATIVE_ENGINES.md)
- [N-Size Symphonic Orchestration & Acoustic Guide (16-200 Musicians)](docs/ORCHESTRATION_GUIDE.md)
- [ArtCraft SoundCraft Headless Automation Reference](docs/SOUNDCRAFT_AUTOMATION.md)

## License

Licensed under the [Apache License 2.0](LICENSE). Orchestral samples downloaded via `scripts/setup_samples.sh` are governed by Sonatina Symphonic Orchestra's upstream license (`peastman/sso`).
