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

1. **Headless-Audio Session Builds**:
   - Always spawn SoundCraft via `--no-audio --control 0`, parse `SOUNDCRAFT_CONTROL_PORT=<port>`, execute JSON-RPC commands over `127.0.0.1:<port>`, and call `app.quit` in a `finally` block so no idle blank window remains.
   - When re-saving an existing `.scraft` after re-rendering stems, remove stale copies inside the session's `Audio Files/` directory first (`clear_cached_audio_files=True` or delete changed filenames) so SoundCraft writes fresh PCM copies.
   - Always verify `session.audio_health` reports `healthy: true`, `issue_count: 0`, and exact clip count/duration.
2. **8-Bus Symphonic Console & Cinema Headroom**:
   - Group stems into dedicated buses (`Solo Piano`, `Mana Magic`, `High Strings`, `Low Strings`, `Woodwinds`, `Grand Brass`, `Organ & Choir`, `Percussion`) set around `-3.6` to `-1.0 dB` so 38–40 stems sum cleanly without overloading the master bus.
   - High-pass non-bass sections cleanly (`155–260 Hz` on high strings/flutes/choir), notch low-mid mud (`240–350 Hz`, `-1.5` to `-3.2 dB`), add subtle `subharmonic` (`mix: 20%`) only on `Low Strings Bus` and `Percussion Bus` for cinema weight, and add a silky `9.5–10 kHz` air shelf.
3. **5-Stage True-Peak-Safe Master Chain**:
   - Slot A: `eq_7band` (`26 Hz` HPF, `+2.5 dB @ 68 Hz`, `-1.5 dB @ 270 Hz`, `+0.8 dB @ 3.5 kHz`, `+2.5 dB @ 10 kHz`)
   - Slot B: `compressor` bus glue (`threshold -14 dB`, `ratio 1.9`, `attack 30 ms`, `sc_hpf 100 Hz`)
   - Slot C: `saturator` subtle analog warmth (`drive 1.0`, `mix 12%`)
   - Slot D: `compressor` **lookahead limiter** (`threshold -3.5 dB`, `ratio 20`, `attack 0.4 ms`, `limiter 1.0`, `lookahead 4.0 ms`), preventing inter-sample true-peak overshoots.
   - Slot E: `maximizer` (`threshold -0.5 dB`, `ceiling -1.7 dB`, `release 95 ms`)
4. **QC Acceptance Gates (`angelic-concerto qc`)**:
   - Exact sample duration matching the `ConductorMap`
   - `0` clipped samples (`>= 0.999`), `has_nan == False`
   - `true_peak_db <= -1.0 dBTP`, integrated loudness `-13.5` to `-11.5 LUFS`, crest factor `>= 11.5 dB`
   - Positive stereo correlation across all movements (`+0.30` to `+0.75`)
   - Final 0.2s tail `<= -60 dBFS`
5. **macOS GUI Launch**:
   - Always open `.scraft` files with `open -n -a /Applications/Artcraft/SoundCraft.app --args /abs/path/to/session.scraft` to prevent winit's AppleEvent dialog error.
