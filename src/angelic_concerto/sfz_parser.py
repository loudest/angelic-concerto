"""SFZ v1/v2 parser, RIFF smpl loop reader, and thread-safe bounded stereo sample cache."""

from collections import OrderedDict
import os
import re
import struct
import threading
import numpy as np
import soundfile as sf

from .validator import safe_child_path

NOTE_OFFSETS = {
    "c": 0, "c#": 1, "db": 1, "d": 2, "d#": 3, "eb": 3, "e": 4, "fb": 4,
    "e#": 5, "f": 5, "f#": 6, "gb": 6, "g": 7, "g#": 8, "ab": 8,
    "a": 9, "a#": 10, "bb": 10, "b": 11, "cb": 11,
}

MAX_SAMPLE_CACHE_BYTES = 1024 * 1024 * 1024  # 1 GiB LRU cap
MAX_SFZ_DEPTH = 12
MAX_SFZ_DEFINES = 256
MAX_SFZ_DEFINE_LEN = 512
MAX_SFZ_LINE_LEN = 16384
MAX_SFZ_TOTAL_LINES = 100000
MAX_SFZ_INCLUDES = 256
MAX_RIFF_CHUNKS = 4096

_SAMPLE_CACHE = OrderedDict()
_SAMPLE_CACHE_BYTES = 0
_CACHE_LOCK = threading.Lock()


def clear_sample_cache() -> None:
    """Clear the in-memory decoded PCM sample cache."""
    global _SAMPLE_CACHE_BYTES
    with _CACHE_LOCK:
        _SAMPLE_CACHE.clear()
        _SAMPLE_CACHE_BYTES = 0


def parse_note(val) -> int:
    """Convert scientific pitch note name (C4 = 60) or MIDI integer string to int."""
    s = str(val).strip().lower()
    if re.fullmatch(r"-?\d+", s):
        return int(s)
    m = re.fullmatch(r"([a-g][#b]?)(-?\d+)", s)
    if not m:
        return 60
    pc = NOTE_OFFSETS.get(m.group(1), 0)
    octv = int(m.group(2))
    return (octv + 1) * 12 + pc


def read_wav_smpl_loop(path: str):
    """Extract embedded RIFF `smpl` loop start/end frame offsets from a WAV file safely."""
    if not path.lower().endswith(".wav"):
        return -1, -1
    try:
        file_size = os.path.getsize(path)
        with open(path, "rb") as f:
            hdr = f.read(12)
            if len(hdr) < 12 or hdr[:4] != b"RIFF" or hdr[8:12] != b"WAVE":
                return -1, -1
            for _ in range(MAX_RIFF_CHUNKS):
                ch = f.read(8)
                if len(ch) < 8:
                    break
                cid, csz = ch[:4], struct.unpack("<I", ch[4:8])[0]
                if cid == b"\x00\x00\x00\x00" and csz == 0:
                    break
                cur_pos = f.tell()
                if cid == b"smpl" and csz >= 60:
                    # Only the first 60 bytes are required; never allocate multi-GB buffers for bogus csz.
                    data = f.read(60)
                    if len(data) >= 60:
                        num_loops = struct.unpack("<I", data[28:32])[0]
                        if num_loops >= 1:
                            l_start = struct.unpack("<I", data[44:48])[0]
                            l_end = struct.unpack("<I", data[48:52])[0]
                            return int(l_start), int(l_end)
                    break
                next_pos = cur_pos + csz + (csz & 1)
                if next_pos <= cur_pos or next_pos > file_size:
                    break
                f.seek(next_pos, os.SEEK_SET)
    except Exception:
        pass
    return -1, -1


def load_sample_cached(abs_path: str):
    """Load and LRU-cache stereo float32 PCM audio (WAV/FLAC) plus RIFF loop metadata."""
    global _SAMPLE_CACHE_BYTES
    key = os.path.normpath(abs_path)
    with _CACHE_LOCK:
        if key in _SAMPLE_CACHE:
            _SAMPLE_CACHE.move_to_end(key)
            return _SAMPLE_CACHE[key]
    data, sr = sf.read(key, dtype="float32", always_2d=True)
    if data.shape[1] == 1:
        data = np.repeat(data, 2, axis=1)
    elif data.shape[1] > 2:
        data = data[:, :2]
    data = np.ascontiguousarray(data, dtype=np.float32)
    l_start, l_end = read_wav_smpl_loop(key)
    entry = (data, int(sr), int(l_start), int(l_end))
    entry_bytes = int(data.nbytes)
    with _CACHE_LOCK:
        if key in _SAMPLE_CACHE:
            old_data = _SAMPLE_CACHE.pop(key)[0]
            _SAMPLE_CACHE_BYTES -= int(old_data.nbytes)
        if entry_bytes <= MAX_SAMPLE_CACHE_BYTES:
            while _SAMPLE_CACHE and (_SAMPLE_CACHE_BYTES + entry_bytes) > MAX_SAMPLE_CACHE_BYTES:
                _, evicted = _SAMPLE_CACHE.popitem(last=False)
                _SAMPLE_CACHE_BYTES -= int(evicted[0].nbytes)
            _SAMPLE_CACHE[key] = entry
            _SAMPLE_CACHE_BYTES += entry_bytes
    return entry


def _compile_define_regex(defines: dict):
    if not defines:
        return None
    keys = sorted(defines.keys(), key=len, reverse=True)
    return re.compile("|".join(re.escape(k) for k in keys))


def _preprocess_sfz(path: str, defines=None, depth: int = 0, allowed_root: str = None, state=None):
    if depth > MAX_SFZ_DEPTH:
        return []
    if defines is None:
        defines = {}
    if state is None:
        state = {"lines": 0, "includes": 0}
    abs_path = os.path.abspath(path)
    base_dir = os.path.dirname(abs_path)
    confine_root = os.path.realpath(allowed_root) if allowed_root is not None else os.path.realpath(base_dir)
    safe_child_path(confine_root, abs_path, allow_abs_within_base=True)

    out_lines = []
    macro_re = _compile_define_regex(defines)
    with open(abs_path, "r", encoding="utf-8", errors="replace") as f:
        for raw in f:
            if len(raw) > MAX_SFZ_LINE_LEN:
                raise ValueError(f"SFZ line exceeds maximum allowed length ({MAX_SFZ_LINE_LEN} chars).")
            line = raw.split("//", 1)[0].strip()
            if not line:
                continue
            md = re.match(r"^#define\s+(\$\w+)\s+(.+)$", line)
            if md:
                key, val = md.group(1), md.group(2).strip()
                if key not in defines and len(defines) >= MAX_SFZ_DEFINES:
                    raise ValueError(f"SFZ exceeds maximum #define count ({MAX_SFZ_DEFINES}).")
                if len(val) > MAX_SFZ_DEFINE_LEN:
                    raise ValueError(f"SFZ #define value exceeds maximum length ({MAX_SFZ_DEFINE_LEN} chars).")
                defines[key] = val
                macro_re = _compile_define_regex(defines)
                continue
            if macro_re is not None and "$" in line:
                # Single-pass regex substitution prevents exponential macro-expansion amplification.
                line = macro_re.sub(lambda m: defines[m.group(0)], line)
                if len(line) > MAX_SFZ_LINE_LEN:
                    raise ValueError(f"Expanded SFZ line exceeds maximum allowed length ({MAX_SFZ_LINE_LEN} chars).")
            mi = re.match(r'^#include\s+"([^"]+)"', line)
            if mi:
                inc_rel = mi.group(1).replace("\\", "/")
                if os.path.isabs(inc_rel) or "\x00" in inc_rel:
                    raise ValueError(f"SFZ #include absolute path not permitted: {inc_rel!r}")
                inc_path = safe_child_path(
                    confine_root,
                    os.path.normpath(os.path.join(base_dir, inc_rel)),
                    allow_abs_within_base=True,
                )
                state["includes"] += 1
                if state["includes"] > MAX_SFZ_INCLUDES:
                    raise ValueError(f"SFZ exceeds maximum #include count ({MAX_SFZ_INCLUDES}).")
                if os.path.isfile(inc_path):
                    out_lines.extend(_preprocess_sfz(inc_path, defines, depth + 1, confine_root, state))
                    macro_re = _compile_define_regex(defines)
                continue
            state["lines"] += 1
            if state["lines"] > MAX_SFZ_TOTAL_LINES:
                raise ValueError(f"SFZ exceeds maximum preprocessed line count ({MAX_SFZ_TOTAL_LINES}).")
            out_lines.append((line, base_dir))
    return out_lines


def _tokenize_sfz_line(line: str):
    tokens = []
    parts = re.split(r"(<[a-zA-Z_]+>)", line)
    for part in parts:
        part = part.strip()
        if not part:
            continue
        if part.startswith("<") and part.endswith(">"):
            tokens.append(("header", part[1:-1].lower()))
            continue
        matches = list(re.finditer(r"([a-zA-Z0-9_]+)=", part))
        for idx, m in enumerate(matches):
            k = m.group(1).lower()
            v_start = m.end()
            v_end = matches[idx + 1].start() if idx + 1 < len(matches) else len(part)
            tokens.append(("kv", (k, part[v_start:v_end].strip())))
    return tokens


def parse_sfz(sfz_path: str, extra_gain_db: float = 0.0, allowed_root: str = None):
    """Parse an SFZ file into normalized region dicts plus default CC1 level."""
    sfz_abs = os.path.abspath(sfz_path)
    root_dir = os.path.dirname(sfz_abs)
    confine_root = os.path.realpath(allowed_root) if allowed_root is not None else os.path.realpath(root_dir)
    safe_child_path(confine_root, sfz_abs, allow_abs_within_base=True)
    lines = _preprocess_sfz(sfz_abs, allowed_root=confine_root)

    control, global_ops, group_ops = {}, {}, {}
    cur_region, cur_section = None, None
    raw_regions = []

    def flush_region():
        nonlocal cur_region
        if cur_region is not None and "sample" in cur_region:
            raw_regions.append(cur_region)
        cur_region = None

    for line, line_dir in lines:
        for kind, val in _tokenize_sfz_line(line):
            if kind == "header":
                flush_region()
                cur_section = val
                if val == "group":
                    group_ops = {}
                elif val == "region":
                    cur_region = dict(global_ops)
                    cur_region.update(group_ops)
                    cur_region["_root_dir"] = root_dir
                    cur_region["_line_dir"] = line_dir
            elif kind == "kv":
                k, v = val
                if cur_section == "control":
                    control[k] = v
                elif cur_section == "global":
                    global_ops[k] = v
                elif cur_section == "group":
                    group_ops[k] = v
                elif cur_section == "region" and cur_region is not None:
                    cur_region[k] = v
    flush_region()

    default_path = control.get("default_path", "").replace("\\", "/")
    if default_path and (os.path.isabs(default_path) or "\x00" in default_path):
        raise ValueError(f"SFZ default_path absolute path not permitted: {default_path!r}")
    default_cc1 = float(control.get("set_cc1", 96.0))

    regions = []
    for r in raw_regions:
        if "release" in r.get("trigger", "attack").lower():
            continue
        if "locc64" in r and float(r["locc64"]) > 0:
            continue

        samp_rel = r["sample"].replace("\\", "/")
        if os.path.isabs(samp_rel) or "\x00" in samp_rel:
            raise ValueError(f"SFZ sample absolute path not permitted: {samp_rel!r}")
        raw_candidates = []
        if default_path:
            raw_candidates.append(os.path.normpath(os.path.join(root_dir, default_path, samp_rel)))
        raw_candidates.append(os.path.normpath(os.path.join(root_dir, samp_rel)))
        raw_candidates.append(os.path.normpath(os.path.join(r["_line_dir"], samp_rel)))

        safe_candidates = []
        for cand in raw_candidates:
            try:
                safe_candidates.append(safe_child_path(confine_root, cand, allow_abs_within_base=True))
            except ValueError:
                continue
        if not safe_candidates:
            raise ValueError(f"SFZ sample path escapes allowed root '{confine_root}': {samp_rel!r}")
        samp_abs = next((c for c in safe_candidates if os.path.isfile(c)), None)
        if samp_abs is None:
            continue

        if "key" in r:
            lo = hi = center = parse_note(r["key"])
        else:
            lo = parse_note(r.get("lokey", "0"))
            hi = parse_note(r.get("hikey", "127"))
            center = parse_note(r.get("pitch_keycenter", str(lo)))

        lm_str = r.get("loop_mode", "").lower()
        loop_mode = 1 if lm_str == "one_shot" else (2 if lm_str in ("loop_continuous", "loop_sustain") else 0)

        regions.append({
            "sample_path": samp_abs,
            "lokey": lo, "hikey": hi, "pitch_keycenter": center,
            "lovel": int(float(r.get("lovel", 0))), "hivel": int(float(r.get("hivel", 127))),
            "seq_pos": int(float(r.get("seq_position", 0))), "seq_len": int(float(r.get("seq_length", 0))),
            "xfin_lovel": float(r.get("xfin_lovel", -1.0)), "xfin_hivel": float(r.get("xfin_hivel", -1.0)),
            "xfout_lovel": float(r.get("xfout_lovel", -1.0)), "xfout_hivel": float(r.get("xfout_hivel", -1.0)),
            "xfin_locc1": float(r.get("xfin_locc1", -1.0)), "xfin_hicc1": float(r.get("xfin_hicc1", -1.0)),
            "xfout_locc1": float(r.get("xfout_locc1", -1.0)), "xfout_hicc1": float(r.get("xfout_hicc1", -1.0)),
            "tune_cents": float(r.get("tune", 0.0)), "transpose": float(r.get("transpose", 0.0)),
            "volume_db": float(r.get("volume", 0.0)) + float(r.get("group_volume", 0.0)) + extra_gain_db,
            "gain_cc1_db": float(r.get("gain_cc1", 0.0)),
            "amp_veltrack": float(r.get("amp_veltrack", 100.0)),
            "pan": float(r.get("pan", 0.0)) / 100.0,
            "offset": int(float(r.get("offset", 0))),
            "ampeg_attack": float(r.get("ampeg_attack", 0.008)),
            "ampeg_vel2attack": float(r.get("ampeg_vel2attack", 0.0)),
            "ampeg_hold": float(r.get("ampeg_hold", 0.0)),
            "ampeg_decay": float(r.get("ampeg_decay", 10.0)),
            "ampeg_sustain": float(r.get("ampeg_sustain", 100.0)) / 100.0,
            "ampeg_release": float(r.get("ampeg_release", 0.55)),
            "loop_mode": loop_mode,
            "loop_start": int(float(r.get("loop_start", -1))),
            "loop_end": int(float(r.get("loop_end", -1))),
            "cutoff_hz": float(r.get("cutoff", -1.0)),
            "cutoff_cc1_hz": float(r.get("cutoff_cc1", 0.0)),
            "fil_veltrack_hz": float(r.get("fil_veltrack", 0.0)),
            "fil_keycenter": parse_note(r.get("fil_keycenter", "60")),
            "fil_keytrack": float(r.get("fil_keytrack", 0.0)),
            "fil_poles": 2 if "2p" in r.get("fil_type", "lpf_1p").lower() else 1,
        })
    return regions, default_cc1
