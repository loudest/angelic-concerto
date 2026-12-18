# ArtCraft SoundCraft Automation Reference

Angelic Concerto automates **ArtCraft SoundCraft** (`0.21+`) natively without external GUI scripting by connecting to its built-in loopback control server.

## Control Server Protocol

Launch SoundCraft in headless-audio mode:
```bash
/Applications/Artcraft/SoundCraft.app/Contents/MacOS/SoundCraft --no-audio --control 0
```

SoundCraft prints `SOUNDCRAFT_CONTROL_PORT=<port>` on stdout. Connect via TCP to `127.0.0.1:<port>` and send newline-delimited JSON-RPC payloads:
```json
{"id": 1, "method": "engine.execute", "params": {"command": "session.audio_health", "params": {}}}
```

Key commands orchestrated by `soundcraft_bridge.py`:
- `session.new`, `event.tempo`, `event.meter`, `event.add_key_change`, `markers.add`
- `mix.new_bus`, `track.new`, `track.color`, `track.input`, `track.output`
- `file.import_audio`, `mix.insert`, `mix.send`, `mix.volume`
- `mix.automation_mode`, `automation.set_point`
- `session.save_as`, `session.audio_health`, `file.bounce_mix`, `app.quit`

## Important macOS Pitfalls Handled Automatically

1. **Opening `.scraft` Files on macOS:**
   SoundCraft's `winit` layer does not implement Cocoa's `application:openURLs:`. Running plain `open -a SoundCraft.app session.scraft` shows a macOS document-format error dialog. Always launch via `--args`:
   ```bash
   open -n -a /Applications/Artcraft/SoundCraft.app --args /abs/path/to/session.scraft
   ```
2. **Stale `Audio Files/` on Re-Save:**
   When overwriting an existing `.scraft` session after re-rendering stems with identical filenames, delete the updated WAV filenames from `<session_dir>/Audio Files/` first (or pass `clear_cached_audio_files=True`) so SoundCraft copies fresh PCM audio into the self-contained project folder. `_clear_cached_session_audio_files()` refuses symlinked `Audio Files/` directories and unlinks only regular `.wav` files directly inside it.
3. **Clean Shutdown:**
   Always issue `app.quit` in a `finally` block after bouncing so headless-audio instances exit cleanly.

## Security & Localhost RPC Hygiene

- **Executable Override:** Override the default macOS binary path (`/Applications/Artcraft/SoundCraft.app/Contents/MacOS/SoundCraft`) via `ANGELIC_SOUNDCRAFT_BIN` or `--soundcraft-bin`.
- **Bounded Handshake & RPC Framing:** `launch_soundcraft_headless()` reads stdout lines with an `8192`-byte cap and verifies `SOUNDCRAFT_CONTROL_PORT` is in `1..65535`. `SoundCraftClient` connects strictly to `127.0.0.1`, serializes requests with `allow_nan=False`, and caps incoming JSON-RPC responses at 16 MiB (`MAX_RPC_LINE_BYTES`).
- **Path & Score Bounds Validation:** `build_and_bounce_session()` validates `sample_rate` (`8000..384000`) and `total_samples` (`1..MAX_SCORE_TOTAL_SAMPLES`), resolves every stem via `safe_stem_filename()` + `safe_child_path()`, and rejects path traversal or symlinks escaping `stem_dir`.
- **Safe GUI Launch & MP3 Encoding:** `open_session_in_soundcraft()` validates the `.scraft` suffix and file existence before invoking macOS `open`. `encode_mp3()` passes absolute paths (`os.path.abspath`), enforces `^[0-9]{2,3}k$` bitrates, and restricts FFmpeg ID3 tags to an explicit 9-key allowlist (`title`, `artist`, `album`, `genre`, `date`, `comment`, `track`, `composer`, `symphony_size`).

---

## Related Guides
- [Architecture Deep-Dive](ARCHITECTURE.md)
- [Security Policy](../SECURITY.md)
- [Back to README](../README.md)
