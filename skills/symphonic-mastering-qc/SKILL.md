---
name: symphonic-mastering-qc
description: >-
  ArtCraft SoundCraft multi-bus mixing, true-peak-safe cinema mastering, and
  acoustic/spectrogram QC skill. Use when routing 30-50 orchestral stems into
  SoundCraft, checking loudness/headroom/phase balance, or encoding final masters.
---

# Symphonic Mixing, Mastering & Acoustic QC

Governs automated mixing, mastering, health verification, and listening QC in **ArtCraft SoundCraft** via `soundcraft_bridge.py` and `qc.py`.

## SoundCraft Automation Protocol

1. **Headless-Audio Session Builds & RPC Hygiene**:
   - Always spawn SoundCraft via `--no-audio --control 0`, read bounded stdout (`readline(8192)`), validate `SOUNDCRAFT_CONTROL_PORT` in `1..65535`, execute JSON-RPC commands over `127.0.0.1:<port>` with `allow_nan=False` and a 16 MiB response cap, validate score `sample_rate` (`8000..384000`) and `total_samples`, and call `app.quit` in a `finally` block so no idle blank window remains.
   - When re-saving an existing `.scraft` after re-rendering stems, pass `clear_cached_audio_files=True`; `_clear_cached_session_audio_files()` refuses symlinked `Audio Files/` directories and deletes only regular `.wav` files directly inside it so SoundCraft copies fresh PCM audio safely.
   - Always verify `session.audio_health` reports `healthy: true`, `issue_count: 0`, and exact clip count/duration.
   - `encode_mp3()` passes `os.path.abspath()` paths to FFmpeg, validates bitrates (`^[0-9]{2,3}k$`), and restricts ID3 metadata keys to an explicit allowlist.
2. **8-Bus Symphonic Console & Cinema Headroom (`DEFAULT_BUS_CONFIGS`):**
   - Group stems into dedicated buses (`Solo Piano Bus`, `Mana Magic Bus`, `High Strings Bus`, `Low Strings Bus`, `Woodwinds Bus`, `Grand Brass Bus`, `Organ Choir Bus`, `Percussion Bus`) with default faders from `-1.4` to `+1.2 dB` (`Solo Piano +1.2`, `Percussion -0.4`, `Mana Magic -0.6`, `High Strings -0.8`, `Woodwinds/Brass -1.0`, `Low Strings/Organ Choir -1.4`) so 36-38 stems sum cleanly without overloading the master bus.
   - Apply complementary per-bus 7-band EQ spectral pockets (`DEFAULT_BUS_EQ_PRESETS`), transparent bus compression (`threshold -15.5 dB`, `ratio 1.7`, `attack 32 ms`), gentle saturation (`drive 0.75`, `mix 8%`) on Piano/Brass/Percussion, and subtle `subharmonic` (`mix: 10.0%`) on `Percussion Bus` for cinema weight.
3. **5-Stage True-Peak-Safe Master Chain (`soundcraft_bridge.py`):**
   - Slot A: `eq_7band` (`26 Hz` HPF, `+1.8 dB @ 68 Hz`, `-1.6 dB @ 265 Hz`, `+0.6 dB @ 3.5 kHz`, `+2.2 dB @ 10.5 kHz`)
   - Slot B: `compressor` bus glue (`threshold -14.5 dB`, `ratio 1.65`, `attack 35 ms`, `sc_hpf 110 Hz`, `makeup +1.1 dB`)
   - Slot C: `saturator` subtle analog warmth (`drive 0.8`, `mix 9.0%`, `output -0.2 dB`)
   - Slot D: `compressor` **lookahead limiter** (`threshold -3.0 dB`, `ratio 20`, `attack 0.4 ms`, `limiter 1.0`, `lookahead 4.0 ms`), preventing inter-sample true-peak overshoots.
   - Slot E: `maximizer` (`threshold -1.8 dB`, `ceiling -1.6 dB`, `release 105 ms`)
4. **QC Acceptance Gates vs Production Targets (`angelic-concerto qc` & `validator.evaluate_qc_gates()`):**
   - `qc.py` uses a private `0700` per-process temporary `MPLCONFIGDIR` (never shared `/tmp/mpl`), rejects zero-frame or invalid sample-rate WAVs in `analyze_master()`, and skips symlinked `.wav` files in `analyze_stem_separation()`.
   - **Automated Gate FAIL (`evaluate_qc_gates`):** `clips > 0` (`>= 0.999` / `-0.0087 dBFS`), `has_nan == True`, `true_peak_db > -1.0 dBTP`, or final `0.2 s` tail `> -55.0 dBFS`.
   - **Automated Gate WARN (`evaluate_qc_gates`):** `crest_db < 9.5 dB`, loudness outside `[-16.5, -10.5] LUFS`, per-movement stereo correlation `< +0.15`, or low-band (`80-300 Hz`) energy `> 45%`.
   - **Recommended Production Targets:** Exact `ConductorMap` duration, `-13.5` to `-11.5 LUFS`, `true_peak_db <= -1.1 dBTP`, crest factor `>= 11.5 dB`, positive stereo correlation (`+0.20` to `+0.75`), and silent final `0.2 s` tail (`<= -60 dBFS`).
5. **macOS GUI Launch**:
   - Always open `.scraft` files with `open -n -a /Applications/Artcraft/SoundCraft.app --args /abs/path/to/session.scraft` (`open_session_in_soundcraft` validates the `.scraft` suffix and file existence) to prevent winit's AppleEvent dialog error.
