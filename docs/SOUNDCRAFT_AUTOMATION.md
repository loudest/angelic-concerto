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
   When overwriting an existing `.scraft` session after re-rendering stems with identical filenames, delete the updated WAV filenames from `<session_dir>/Audio Files/` first (or pass `clear_cached_audio_files=True`) so SoundCraft copies fresh PCM audio into the self-contained project folder.
3. **Clean Shutdown:**
   Always issue `app.quit` in a `finally` block after bouncing so headless-audio instances exit cleanly.
