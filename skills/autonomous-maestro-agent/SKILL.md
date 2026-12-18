---
name: autonomous-maestro-agent
description: Invoke, configure, and extend the Angelic Maestro autonomous AI orchestration agent (`angelic-concerto agent` / `AngelicMaestroAgent`) for multi-provider LLM symphonic planning, safe declarative blueprint compilation, and closed-loop acoustic QC auto-polish.
---

# Autonomous Maestro Agent Skill

Use this skill whenever an AI agent or user wants to generate a brand-new symphonic masterpiece directly from a natural-language brief via the built-in **Angelic Maestro** autonomous agent (`src/angelic_concerto/agent.py`), rather than hand-coding a Python score from scratch.

---

## 1. Closed-Loop Agent Architecture

```mermaid
flowchart LR
    U["Natural-Language Brief"] --> S["Load Skill Context\n(rules/AGENTS.md + skills/*/SKILL.md)"]
    S --> P["LLM Planner\n(Gemini / OpenAI / Anthropic / LM Studio / Local)"]
    P --> V["Schema & Musical Validator\n(validator.validate_blueprint)"]
    V -- "Retry with errors" --> P
    V -- "Valid" --> C["Safe Declarative Compiler\n(blueprint_compiler.py -> score.json)"]
    C --> R["Native Rust / Go / C++20 SFZ Engine\n+ 5-Tier Concert Hall IR"]
    R --> M["Headless ArtCraft SoundCraft\n(Multi-Bus Mix & 5-Stage Master)"]
    M --> Q["Acoustic & Visual QC\n(qc.py + validator.evaluate_qc_gates)"]
    Q -- "Auto-Polish Bus Deltas\n(Pass 2+)" --> M
    Q -- "Passed" --> D["Deliverables\n(.scraft · WAV · MP3 · QC PNG · MAESTRO_NOTES.md)"]
```

Key design guarantees:
- **Zero Arbitrary Code Execution:** The LLM outputs a strictly validated JSON **Symphonic Blueprint**, compiled deterministically into a scaled `N`-piece orchestral `score.json` (`16` to `200` musicians via `symphony_size.py`, up to 27 tracks at `x-large=200`) by `blueprint_compiler.py`.
- **Hardened HTTP Transport & Credential Isolation:** All LLM providers use Python's stdlib `urllib.request` with strict endpoint validation (`https://` required for remote hosts; cleartext `http://` permitted only on loopback for `lmstudio`), disabled HTTP redirects (`_NoRedirectHandler`), no `file://`/`ftp://` URL handlers, `x-goog-api-key` header auth for Gemini (never in URL query strings), isolated `LMSTUDIO_API_KEY` for LM Studio (never forwarding `OPENAI_API_KEY`), model-name regex validation, a 4 MiB response size cap, and `allow_nan=False` JSON serialization.
- **Self-Healing QC Critic:** If Pass 1 triggers clipping, true-peak overshoot (`> -1.0 dBTP`), over-compression (`crest < 9.5 dB`), out-of-range LUFS (`> -10.5` or `< -16.5`), or low-mid mud (`> 45%`), `AngelicMaestroAgent` computes targeted `bus_deltas`, updates `bus_configs`, clears stale SoundCraft `Audio Files/` cache safely (symlink-checked `.wav` files only), and re-bounces Pass 2 automatically.

---

## 2. Running the Agent via CLI

### Offline Deterministic Mode (No API Key Required)
```bash
angelic-concerto agent "5-minute nostalgic Chrono Trigger snow village symphony" \
  --provider local \
  --out-dir output/snow_village \
  --open
```

### Cloud & Local LLM Providers
| Provider | Flag | Required Env Var / Endpoint | Default Model |
| :--- | :--- | :--- | :--- |
| **Google Gemini** | `--provider gemini` | `GEMINI_API_KEY` | `gemini-2.5-pro` |
| **OpenAI** | `--provider openai` | `OPENAI_API_KEY` (optional `OPENAI_BASE_URL`) | `gpt-4.1` |
| **Anthropic Claude** | `--provider anthropic` | `ANTHROPIC_API_KEY` | `claude-sonnet-4-20250514` |
| **LM Studio (Local)** | `--provider lmstudio` | `LMSTUDIO_URL` (default `http://127.0.0.1:1234/v1`, optional `LMSTUDIO_API_KEY`) | `local-model` |
| **Offline Deterministic** | `--provider local` | *(none)* | built-in planner |

### Useful Workflow Flags
- `--symphony-size <small|medium|large|x-large|16..200>`: Scale the symphony to an exact musician count (`min=16`, `small=35`, `medium=65`, `large=100`, `x-large=200` max).
- `--plan-only`: Plan, validate, and compile `blueprint.json`, `score.json`, `agent_session_report.json`, and `MAESTRO_NOTES.md` in <1 second without rendering audio.
- `--skip-mix`: Render all 48 kHz / 24-bit orchestral stems without invoking ArtCraft SoundCraft.
- `--max-qc-passes N`: Control maximum closed-loop QC auto-polish iterations (default `2`).
- `--model <name>` / `--base-url <url>`: Override default model or OpenAI-compatible server endpoint.

---

## 3. Declarative Symphonic Blueprint Schema

`validate_blueprint()` enforces the following contract on every planned blueprint:

```json
{
  "title": "Echoes of the Crystal Glacier",
  "album": "Angelic Concerto Autonomous Suite",
  "genre": "Orchestral Soundtrack",
  "symphony_size": 100,
  "conductor_notes": "Three contrasting tempos rising from solitary piano and flute to a 100-piece D-major apotheosis.",
  "movements": [
    {
      "name": "I. Snowfall Prelude",
      "bars": 12,
      "bpm": 80,
      "rubato_ms": 22,
      "key": "D minor",
      "transpose": 0,
      "style": "pastoral",
      "dynamics": 66,
      "chords": ["i", "IV_dor", "bVI", "bVII", "i", "bVII", "bVI", "V7"],
      "melody": [[0.0, 74, 1.5], [1.5, 76, 0.5], [2.0, 77, 1.0], [3.0, 81, 1.0]]
    }
  ]
}
```

- **Allowed `style` archetypes:** `pastoral`, `forest`, `omen`, `adventure`, `battle`, `nocturne`, `triumph`, `epilogue`.
- **Allowed `chords`:** `i`, `IV_dor`, `bVI`, `bVII`, `bIII`, `iv`, `V7`, `v`, `bII`, `II7`, `IMaj`, `vi`, `iii`, `VMaj`, `IVMaj`, `trit`.
- **Ranges & Resource Bounds:** `symphony_size` in `[16, 200]` (or `"small"`, `"medium"`, `"large"`, `"x-large"`), `1..24` movements, `bpm` in `[40, 200]`, `bars` in `[2, 64]` (max `512` total bars), `rubato_ms` in `[0, 200]`, `transpose` in `[-24, 24]`, `dynamics` in `[1, 127]`, chords capped at `128` per movement, melody notes capped at `2048` (`MAX_MELODY_EVENTS_PER_MOVEMENT`) per movement with MIDI pitches in `[36, 96]` (ideally `[48, 88]`).
- **Concert Hall Tail Guarantee:** When the final movement has `bars >= 4`, `blueprint_compiler.py` automatically reserves the final bar for natural hall reverb decay to silence (`<= -55 dBFS`).

---

## 4. Programmatic Python API

```python
from angelic_concerto import AngelicMaestroAgent

maestro = AngelicMaestroAgent(
    provider="gemini",
    model="gemini-2.5-pro",
    engine_backend="auto",   # prefers Rust > Go > C++20
    symphony_size="large",   # 100 musicians (or small=35, medium=65, x-large=200, or 16..200)
)
report = maestro.run(
    brief="7-minute Secret of Mana x Final Fantasy sky-temple symphony with grand piano and cello",
    out_dir="output/sky_temple",
    max_qc_passes=2,
    export_sheet=True,
    open_gui=True,
)
print(report["title"], report["duration_sec"], report["symphony_size"]["musicians"], report["passes"][-1]["passed"])
```

Outputs generated inside `out_dir`:
- `blueprint.json`: Validated multi-movement LLM plan
- `score.json`: Compiled N-piece SSO score (`16..200` musicians) with `ConductorMap` rubato & `CC1/CC11` curves
- `stems/*.wav`: 48 kHz / 24-bit studio-sampled orchestral stems with 5-tier hall acoustics
- `master.scraft`, `master_48k24b.wav`, `master_320k.mp3`, `master_qc.png`
- `sheet_music/*` (when `export_sheet=True`): MusicXML 4.0, `.mxl`, vector `.pdf`, and `.mid`
- `MAESTRO_NOTES.md` & `agent_session_report.json`: Conductor notes, symphony roster summary, and per-pass QC audit trail
