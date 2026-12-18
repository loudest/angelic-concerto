# Autonomous AI Maestro Agent

Compose, render, mix, verify, and auto-polish an original symphonic work directly from a natural-language brief using `angelic-concerto agent` (or `AngelicMaestroAgent` in Python).

---

## Quick Usage

```bash
# Offline deterministic mode (zero API key required, ideal for quick tests or air-gapped runs)
angelic-concerto agent "5-minute nostalgic Chrono Trigger snow village symphony with grand piano and cello" \
  --provider local \
  --out-dir output/snow_village \
  --open

# Plan, validate, and compile blueprint.json + score.json + MAESTRO_NOTES.md in <1 second
angelic-concerto agent "6-minute Final Fantasy crystal airship overture" \
  --provider gemini \
  --plan-only \
  --out-dir output/crystal_airship

# Scale to a 100-piece concert philharmonic and include engraved sheet music
angelic-concerto agent "5-minute winter starlight symphony" \
  --provider local \
  --symphony-size large \
  --sheet-music \
  --out-dir output/winter_100
```

---

## Supported LLM Providers

All providers use Python's stdlib `urllib.request` with zero extra HTTP dependencies, HTTPS enforcement for remote hosts, disabled HTTP redirects, and strict credential isolation (see [`SECURITY.md`](../SECURITY.md)):

| Provider | Flag | Environment Variable / Endpoint | Default Model |
| :--- | :--- | :--- | :--- |
| **Google Gemini** | `--provider gemini` | `GEMINI_API_KEY` (sent via `x-goog-api-key` header) | `gemini-2.5-pro` |
| **OpenAI** | `--provider openai` | `OPENAI_API_KEY` (optional `OPENAI_BASE_URL`) | `gpt-4.1` |
| **Anthropic Claude** | `--provider anthropic` | `ANTHROPIC_API_KEY` | `claude-sonnet-4-20250514` |
| **LM Studio (Local)** | `--provider lmstudio` | `LMSTUDIO_URL` (default `http://127.0.0.1:1234/v1`, optional `LMSTUDIO_API_KEY`) | `local-model` |
| **Offline Local** | `--provider local` | *(none)* | deterministic maestro planner |

---

## Safe Declarative Compilation

1. The agent dynamically loads `rules/AGENTS.md` and all 6 bundled `skills/*/SKILL.md` guides as planning context.
2. The planner emits a JSON **Symphonic Blueprint** (never arbitrary Python code and zero `exec()`).
3. `validator.validate_blueprint()` validates movement counts, BPM ranges, bar counts, harmony vocabulary, pitch bounds, and `symphony_size` (`16..200`).
4. `blueprint_compiler.py` compiles the validated blueprint deterministically into `score.json` with organic `ConductorMap` rubato, `CC1/CC11` expression swells, and N-size orchestra scaling.

---

## Closed-Loop Acoustic QC Auto-Polish

After headless ArtCraft SoundCraft bounces `master_48k24b.wav`, `validator.evaluate_qc_gates()` audits:
- **Zero clipping and NaN/Inf** (`clips == 0`, `has_nan == False`)
- **True Peak ceiling** (`<= -1.0 dBTP`) and **Integrated Loudness** (`-16.5` to `-10.5 LUFS`, target `-13.0` to `-11.5 LUFS`)
- **Concert dynamic range** (`crest >= 9.5 dB`)
- **Positive stereo phase correlation** across all movements
- **Low-mid spectral balance** (`< 45%` low energy)
- **Silent ending tail** (`<= -55.0 dBFS` over the final `0.2 s`)

If any headroom, loudness, or low-mid balance gate fails, the agent computes targeted bus fader deltas, safely clears cached `.wav` files in SoundCraft's `Audio Files/` directory, re-bounces Pass 2, re-verifies QC, encodes 320 kbps MP3, and writes `MAESTRO_NOTES.md` and `agent_session_report.json`.

---

## Related Guides
- [Architecture Deep-Dive](ARCHITECTURE.md)
- [N-Size Symphonic Orchestration Guide](ORCHESTRATION_GUIDE.md)
- [Native Agent & Skill Suite](SKILLS_AND_PLUGINS.md)
- [Security Policy](../SECURITY.md)
- [Back to README](../README.md)
