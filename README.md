# Angelic Concerto

**An autonomous AI orchestration harness, Maestro agent, and compositional skill suite for generating realistic concert grand masterpieces.**

> **Reference Master Sample:** Watch the full 7-minute [**Live-Score + ArtCraft SoundCraft Video on YouTube**](https://www.youtube.com/watch?v=Ekl1jKp4d5w) or listen to [**Chronicles of the Mana Tree: Echoes Across Time (7:00)**](https://soundcloud.com/wonaldo/chronicles-of-the-mana-tree) on SoundCloud (38 real studio-sampled orchestral stems, 49-track **ArtCraft SoundCraft** console, verified end-to-end).

[![Watch Chronicles of the Mana Tree Live-Score + SoundCraft Export on YouTube](https://img.youtube.com/vi/Ekl1jKp4d5w/hqdefault.jpg)](https://www.youtube.com/watch?v=Ekl1jKp4d5w)

---

## Highlights

- **Autonomous AI Maestro Agent:** Plans multi-movement symphonies from natural-language prompts via Gemini, OpenAI, Anthropic, local LM Studio, or offline mode, compiles safely with zero `exec()`, and auto-polishes failing mastering gates ([Maestro Agent Guide](docs/MAESTRO_AGENT.md)).
- **Real Studio-Recorded Samples:** Uses multi-articulation **Sonatina Symphonic Orchestra (SSO)** SFZ/WAV/FLAC recordings (`3,062` stereo audio files across `747` SFZ instruments: Legato, Staccato, Tremolo, Pizzicato, Soloists, 5-velocity-layer Grand Piano, 5-rank Pipe Organ, Opera Choirs, and Timpani).
- **Native Multi-Desk DSP Engines (`Rust > Go > C++20`):** Three ABI-identical zero-dependency backends scaling studio samples to `16-200` musicians with multi-desk divisi layering, Catmull-Rom cubic resampling, equal-power sine/cosine sustain looping, and dynamic `CC1/CC11` filtering ([Native Engines](docs/NATIVE_ENGINES.md), [Orchestration Guide](docs/ORCHESTRATION_GUIDE.md)).
- **Physical 5-Tier Hall Acoustics & SoundCraft Mastering:** Applies stage-depth early-reflection convolution before building a multi-bus console and 5-stage true-peak-safe master (`<= -1.0 dBTP`) in headless **ArtCraft SoundCraft** ([SoundCraft Automation](docs/SOUNDCRAFT_AUTOMATION.md)).
- **Engraved Sheet Music & Live-Score Video:** Exports MusicXML 4.0, `.mxl`, custom-page vector `.pdf`, `.mid`, and synchronized Live-Score + SoundCraft MP4 videos at any pixel resolution ([Sheet Music & Video](docs/SHEET_MUSIC_AND_VIDEO.md)).
- **Plugin Agent, Skills & Defense-in-Depth Security:** Ships as a drop-in plugin with the `angelic-maestro` agent, 6 modular skills, preset sandboxing, path/SFZ confinement, and hardened FFI/HTTP hygiene ([Skills & Plugins](docs/SKILLS_AND_PLUGINS.md), [Security Policy](SECURITY.md)).

---

## Pipeline Overview

```mermaid
flowchart LR
    U["Brief or Preset"] --> A["Angelic Maestro Agent"]
    K["Rules & 6 Skills"] --> A
    A --> V["Validator & N-Size Scaler\n(16..200 · Zero exec)"]
    V --> C["Score JSON"]
    C --> D["Native Rust / Go / C++20\nSFZ Engine"]
    S["Sonatina SSO Samples"] --> D
    D --> E["5-Tier Concert Hall IR"]
    E --> F["ArtCraft SoundCraft RPC\n(Multi-Bus · 5-Stage Master)"]
    F --> G["Acoustic & Visual QC"]
    G -- "Auto-Polish (Pass 2+)" --> F
    G -- "Verified" --> H["WAV · MP3 · .scraft · QC PNG"]
    C --> X["MusicXML · PDF · MIDI · Live-Score MP4"]
    H --> X
```

---

## Quickstart

**Prerequisites:** Python `>= 3.9`, at least one native toolchain (`cargo`/Rust, `go`, or `clang++`/`g++`), `ffmpeg` + `ffprobe` (for MP3 and MP4 export), and **ArtCraft SoundCraft `0.21+`** on macOS (required only for `mix`; `compose`, `render`, `sheet`, `qc`, `video`, and `agent --skip-mix` work without SoundCraft).

### 1. Clone, Build Engine & Install
```bash
git clone git@github.com:loudest/angelic-concerto.git
cd angelic-concerto

# Compile native SFZ DSP engine (builds available toolchains; prefers Rust > Go > C++20)
bash engine/build_engine.sh

# Install the Python package & CLI
python3 -m pip install -e .
```

### 2. Download Pinned Studio Orchestral Samples
```bash
# Fetches verified Sonatina Symphonic Orchestra (peastman/sso) into ./samples/sso
bash scripts/setup_samples.sh
```

### 3. Compose, Render & Master
```bash
# Autonomous AI Maestro (offline zero-key mode, or pass --provider gemini|openai|anthropic|lmstudio)
angelic-concerto agent "5-minute nostalgic snow village symphony with grand piano and cello" \
  --provider local --symphony-size large --out-dir output/snow_village --open

# Or reproduce either bundled flagship masterpiece
angelic-concerto run --preset chronicles_of_the_mana_tree --out-dir output/chronicles --open
angelic-concerto run --preset aeterna_fantasia_ff200 --out-dir output/aeterna_fantasia --open
```

For stage-by-stage CLI commands (`compose`, `sheet`, `render`, `mix`, `qc`, `video`), see [Architecture Deep-Dive](docs/ARCHITECTURE.md#stage-by-stage-cli-commands).

---

## Documentation Guide

| Guide | What It Covers |
| :--- | :--- |
| [**Architecture Deep-Dive**](docs/ARCHITECTURE.md) | 6-stage pipeline breakdown, data flow, and stage-by-stage CLI commands |
| [**Autonomous AI Maestro Agent**](docs/MAESTRO_AGENT.md) | Multi-provider LLM setup, declarative blueprints, and closed-loop QC auto-polish |
| [**Reproducible Flagship Masterpieces**](docs/FLAGSHIP_MASTERPIECES.md) | *Chronicles of the Mana Tree* (`7:00`) & *Aeterna Fantasia* (`4:00`) movement tables & specs |
| [**Native DSP Engines (Rust, Go, C++20)**](docs/NATIVE_ENGINES.md) | `Rust > Go > C++20` priority, build/runtime flags, C ABI, FFI safety, and 3-way parity |
| [**N-Size Orchestration Guide (16-200)**](docs/ORCHESTRATION_GUIDE.md) | Orchestra size presets (`small`/`medium`/`large`/`x-large`), seating arcs, and acoustic rules |
| [**ArtCraft SoundCraft Automation**](docs/SOUNDCRAFT_AUTOMATION.md) | Headless TCP JSON-RPC protocol, macOS launching, cache hygiene, and RPC security |
| [**Sheet Music & Live-Score Video Export**](docs/SHEET_MUSIC_AND_VIDEO.md) | MusicXML/MXL/PDF/MIDI engraving, custom page sizes, Reels, and custom-resolution MP4s |
| [**Native Agent & Compositional Skill Suite**](docs/SKILLS_AND_PLUGINS.md) | Plugin bundle (`plugin.json`), `angelic-maestro` agent, and all 6 bundled skills |
| [**Security Policy & Controls**](SECURITY.md) | Threat model, preset sandboxing, SFZ/FFI/HTTP hardening, and vulnerability reporting |

---

## Running Tests

```bash
make test       # Build engines + run full Python integration, security & 3-way parity suite
make test-rust  # Run native Rust DSP crate unit tests (cargo test)
make test-go    # Run native Go DSP package unit tests (go test)
```

---

## License

Licensed under the [Apache License 2.0](LICENSE). Orchestral samples downloaded via `scripts/setup_samples.sh` are governed by Sonatina Symphonic Orchestra's upstream license (`peastman/sso`).
