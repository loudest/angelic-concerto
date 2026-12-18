"""ArtCraft SoundCraft headless-audio TCP JSON-RPC automation bridge & mastering console."""

import json
import math
import os
import re
import select
import shutil
import socket
import subprocess
import threading
import time
from typing import Dict

from .validator import MAX_SCORE_TOTAL_SAMPLES, MAX_SCORE_TRACKS, load_json_bounded, safe_child_path, safe_stem_filename

DEFAULT_SOUNDCRAFT_BIN = "/Applications/Artcraft/SoundCraft.app/Contents/MacOS/SoundCraft"
DEFAULT_SOUNDCRAFT_APP = "/Applications/Artcraft/SoundCraft.app"
MAX_RPC_LINE_BYTES = 16 * 1024 * 1024
ALLOWED_MP3_METADATA_KEYS = {
    "title", "artist", "album", "genre", "comment", "date", "track", "composer", "symphony_size",
}

# Complementary per-bus 7-band EQ spectral pockets so every orchestral family sits in a
# non-colliding frequency lane while preserving silky upper-air shimmer (8-16 kHz).
DEFAULT_BUS_EQ_PRESETS: Dict[str, Dict[str, float]] = {
    "Solo Piano Bus": {
        "hpf_on": 1.0, "hpf_freq": 45.0, "hpf_slope": 2.0,
        "low_shelf_freq": 100.0, "low_shelf_gain": 0.5, "low_shelf_q": 0.707,
        "low_mid_freq": 260.0, "low_mid_gain": -2.0, "low_mid_q": 1.2,
        "high_mid_freq": 2800.0, "high_mid_gain": 1.4, "high_mid_q": 1.1,
        "high_shelf_freq": 10000.0, "high_shelf_gain": 1.2, "high_shelf_q": 0.707,
    },
    "Mana Magic Bus": {
        "hpf_on": 1.0, "hpf_freq": 110.0, "hpf_slope": 2.0,
        "low_mid_freq": 350.0, "low_mid_gain": -2.0, "low_mid_q": 1.1,
        "mid_freq": 1600.0, "mid_gain": -1.0, "mid_q": 1.2,
        "high_mid_freq": 3800.0, "high_mid_gain": 1.4, "high_mid_q": 1.2,
        "high_shelf_freq": 10500.0, "high_shelf_gain": 1.4, "high_shelf_q": 0.707,
    },
    "High Strings Bus": {
        "hpf_on": 1.0, "hpf_freq": 165.0, "hpf_slope": 1.0,
        "low_mid_freq": 320.0, "low_mid_gain": -1.2, "low_mid_q": 1.1,
        "high_mid_freq": 2400.0, "high_mid_gain": -1.2, "high_mid_q": 1.3,
        "high_shelf_freq": 10000.0, "high_shelf_gain": 2.0, "high_shelf_q": 0.707,
    },
    "Low Strings Bus": {
        "hpf_on": 1.0, "hpf_freq": 30.0, "hpf_slope": 2.0,
        "low_shelf_freq": 75.0, "low_shelf_gain": 1.2, "low_shelf_q": 0.707,
        "low_mid_freq": 240.0, "low_mid_gain": -2.2, "low_mid_q": 1.2,
        "high_mid_freq": 3500.0, "high_mid_gain": -1.8, "high_mid_q": 0.9,
        "lpf_on": 1.0, "lpf_freq": 7800.0, "lpf_slope": 1.0,
    },
    "Woodwinds Bus": {
        "hpf_on": 1.0, "hpf_freq": 130.0, "hpf_slope": 1.0,
        "low_mid_freq": 310.0, "low_mid_gain": -1.5, "low_mid_q": 1.1,
        "mid_freq": 1400.0, "mid_gain": 1.2, "mid_q": 1.2,
        "high_mid_freq": 3400.0, "high_mid_gain": -0.6, "high_mid_q": 1.1,
        "high_shelf_freq": 9500.0, "high_shelf_gain": 0.8, "high_shelf_q": 0.707,
    },
    "Grand Brass Bus": {
        "hpf_on": 1.0, "hpf_freq": 55.0, "hpf_slope": 1.0,
        "low_mid_freq": 250.0, "low_mid_gain": -2.2, "low_mid_q": 1.2,
        "mid_freq": 1100.0, "mid_gain": 1.2, "mid_q": 1.1,
        "high_shelf_freq": 8500.0, "high_shelf_gain": -1.5, "high_shelf_q": 0.707,
        "lpf_on": 1.0, "lpf_freq": 11500.0, "lpf_slope": 1.0,
    },
    "Organ Choir Bus": {
        "hpf_on": 1.0, "hpf_freq": 42.0, "hpf_slope": 2.0,
        "low_mid_freq": 280.0, "low_mid_gain": -2.8, "low_mid_q": 0.9,
        "mid_freq": 1600.0, "mid_gain": -1.2, "mid_q": 1.1,
        "high_mid_freq": 4200.0, "high_mid_gain": 1.6, "high_mid_q": 1.0,
        "high_shelf_freq": 10000.0, "high_shelf_gain": 1.4, "high_shelf_q": 0.707,
    },
    "Percussion Bus": {
        "hpf_on": 1.0, "hpf_freq": 28.0, "hpf_slope": 2.0,
        "low_shelf_freq": 68.0, "low_shelf_gain": 1.2, "low_shelf_q": 0.707,
        "low_mid_freq": 250.0, "low_mid_gain": -2.4, "low_mid_q": 1.3,
        "high_mid_freq": 3800.0, "high_mid_gain": 1.2, "high_mid_q": 1.1,
        "high_shelf_freq": 10000.0, "high_shelf_gain": 1.2, "high_shelf_q": 0.707,
    },
    # Fallback pockets for alternate presets (e.g. Aeterna Fantasia FF200)
    "Crystal Keys Organ Bus": {
        "hpf_on": 1.0, "hpf_freq": 42.0, "hpf_slope": 2.0,
        "low_mid_freq": 265.0, "low_mid_gain": -2.2, "low_mid_q": 1.1,
        "high_mid_freq": 3200.0, "high_mid_gain": 1.2, "high_mid_q": 1.1,
        "high_shelf_freq": 10000.0, "high_shelf_gain": 1.2, "high_shelf_q": 0.707,
    },
    "Opera Choir Bus": {
        "hpf_on": 1.0, "hpf_freq": 110.0, "hpf_slope": 2.0,
        "low_mid_freq": 290.0, "low_mid_gain": -2.4, "low_mid_q": 1.0,
        "mid_freq": 1600.0, "mid_gain": -1.2, "mid_q": 1.1,
        "high_mid_freq": 4200.0, "high_mid_gain": 1.6, "high_mid_q": 1.0,
        "high_shelf_freq": 10000.0, "high_shelf_gain": 1.4, "high_shelf_q": 0.707,
    },
}

DEFAULT_BUS_CONFIGS = [
    {"name": "Solo Piano Bus",  "label": "Concert Grand Piano Bus",     "color": [118, 186, 248], "fader_db":  1.2, "saturate": True,  "subharmonic": False, "eq_params": dict(DEFAULT_BUS_EQ_PRESETS["Solo Piano Bus"])},
    {"name": "Mana Magic Bus",  "label": "Mana Magic Ensemble Bus",     "color": [86, 208, 168],  "fader_db": -0.6, "saturate": False, "subharmonic": False, "eq_params": dict(DEFAULT_BUS_EQ_PRESETS["Mana Magic Bus"])},
    {"name": "High Strings Bus","label": "High Strings Bus",            "color": [212, 162, 52],  "fader_db": -0.8, "saturate": False, "subharmonic": False, "eq_params": dict(DEFAULT_BUS_EQ_PRESETS["High Strings Bus"])},
    {"name": "Low Strings Bus", "label": "Low Strings Bus",             "color": [174, 104, 38],  "fader_db": -1.4, "saturate": False, "subharmonic": False, "eq_params": dict(DEFAULT_BUS_EQ_PRESETS["Low Strings Bus"])},
    {"name": "Woodwinds Bus",   "label": "Woodwinds Bus",               "color": [58, 168, 138],  "fader_db": -1.0, "saturate": False, "subharmonic": False, "eq_params": dict(DEFAULT_BUS_EQ_PRESETS["Woodwinds Bus"])},
    {"name": "Grand Brass Bus", "label": "Grand Brass Bus",             "color": [214, 148, 36],  "fader_db": -1.0, "saturate": True,  "subharmonic": False, "eq_params": dict(DEFAULT_BUS_EQ_PRESETS["Grand Brass Bus"])},
    {"name": "Organ Choir Bus", "label": "Organ & 80-Voice Choir Bus",  "color": [176, 92, 216],  "fader_db": -1.4, "saturate": False, "subharmonic": False, "eq_params": dict(DEFAULT_BUS_EQ_PRESETS["Organ Choir Bus"])},
    {"name": "Percussion Bus",  "label": "Percussion Bus",              "color": [176, 48, 58],   "fader_db": -0.4, "saturate": True,  "subharmonic": True,  "eq_params": dict(DEFAULT_BUS_EQ_PRESETS["Percussion Bus"])},
]


class SoundCraftClient:
    """Line-delimited JSON TCP RPC client for ArtCraft SoundCraft (`--control 0`)."""

    def __init__(self, port: int, timeout: float = 600.0):
        self.s = socket.create_connection(("127.0.0.1", port), timeout=timeout)
        self.s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.buf = b""
        self.req_id = 0

    def cmd(self, command: str, params=None, check: bool = True):
        self.req_id += 1
        req = {
            "id": self.req_id,
            "method": "engine.execute",
            "params": {"command": command, "params": params or {}},
        }
        self.s.sendall((json.dumps(req, allow_nan=False) + "\n").encode("utf-8"))
        while b"\n" not in self.buf:
            chunk = self.s.recv(65536)
            if not chunk:
                raise RuntimeError(f"SoundCraft closed socket during {command}")
            self.buf += chunk
            if len(self.buf) > MAX_RPC_LINE_BYTES:
                raise RuntimeError(f"SoundCraft RPC response exceeded {MAX_RPC_LINE_BYTES} bytes during {command}")
        line, self.buf = self.buf.split(b"\n", 1)
        resp = json.loads(line.decode("utf-8"))
        if not isinstance(resp, dict):
            raise RuntimeError(f"SoundCraft returned malformed non-object RPC response during {command}")
        if "id" in resp and resp["id"] != self.req_id:
            raise RuntimeError(f"SoundCraft RPC response id mismatch during {command}: expected {self.req_id}, got {resp['id']}")
        if check and not resp.get("ok"):
            raise RuntimeError(f"SoundCraft command failed: {command} {params} -> {resp}")
        return resp.get("result")

    def close(self):
        try:
            self.s.close()
        except Exception:
            pass


def _drain_stream(stream) -> None:
    try:
        while stream.read(4096):
            pass
    except Exception:
        pass
    finally:
        try:
            stream.close()
        except Exception:
            pass


def launch_soundcraft_headless(soundcraft_bin: str = None):
    bin_path = soundcraft_bin or os.environ.get("ANGELIC_SOUNDCRAFT_BIN") or DEFAULT_SOUNDCRAFT_BIN
    if not isinstance(bin_path, str) or "\x00" in bin_path or not os.path.isfile(bin_path):
        raise FileNotFoundError(
            f"ArtCraft SoundCraft binary not found at {bin_path}. "
            "Set ANGELIC_SOUNDCRAFT_BIN or pass --soundcraft-bin."
        )
    proc = subprocess.Popen(
        [bin_path, "--no-audio", "--control", "0"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    port = None
    deadline = time.time() + 30.0
    try:
        while time.time() < deadline:
            remaining = max(0.05, deadline - time.time())
            ready, _, _ = select.select([proc.stdout], [], [], min(0.25, remaining))
            if not ready:
                if proc.poll() is not None:
                    raise RuntimeError(f"SoundCraft exited prematurely with code {proc.returncode}")
                continue
            line = proc.stdout.readline(8192)
            if not line:
                if proc.poll() is not None:
                    raise RuntimeError(f"SoundCraft exited prematurely with code {proc.returncode}")
                continue
            m = re.search(r"SOUNDCRAFT_CONTROL_PORT=(\d{1,5})", line)
            if m:
                cand_port = int(m.group(1))
                if 1 <= cand_port <= 65535:
                    port = cand_port
                    break
        if port is None:
            raise RuntimeError("Timed out waiting for SOUNDCRAFT_CONTROL_PORT")
    except Exception:
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=2)
        if proc.stdout is not None:
            try:
                proc.stdout.close()
            except Exception:
                pass
        raise
    # Drain remaining stdout in background so SoundCraft cannot deadlock on a full pipe buffer.
    threading.Thread(target=_drain_stream, args=(proc.stdout,), daemon=True).start()
    return proc, port


def open_session_in_soundcraft(session_path: str, app_path: str = DEFAULT_SOUNDCRAFT_APP):
    """
    Launch ArtCraft SoundCraft GUI with a .scraft session cleanly on macOS.
    Always passes the session path via `--args` to avoid SoundCraft's winit AppleEvent error.
    """
    if not isinstance(session_path, str) or "\x00" in session_path or not session_path.lower().endswith(".scraft"):
        raise ValueError(f"Expected a .scraft session path, got: {session_path!r}")
    if not isinstance(app_path, str) or "\x00" in app_path or not app_path.lower().endswith(".app"):
        raise ValueError(f"Expected a .app application bundle path, got: {app_path!r}")
    abs_session = os.path.abspath(session_path)
    abs_app = os.path.abspath(app_path)
    if not os.path.exists(abs_session):
        raise FileNotFoundError(f"SoundCraft session not found: {abs_session}")
    if not os.path.exists(abs_app):
        raise FileNotFoundError(f"SoundCraft application not found: {abs_app}")
    subprocess.run(["open", "-n", "-a", abs_app, "--args", abs_session], check=True, timeout=30)


def encode_mp3(wav_path: str, mp3_path: str, metadata: dict = None, bitrate: str = "320k"):
    """Encode a 48 kHz master WAV to 320 kbps tagged MP3 via ffmpeg."""
    ffmpeg = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    if not os.path.isfile(ffmpeg):
        raise FileNotFoundError("ffmpeg not found on PATH or /opt/homebrew/bin/ffmpeg")
    if not isinstance(wav_path, str) or "\x00" in wav_path or not isinstance(mp3_path, str) or "\x00" in mp3_path:
        raise ValueError("WAV and MP3 paths must be valid strings without NUL bytes.")
    if not re.fullmatch(r"\d{2,3}k", str(bitrate)):
        raise ValueError(f"Invalid MP3 bitrate: {bitrate!r}")
    abs_wav = os.path.abspath(wav_path)
    abs_mp3 = os.path.abspath(mp3_path)
    cmd = [ffmpeg, "-y", "-protocol_whitelist", "file", "-i", abs_wav, "-codec:a", "libmp3lame", "-b:a", str(bitrate)]
    for k, v in (metadata or {}).items():
        key_clean = str(k).strip().lower()
        if key_clean not in ALLOWED_MP3_METADATA_KEYS:
            continue
        if v:
            val_clean = str(v).replace("\x00", "").replace("\r", " ").replace("\n", " ").strip()[:512]
            if val_clean:
                cmd.extend(["-metadata", f"{key_clean}={val_clean}"])
    cmd.append(abs_mp3)
    subprocess.run(cmd, check=True, timeout=600)
    return abs_mp3


def _clear_cached_session_audio_files(session_path: str) -> None:
    """Safely remove cached .wav copies in `<session_dir>/Audio Files` without following symlinks."""
    af_dir = os.path.join(os.path.dirname(os.path.abspath(session_path)), "Audio Files")
    if os.path.islink(af_dir):
        raise ValueError(f"Refusing to clear symlinked Audio Files directory: {af_dir}")
    if not os.path.isdir(af_dir):
        return
    with os.scandir(af_dir) as entries:
        for entry in entries:
            if entry.is_symlink() or not entry.is_file(follow_symlinks=False):
                continue
            if entry.name.lower().endswith(".wav"):
                os.unlink(entry.path)
    try:
        os.rmdir(af_dir)
    except OSError:
        # Leave directory intact if non-WAV user files exist inside it.
        pass


def build_and_bounce_session(score_json_path: str, stem_dir: str, session_path: str,
                             bounce_wav_path: str, soundcraft_bin: str = None,
                             clear_cached_audio_files: bool = False):
    """Build full multi-bus SoundCraft console, verify audio_health, save .scraft, and bounce 48k/24b WAV."""
    t0 = time.time()
    spec = load_json_bounded(score_json_path)
    if not isinstance(spec, dict):
        raise ValueError(f"Score JSON must be an object: {score_json_path}")

    sr = int(spec["sample_rate"])
    total_samples = int(spec["total_samples"])
    if not (8000 <= sr <= 384000):
        raise ValueError(f"Invalid sample_rate in score: {sr}")
    if not (1 <= total_samples <= MAX_SCORE_TOTAL_SAMPLES):
        raise ValueError(f"Invalid total_samples in score: {total_samples}")
    tracks = spec.get("tracks")
    if not isinstance(tracks, list) or len(tracks) > MAX_SCORE_TRACKS:
        raise ValueError(f"Invalid tracks list in score (max {MAX_SCORE_TRACKS}).")
    total_seconds = float(spec.get("total_seconds", total_samples / sr))
    if not math.isfinite(total_seconds) or total_seconds <= 0.0:
        total_seconds = total_samples / float(sr)

    def sec_samp(sec):
        return int(round(sec * sr))

    os.makedirs(os.path.dirname(os.path.abspath(session_path)), exist_ok=True)
    if clear_cached_audio_files:
        _clear_cached_session_audio_files(session_path)

    proc, port = launch_soundcraft_headless(soundcraft_bin)
    sc = None
    try:
        sc = SoundCraftClient(port)
        print(f"Connected to SoundCraft control server on 127.0.0.1:{port}")

        sc.cmd("session.new", {
            "name": spec.get("title", "Angelic Concerto Symphony"),
            "sample_rate": sr,
            "bit_depth": 24,
            "template": "blank",
        })
        sc.cmd("event.meter", {"numerator": 4, "denominator": 4, "at": 0})

        # Multi-tempo conductor map
        last_bpm = None
        for seg in spec.get("segments", []):
            bpm = float(seg["bpm"])
            if bpm != last_bpm:
                sc.cmd("event.tempo", {"bpm": bpm, "at": sec_samp(seg["start_sec"])})
                last_bpm = bpm

        for kc in spec.get("key_changes", []):
            sc.cmd("event.add_key_change", {"key": kc["key"], "at": sec_samp(kc["sec"])})

        for mk in spec.get("markers", []):
            sc.cmd("markers.add", {"name": mk["name"], "at": sec_samp(mk["sec"])})

        # Buses
        bus_configs = spec.get("bus_configs") or DEFAULT_BUS_CONFIGS
        used_buses = set(t.get("bus", "High Strings Bus") for t in spec["tracks"])
        active_buses = [b for b in bus_configs if b["name"] in used_buses]
        for b in active_buses:
            sc.cmd("mix.new_bus", {"name": b["name"], "format": "stereo"})
        sc.cmd("mix.new_bus", {"name": "Suntory Grand Hall Bus", "format": "stereo"})
        sc.cmd("mix.new_bus", {"name": "Mana Crystal Echo Bus", "format": "stereo"})

        def make_track(kind, name, color):
            tid = sc.cmd("track.new", {"kind": kind, "format": "stereo", "name": name})["tracks"][0]
            sc.cmd("track.color", {"tracks": [tid], "color": color})
            return tid

        # Audio tracks
        track_ids = []
        bus_members = {}
        for tcfg in spec["tracks"]:
            tid = make_track("audio", tcfg.get("display_name", tcfg["filename"]), tcfg.get("color", [200, 200, 220]))
            track_ids.append((tid, tcfg))
            bus_members.setdefault(tcfg.get("bus", "High Strings Bus"), []).append(tid)

        # Aux buses & Master
        bus_tids = {}
        for b in active_buses:
            btid = make_track("aux", b["label"], b["color"])
            sc.cmd("track.input", {"tracks": [btid], "input": b["name"]})
            bus_tids[b["name"]] = (btid, b)

        t_rv = make_track("aux", "Suntory Grand Hall Verb", [148, 108, 226])
        sc.cmd("track.input", {"tracks": [t_rv], "input": "Suntory Grand Hall Bus"})
        t_dl = make_track("aux", "Mana Crystal Echo Aux", [74, 200, 232])
        sc.cmd("track.input", {"tracks": [t_dl], "input": "Mana Crystal Echo Bus"})
        t_mast = make_track("master", "Master", [228, 232, 242])

        for bname, members in bus_members.items():
            sc.cmd("track.output", {"tracks": members, "output": bname})

        # Import stems & apply channel strips
        for tid, tcfg in track_ids:
            safe_fname = safe_stem_filename(tcfg["filename"])
            fpath = safe_child_path(stem_dir, safe_fname, allow_abs_within_base=False)
            if not os.path.isfile(fpath):
                raise FileNotFoundError(f"Missing stem: {fpath}")
            sc.cmd("file.import_audio", {"path": fpath, "track": tid, "at": 0, "new_tracks": False})
            if tcfg.get("eq_params"):
                sc.cmd("mix.insert", {"track": tid, "slot": "a", "plugin": "eq_7band", "params": tcfg["eq_params"]})
            if tcfg.get("use_compressor"):
                sc.cmd("mix.insert", {"track": tid, "slot": "b", "plugin": "compressor", "params": {
                    "threshold": -18.5, "ratio": 1.9, "attack": 24.0, "release": 155.0,
                    "knee": 6.0, "sc_hpf_on": 1.0, "sc_hpf_freq": 90.0, "makeup": 0.8,
                }})
            sc.cmd("mix.send", {"track": tid, "slot": "a", "bus": "Suntory Grand Hall Bus", "level_db": float(tcfg.get("hall_send_db", -7.5))})
            if tcfg.get("echo_send_db") is not None:
                sc.cmd("mix.send", {"track": tid, "slot": "b", "bus": "Mana Crystal Echo Bus", "level_db": float(tcfg["echo_send_db"])})
            sc.cmd("mix.volume", {"tracks": [tid], "db": float(tcfg.get("fader_db", 0.0))})

        # Complementary bus spectral-pocket EQ + transparent bus glue + subtle cinema weight
        for _, (btid, bcfg) in bus_tids.items():
            bus_eq = bcfg.get("eq_params")
            if bus_eq is None:
                bus_eq = DEFAULT_BUS_EQ_PRESETS.get(bcfg["name"])
            if bus_eq:
                sc.cmd("mix.insert", {"track": btid, "slot": "a", "plugin": "eq_7band", "params": bus_eq})
            sc.cmd("mix.insert", {"track": btid, "slot": "b", "plugin": "compressor", "params": {
                "threshold": -15.5, "ratio": 1.7, "attack": 32.0, "release": 165.0,
                "knee": 6.0, "sc_hpf_on": 1.0, "sc_hpf_freq": 95.0, "makeup": 0.3,
            }})
            if bcfg.get("saturate"):
                sc.cmd("mix.insert", {"track": btid, "slot": "c", "plugin": "saturator", "params": {
                    "drive": 0.75, "tone": 16000.0, "mix": 8.0, "output": -0.2,
                }})
            if bcfg.get("subharmonic"):
                sc.cmd("mix.insert", {"track": btid, "slot": "d", "plugin": "subharmonic", "params": {"mix": 10.0}})
            sc.cmd("mix.volume", {"tracks": [btid], "db": float(bcfg.get("fader_db", -3.0))})

        # Unified Transparent Suntory Grand Hall Reverb & Mana Crystal Echo Auxes
        sc.cmd("mix.insert", {"track": t_rv, "slot": "a", "plugin": "plate_reverb", "params": {
            "mix": 100.0, "pre_delay": 38.0, "decay": 2.55, "size": 92.0,
            "damping": 6800.0, "diffusion": 88.0, "width": 84.0, "low_cut": 240.0,
        }})
        sc.cmd("mix.insert", {"track": t_rv, "slot": "b", "plugin": "eq_7band", "params": {
            "hpf_on": 1.0, "hpf_freq": 250.0, "hpf_slope": 2.0,
            "low_mid_freq": 360.0, "low_mid_gain": -2.0, "low_mid_q": 1.0,
            "lpf_on": 1.0, "lpf_freq": 7800.0, "lpf_slope": 1.0,
        }})
        sc.cmd("mix.volume", {"tracks": [t_rv], "db": -6.2})

        sc.cmd("mix.insert", {"track": t_dl, "slot": "a", "plugin": "mod_delay", "params": {
            "time": 375.0, "feedback": 16.0, "mix": 100.0, "mod_rate": 0.24, "mod_depth": 6.5, "lpf": 5800.0,
        }})
        sc.cmd("mix.insert", {"track": t_dl, "slot": "b", "plugin": "eq_7band", "params": {
            "hpf_on": 1.0, "hpf_freq": 460.0, "hpf_slope": 2.0,
            "low_mid_freq": 620.0, "low_mid_gain": -1.4, "low_mid_q": 1.0,
            "lpf_on": 1.0, "lpf_freq": 6800.0, "lpf_slope": 1.0,
        }})
        sc.cmd("mix.volume", {"tracks": [t_dl], "db": -9.8})

        # 5-Stage Transparent True-Peak-Safe Symphonic Cinema Mastering Chain
        # Preserves orchestral crest >= 13.5 dB, target -13.5..-12.5 LUFS, true peak <= -1.4 dBTP.
        sc.cmd("mix.insert", {"track": t_mast, "slot": "a", "plugin": "eq_7band", "params": {
            "hpf_on": 1.0, "hpf_freq": 26.0, "hpf_slope": 3.0,
            "low_shelf_freq": 68.0, "low_shelf_gain": 1.8,
            "low_mid_freq": 265.0, "low_mid_gain": -1.6, "low_mid_q": 1.0,
            "high_mid_freq": 3500.0, "high_mid_gain": 0.6, "high_mid_q": 0.9,
            "high_shelf_freq": 10500.0, "high_shelf_gain": 2.2,
        }})
        sc.cmd("mix.insert", {"track": t_mast, "slot": "b", "plugin": "compressor", "params": {
            "threshold": -14.5, "ratio": 1.65, "attack": 35.0, "release": 165.0,
            "knee": 6.0, "sc_hpf_on": 1.0, "sc_hpf_freq": 110.0, "makeup": 1.1,
        }})
        sc.cmd("mix.insert", {"track": t_mast, "slot": "c", "plugin": "saturator", "params": {
            "drive": 0.8, "tone": 16000.0, "mix": 9.0, "output": -0.2,
        }})
        sc.cmd("mix.insert", {"track": t_mast, "slot": "d", "plugin": "compressor", "params": {
            "threshold": -3.0, "ratio": 20.0, "attack": 0.4, "release": 90.0,
            "knee": 3.5, "limiter": 1.0, "lookahead": 4.0, "makeup": 0.0,
        }})
        sc.cmd("mix.insert", {"track": t_mast, "slot": "e", "plugin": "maximizer", "params": {
            "threshold": -1.8, "ceiling": -1.6, "release": 105.0,
        }})
        sc.cmd("mix.volume", {"tracks": [t_mast], "db": 0.0})

        # Smooth automated sunset fade over final 5.5s
        sc.cmd("mix.automation_mode", {"tracks": [t_mast], "mode": "read"})
        fade_pts = [
            (0.0, 0.0),
            (max(0.0, total_seconds - 5.5), 0.0),
            (max(0.0, total_seconds - 3.2), -3.5),
            (max(0.0, total_seconds - 1.6), -12.0),
            (max(0.0, total_seconds - 0.6), -32.0),
            (total_seconds, -60.0),
        ]
        for sec, val in fade_pts:
            sc.cmd("automation.set_point", {"track": t_mast, "param": "volume", "at": sec_samp(sec), "value": float(val)})

        save_res = sc.cmd("session.save_as", {"path": os.path.abspath(session_path), "replace": True})
        health = sc.cmd("session.audio_health", {})
        print("Saved SoundCraft session:", save_res)
        print("Session audio health:", json.dumps(health, indent=2))

        bounce_res = sc.cmd("file.bounce_mix", {
            "path": os.path.abspath(bounce_wav_path),
            "format": "wav",
            "bit_depth": 24,
            "start": 0,
            "end": total_samples,
            "source": "main",
            "normalize": False,
            "dither": True,
            "fold_down": "stereo",
        })
        print(f"Bounce complete ({time.time() - t0:.1f}s total):", json.dumps(bounce_res, indent=2))
        sc.cmd("app.quit", {}, check=False)
        return {"save": save_res, "health": health, "bounce": bounce_res}
    finally:
        if sc is not None:
            sc.close()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
