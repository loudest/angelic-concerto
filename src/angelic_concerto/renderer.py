"""Multi-threaded native Rust / Go / C++20 SFZ rendering bridge + 5-tier hall acoustics."""

import concurrent.futures
import ctypes
import math
import os
import platform
import random
import threading
import time
from typing import Dict, Optional
import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt

from .acoustics import apply_hall_convolution, build_concert_hall_irs
from .sfz_parser import MAX_SAMPLE_FRAMES, load_sample_cached, parse_sfz
from .symphony_size import scale_score_for_symphony_size
from .validator import (
    MAX_DESKS,
    MAX_SCORE_TOTAL_SAMPLES,
    MAX_SCORE_TRACKS,
    MAX_VOICE_EVENTS_PER_TRACK,
    load_json_bounded,
    safe_child_path,
    safe_stem_filename,
)

# Musical role-based headroom, stage-ER scaling, and Mid/Side stereo width profiles.
# "ensemble" preserves 100% exact legacy `target_db` normalization for backwards compatibility;
# explicit orchestral roles protect natural dynamics so delicate accompaniment never flattens
# into soloists before hitting the SoundCraft console.
ROLE_HEADROOM_PROFILES: Dict[str, Dict[str, Optional[float]]] = {
    "ensemble":   {"ceiling_db": None, "max_gain_db": None, "hall_wet_scale": 1.00, "stereo_width": 1.00},
    "solo":       {"ceiling_db": -4.2, "max_gain_db": 18.0, "hall_wet_scale": 0.85, "stereo_width": 0.92},
    "lead":       {"ceiling_db": -4.8, "max_gain_db": 16.0, "hall_wet_scale": 0.95, "stereo_width": 1.00},
    "counter":    {"ceiling_db": -6.5, "max_gain_db": 13.0, "hall_wet_scale": 0.95, "stereo_width": 1.04},
    "rhythm":     {"ceiling_db": -7.5, "max_gain_db": 11.0, "hall_wet_scale": 0.80, "stereo_width": 1.00},
    "pad":        {"ceiling_db": -9.0, "max_gain_db": 9.0,  "hall_wet_scale": 1.05, "stereo_width": 1.12},
    "bass":       {"ceiling_db": -7.0, "max_gain_db": 12.0, "hall_wet_scale": 0.70, "stereo_width": 0.76},
    "percussion": {"ceiling_db": -4.8, "max_gain_db": 14.0, "hall_wet_scale": 0.88, "stereo_width": 1.00},
}


class SampleBufC(ctypes.Structure):
    _fields_ = [
        ("data", ctypes.POINTER(ctypes.c_float)),
        ("num_frames", ctypes.c_int32),
        ("sample_rate", ctypes.c_int32),
        ("smpl_loop_start", ctypes.c_int32),
        ("smpl_loop_end", ctypes.c_int32),
    ]


class RegionDescC(ctypes.Structure):
    _fields_ = [
        ("sample_idx", ctypes.c_int32),
        ("lokey", ctypes.c_int32),
        ("hikey", ctypes.c_int32),
        ("pitch_keycenter", ctypes.c_int32),
        ("lovel", ctypes.c_int32),
        ("hivel", ctypes.c_int32),
        ("seq_pos", ctypes.c_int32),
        ("seq_len", ctypes.c_int32),
        ("xfin_lovel", ctypes.c_float),
        ("xfin_hivel", ctypes.c_float),
        ("xfout_lovel", ctypes.c_float),
        ("xfout_hivel", ctypes.c_float),
        ("xfin_locc1", ctypes.c_float),
        ("xfin_hicc1", ctypes.c_float),
        ("xfout_locc1", ctypes.c_float),
        ("xfout_hicc1", ctypes.c_float),
        ("tune_cents", ctypes.c_float),
        ("transpose", ctypes.c_float),
        ("volume_db", ctypes.c_float),
        ("gain_cc1_db", ctypes.c_float),
        ("amp_veltrack", ctypes.c_float),
        ("pan", ctypes.c_float),
        ("offset", ctypes.c_int32),
        ("ampeg_attack", ctypes.c_float),
        ("ampeg_vel2attack", ctypes.c_float),
        ("ampeg_hold", ctypes.c_float),
        ("ampeg_decay", ctypes.c_float),
        ("ampeg_sustain", ctypes.c_float),
        ("ampeg_release", ctypes.c_float),
        ("loop_mode", ctypes.c_int32),
        ("loop_start", ctypes.c_int32),
        ("loop_end", ctypes.c_int32),
        ("cutoff_hz", ctypes.c_float),
        ("cutoff_cc1_hz", ctypes.c_float),
        ("fil_veltrack_hz", ctypes.c_float),
        ("fil_keycenter", ctypes.c_int32),
        ("fil_keytrack", ctypes.c_float),
        ("fil_poles", ctypes.c_int32),
    ]


class VoiceEventC(ctypes.Structure):
    _fields_ = [
        ("start_frame", ctypes.c_int32),
        ("release_frame", ctypes.c_int32),
        ("midi_note", ctypes.c_int32),
        ("velocity", ctypes.c_int32),
        ("desk_detune_cents", ctypes.c_float),
        ("desk_pan", ctypes.c_float),
        ("desk_gain", ctypes.c_float),
        ("vib_rate_hz", ctypes.c_float),
        ("vib_depth_cents", ctypes.c_float),
        ("vib_delay_sec", ctypes.c_float),
        ("vib_phase0", ctypes.c_float),
        ("rr_index", ctypes.c_int32),
    ]


_LIBS: Dict[str, ctypes.CDLL] = {}
_LIB_PATHS: Dict[str, str] = {}
_LIBS_LOCK = threading.Lock()

ENGINE_BACKEND_PRIORITY = ("rust", "go", "cpp")
VALID_ENGINE_BACKENDS = ("auto", "rust", "rs", "go", "golang", "cpp", "cpp20")


def _normalize_backend(backend: Optional[str] = None) -> str:
    raw = backend if backend is not None else os.environ.get("ANGELIC_ENGINE_BACKEND", "auto")
    norm = (raw or "auto").strip().lower()
    aliases = {"rs": "rust", "golang": "go", "cpp20": "cpp"}
    norm = aliases.get(norm, norm)
    if norm not in ("auto", "rust", "go", "cpp"):
        raise ValueError(f"Unsupported engine backend '{raw}'. Expected one of: auto, rust, go, cpp.")
    return norm


def _find_native_lib(backend: Optional[str] = None) -> str:
    ext = "dylib" if platform.system() == "Darwin" else "so"
    pkg_dir = os.path.dirname(os.path.abspath(__file__))
    native_dir = os.path.join(pkg_dir, "_native")
    repo_engine_dir = os.path.abspath(os.path.join(pkg_dir, "..", "..", "engine"))
    norm = _normalize_backend(backend)

    rust_candidates = [
        os.path.join(native_dir, f"liborchestra_engine_rust.{ext}"),
        os.path.join(repo_engine_dir, "rust", "target", "release", f"liborchestra_engine_rust.{ext}"),
    ]
    go_candidates = [
        os.path.join(native_dir, f"liborchestra_engine_go.{ext}"),
        os.path.join(repo_engine_dir, "go", f"liborchestra_engine_go.{ext}"),
    ]
    cpp_candidates = [
        os.path.join(native_dir, f"liborchestra_engine_cpp.{ext}"),
        os.path.join(repo_engine_dir, f"liborchestra_engine_cpp.{ext}"),
    ]
    legacy_candidates = [
        os.path.join(native_dir, f"liborchestra_engine.{ext}"),
        os.path.join(repo_engine_dir, f"liborchestra_engine.{ext}"),
    ]

    if norm == "rust":
        candidates = rust_candidates
        hint = "bash engine/build_engine.sh --backend rust"
    elif norm == "go":
        candidates = go_candidates
        hint = "bash engine/build_engine.sh --backend go"
    elif norm == "cpp":
        candidates = cpp_candidates + legacy_candidates
        hint = "bash engine/build_engine.sh --backend cpp"
    else:
        # Auto preference order: Rust > Go > C++20 (then legacy default)
        candidates = rust_candidates + go_candidates + cpp_candidates + legacy_candidates
        hint = "bash engine/build_engine.sh"

    for c in candidates:
        if os.path.isfile(c):
            return c
    raise FileNotFoundError(
        f"Native {norm} DSP engine not found ({candidates[0]}). Run `{hint}` first."
    )


def get_native_lib(backend: Optional[str] = None):
    """Load and cache the native SFZ DSP shared library (`auto` prefers Rust > Go > C++20)."""
    norm = _normalize_backend(backend)
    path = _find_native_lib(norm)
    with _LIBS_LOCK:
        if path not in _LIBS:
            lib = ctypes.CDLL(path)
            lib.render_sfz_track.argtypes = [
                ctypes.POINTER(SampleBufC), ctypes.c_int32,
                ctypes.POINTER(RegionDescC), ctypes.c_int32,
                ctypes.POINTER(VoiceEventC), ctypes.c_int32,
                ctypes.POINTER(ctypes.c_float), ctypes.POINTER(ctypes.c_float), ctypes.c_int32,
                ctypes.POINTER(ctypes.c_float), ctypes.c_int32, ctypes.c_int32,
            ]
            lib.render_sfz_track.restype = None
            if hasattr(lib, "engine_cpp_standard"):
                lib.engine_cpp_standard.argtypes = []
                lib.engine_cpp_standard.restype = ctypes.c_int32
            if hasattr(lib, "engine_backend_id"):
                lib.engine_backend_id.argtypes = []
                lib.engine_backend_id.restype = ctypes.c_int32
            if hasattr(lib, "engine_backend_name"):
                lib.engine_backend_name.argtypes = []
                lib.engine_backend_name.restype = ctypes.c_char_p
            _LIBS[path] = lib
            _LIB_PATHS[path] = path
        return _LIBS[path]


def get_engine_backend_info(backend: Optional[str] = None) -> Dict[str, Optional[object]]:
    """Return metadata describing the active native SFZ DSP engine backend."""
    path = _find_native_lib(backend)
    lib = get_native_lib(backend)
    b_id = int(lib.engine_backend_id()) if hasattr(lib, "engine_backend_id") else 1
    if hasattr(lib, "engine_backend_name"):
        b_name = lib.engine_backend_name().decode("utf-8")
    else:
        bn = os.path.basename(path).lower()
        b_name = "rust" if "rust" in bn else ("go" if "_go." in bn else "cpp20")
    cpp_std = int(lib.engine_cpp_standard()) if hasattr(lib, "engine_cpp_standard") else None
    return {
        "backend": b_name,
        "backend_id": b_id,
        "path": os.path.abspath(path),
        "cpp_standard": cpp_std,
    }


def resolve_sso_dir(explicit_dir: str = None) -> str:
    """Locate the Sonatina Symphonic Orchestra root directory portably."""
    candidates = [
        explicit_dir,
        os.environ.get("ANGELIC_SSO_DIR"),
        os.path.join(os.getcwd(), "samples", "sso", "Sonatina Symphonic Orchestra"),
        os.path.join(os.getcwd(), "samples", "sso"),
        os.path.expanduser("~/.gemini/antigravity/scratch/soundfonts/sso/Sonatina Symphonic Orchestra"),
    ]
    for c in candidates:
        if c and os.path.isdir(c):
            nested = os.path.join(c, "Sonatina Symphonic Orchestra")
            return nested if os.path.isdir(nested) else c
    raise FileNotFoundError(
        "Sonatina Symphonic Orchestra not found. Run `bash scripts/setup_samples.sh` "
        "or pass `--sso-dir /path/to/Sonatina Symphonic Orchestra`."
    )


MAX_SFZ_FILES_PER_TRACK = 32
MAX_CC_POINTS = 1_000_000


def build_cc_curve(cc_points, total_frames: int, default_val: float = 96.0) -> np.ndarray:
    if total_frames <= 0 or total_frames > MAX_SCORE_TOTAL_SAMPLES:
        raise ValueError(f"Invalid total_frames for CC curve: {total_frames}")
    num_blocks = (total_frames + 63) // 64
    try:
        df = float(default_val)
    except (TypeError, ValueError, OverflowError):
        df = 96.0
    safe_default = max(0.0, min(127.0, df)) if math.isfinite(df) else 96.0
    if not cc_points:
        return np.full(num_blocks, safe_default, dtype=np.float32)
    if len(cc_points) > MAX_CC_POINTS:
        raise ValueError(f"CC curve exceeds maximum point count ({len(cc_points)} > {MAX_CC_POINTS}).")
    pts = []
    for p in cc_points:
        if not isinstance(p, (list, tuple)) or len(p) < 2:
            continue
        try:
            x, y = float(p[0]), float(p[1])
        except (TypeError, ValueError, OverflowError):
            continue
        if math.isfinite(x) and math.isfinite(y):
            pts.append((x, y))
    if not pts:
        return np.full(num_blocks, safe_default, dtype=np.float32)
    pts.sort(key=lambda x: x[0])
    xs = np.array([p[0] / 64.0 for p in pts], dtype=np.float64)
    ys = np.array([p[1] for p in pts], dtype=np.float64)
    interp = np.interp(np.arange(num_blocks, dtype=np.float64), xs, ys, left=ys[0], right=ys[-1])
    interp = np.nan_to_num(interp, nan=safe_default, posinf=127.0, neginf=0.0)
    return np.clip(interp, 0.0, 127.0).astype(np.float32)


def render_one_track(tcfg: dict, total_frames: int, sr: int, out_dir: str, hall_irs: dict, sso_dir: str,
                     backend: Optional[str] = None):
    """Render one multi-desk symphonic stem via native Rust/Go/C++20 engine + 5-tier concert hall convolution."""
    t0 = time.time()
    if total_frames < 64 or total_frames > MAX_SCORE_TOTAL_SAMPLES or total_frames > (2**31 // 2 - 1):
        raise ValueError(f"Invalid total_frames for rendering: {total_frames}")
    if sr < 8000 or sr > 384000:
        raise ValueError(f"Invalid sample rate for rendering: {sr}")

    lib = get_native_lib(backend=backend)
    fname = safe_stem_filename(tcfg["filename"])
    out_path = safe_child_path(out_dir, fname, allow_abs_within_base=False)

    desks = int(tcfg.get("desks", 1))
    if not (1 <= desks <= MAX_DESKS):
        raise ValueError(f"Track '{fname}' desks={desks} out of allowed range [1, {MAX_DESKS}].")
    notes = tcfg["notes"]
    if not isinstance(notes, list):
        raise ValueError(f"Track '{fname}' notes must be a list.")
    if len(notes) * desks > MAX_VOICE_EVENTS_PER_TRACK:
        raise ValueError(
            f"Track '{fname}' exceeds maximum voice event limit ({len(notes) * desks} > {MAX_VOICE_EVENTS_PER_TRACK})."
        )

    sfz_list = tcfg["sfz_files"]
    if not isinstance(sfz_list, list) or len(sfz_list) > MAX_SFZ_FILES_PER_TRACK:
        raise ValueError(f"Track '{fname}' has invalid sfz_files count (max {MAX_SFZ_FILES_PER_TRACK}).")
    all_regions = []
    default_cc1 = 96.0
    for item in sfz_list:
        if isinstance(item, (list, tuple)):
            if len(item) < 2:
                raise ValueError(f"Track '{fname}' has malformed sfz_files tuple: {item!r}")
            rel, gdb = item[0], float(item[1])
            if not math.isfinite(gdb):
                raise ValueError(f"Track '{fname}' has non-finite SFZ gain_db: {gdb}")
        else:
            rel, gdb = item, 0.0
        full_p = safe_child_path(sso_dir, rel, allow_abs_within_base=True)
        regs, d_cc1 = parse_sfz(full_p, extra_gain_db=gdb, allowed_root=sso_dir)
        all_regions.extend(regs)
        default_cc1 = d_cc1

    if not all_regions:
        raise RuntimeError(f"No SFZ regions loaded for {fname}: {tcfg['sfz_files']}")

    used_pitches = set(int(n[2]) for n in notes)
    active_regions = [r for r in all_regions if any(r["lokey"] <= p <= r["hikey"] for p in used_pitches)]

    if not active_regions:
        sf.write(out_path, np.zeros((total_frames, 2), dtype=np.float32), sr, subtype="PCM_24")
        return fname, -120.0, -120.0, 0.0

    path_to_idx, sample_arrays, sample_bufs = {}, [], []
    for r in active_regions:
        sp = r["sample_path"]
        if sp not in path_to_idx:
            arr, s_sr, smpl_s, smpl_e = load_sample_cached(sp)
            path_to_idx[sp] = len(sample_arrays)
            sample_arrays.append(arr)
            sample_bufs.append(SampleBufC(
                data=arr.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                num_frames=arr.shape[0], sample_rate=s_sr,
                smpl_loop_start=smpl_s, smpl_loop_end=smpl_e,
            ))

    atk_ovr = tcfg.get("attack_override")
    rel_ovr = tcfg.get("release_override")
    off_ovr = tcfg.get("offset_override")
    auto_loop = bool(tcfg.get("auto_sustain_loop", False))
    veltrack_ovr = tcfg.get("veltrack_override")
    for oname, oval, lo_b, hi_b in (
        ("attack_override", atk_ovr, 0.0, 60.0),
        ("release_override", rel_ovr, 0.0, 120.0),
        ("veltrack_override", veltrack_ovr, 0.0, 100.0),
    ):
        if oval is not None:
            fv = float(oval)
            if not math.isfinite(fv) or not (lo_b <= fv <= hi_b):
                raise ValueError(f"Track '{fname}' override {oname}={oval} out of range [{lo_b}, {hi_b}].")
    if off_ovr is not None:
        if isinstance(off_ovr, bool) or not math.isfinite(float(off_ovr)):
            raise ValueError(f"Track '{fname}' has invalid offset_override={off_ovr}")
        off_ovr = int(off_ovr)
        if not (0 <= off_ovr <= MAX_SAMPLE_FRAMES):
            raise ValueError(f"Track '{fname}' offset_override={off_ovr} out of range [0, {MAX_SAMPLE_FRAMES}].")

    c_regions = (RegionDescC * len(active_regions))()
    for i, r in enumerate(active_regions):
        lm = 3 if (auto_loop and r["loop_mode"] == 0) else r["loop_mode"]
        c_regions[i] = RegionDescC(
            sample_idx=path_to_idx[r["sample_path"]],
            lokey=r["lokey"], hikey=r["hikey"], pitch_keycenter=r["pitch_keycenter"],
            lovel=r["lovel"], hivel=r["hivel"], seq_pos=r["seq_pos"], seq_len=r["seq_len"],
            xfin_lovel=r["xfin_lovel"], xfin_hivel=r["xfin_hivel"],
            xfout_lovel=r["xfout_lovel"], xfout_hivel=r["xfout_hivel"],
            xfin_locc1=r["xfin_locc1"], xfin_hicc1=r["xfin_hicc1"],
            xfout_locc1=r["xfout_locc1"], xfout_hicc1=r["xfout_hicc1"],
            tune_cents=r["tune_cents"], transpose=r["transpose"],
            volume_db=r["volume_db"], gain_cc1_db=r["gain_cc1_db"],
            amp_veltrack=float(veltrack_ovr) if veltrack_ovr is not None else r["amp_veltrack"],
            pan=r["pan"], offset=int(off_ovr) if off_ovr is not None else r["offset"],
            ampeg_attack=float(atk_ovr) if atk_ovr is not None else r["ampeg_attack"],
            ampeg_vel2attack=0.0 if atk_ovr is not None else r["ampeg_vel2attack"],
            ampeg_hold=r["ampeg_hold"], ampeg_decay=r["ampeg_decay"],
            ampeg_sustain=r["ampeg_sustain"],
            ampeg_release=float(rel_ovr) if rel_ovr is not None else r["ampeg_release"],
            loop_mode=lm, loop_start=r["loop_start"], loop_end=r["loop_end"],
            cutoff_hz=r["cutoff_hz"], cutoff_cc1_hz=r["cutoff_cc1_hz"],
            fil_veltrack_hz=r["fil_veltrack_hz"], fil_keycenter=r["fil_keycenter"],
            fil_keytrack=r["fil_keytrack"], fil_poles=r["fil_poles"],
        )

    base_pan = float(tcfg.get("pan", 0.0))
    pan_spread = float(tcfg.get("pan_spread", 0.16))
    timing_ms = float(tcfg.get("timing_ms", 10.0))
    detune_c = float(tcfg.get("detune_cents", 4.5))
    vib_rate = float(tcfg.get("vib_rate", 5.2))
    vib_depth = float(tcfg.get("vib_depth", 0.0))
    vib_delay = float(tcfg.get("vib_delay", 0.24))
    for pname, pval, lo_p, hi_p in (
        ("pan", base_pan, -1.0, 1.0),
        ("pan_spread", pan_spread, 0.0, 2.0),
        ("timing_ms", timing_ms, 0.0, 1000.0),
        ("detune_cents", detune_c, -1200.0, 1200.0),
        ("vib_rate", vib_rate, 0.0, 50.0),
        ("vib_depth", vib_depth, 0.0, 600.0),
        ("vib_delay", vib_delay, 0.0, 60.0),
    ):
        if not math.isfinite(pval) or not (lo_p <= pval <= hi_p):
            raise ValueError(f"Track '{fname}' parameter {pname}={pval} out of range [{lo_p}, {hi_p}].")

    rng = random.Random(sum(ord(ch) * (idx + 1) for idx, ch in enumerate(fname)) & 0xFFFFFFFF)
    desk_gain = 1.0 / math.sqrt(float(desks))
    voice_list, rr_counts = [], {}

    for start_s, end_s, pitch, vel in notes:
        p = int(pitch)
        rr = rr_counts.get(p, 0)
        rr_counts[p] = rr + 1
        for d in range(desks):
            if desks == 1:
                d_pan = base_pan
                d_det = rng.uniform(-detune_c * 0.35, detune_c * 0.35)
                d_jit = rng.uniform(-timing_ms * 0.3, timing_ms * 0.3)
            else:
                frac = (d / float(desks - 1)) * 2.0 - 1.0
                d_pan = max(-1.0, min(1.0, base_pan + frac * pan_spread))
                d_det = frac * detune_c + rng.uniform(-1.8, 1.8)
                d_jit = (d * timing_ms * 0.45) + rng.uniform(-timing_ms * 0.45, timing_ms * 0.45)
            sf_on = max(0, min(total_frames - 64, int(start_s) + int(round(d_jit * 0.001 * sr))))
            sf_off = max(sf_on + 64, min(total_frames - 1, int(end_s) + int(round(d_jit * 0.0006 * sr))))
            voice_list.append(VoiceEventC(
                start_frame=sf_on, release_frame=sf_off, midi_note=p,
                velocity=max(1, min(127, int(vel))),
                desk_detune_cents=float(d_det), desk_pan=float(d_pan), desk_gain=float(desk_gain),
                vib_rate_hz=float(vib_rate + rng.uniform(-0.35, 0.35)),
                vib_depth_cents=float(vib_depth * rng.uniform(0.85, 1.15)),
                vib_delay_sec=float(max(0.05, vib_delay + rng.uniform(-0.05, 0.06))),
                vib_phase0=float(rng.uniform(0.0, 2.0 * math.pi)),
                rr_index=rr + d,
            ))

    c_samples = (SampleBufC * len(sample_bufs))(*sample_bufs)
    c_events = (VoiceEventC * len(voice_list))(*voice_list)
    cc1_arr = build_cc_curve(tcfg.get("cc1", []), total_frames, default_val=default_cc1)
    cc11_arr = build_cc_curve(tcfg.get("cc11", []), total_frames, default_val=116.0)
    out_buf = np.zeros((total_frames, 2), dtype=np.float32)

    lib.render_sfz_track(
        c_samples, len(sample_bufs), c_regions, len(active_regions),
        c_events, len(voice_list),
        cc1_arr.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
        cc11_arr.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
        len(cc1_arr),
        out_buf.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
        total_frames, sr,
    )

    role = str(tcfg.get("role", "ensemble")).lower()
    role_profile = ROLE_HEADROOM_PROFILES.get(role, ROLE_HEADROOM_PROFILES["ensemble"])

    raw_wet_scale = tcfg.get("hall_wet_scale")
    hall_wet_scale = float(raw_wet_scale if raw_wet_scale is not None else (role_profile["hall_wet_scale"] or 1.0))
    if not math.isfinite(hall_wet_scale) or not (0.0 <= hall_wet_scale <= 10.0):
        raise ValueError(f"Track '{fname}' has invalid hall_wet_scale={hall_wet_scale} (expected [0, 10]).")
    out_buf = apply_hall_convolution(
        out_buf,
        tcfg.get("hall_tier", "mid_winds_keys"),
        hall_irs,
        wet_scale=hall_wet_scale,
        pan=base_pan,
    )

    # Subtle Mid/Side stereo imaging refinement per musical role (no-op for width == 1.0)
    raw_width = tcfg.get("stereo_width")
    stereo_width = float(raw_width if raw_width is not None else (role_profile["stereo_width"] or 1.0))
    if not math.isfinite(stereo_width) or not (0.0 <= stereo_width <= 4.0):
        raise ValueError(f"Track '{fname}' has invalid stereo_width={stereo_width} (expected [0, 4]).")
    if abs(stereo_width - 1.0) > 1e-4:
        mid = 0.5 * (out_buf[:, 0] + out_buf[:, 1])
        side = 0.5 * (out_buf[:, 0] - out_buf[:, 1]) * stereo_width
        out_buf[:, 0] = mid + side
        out_buf[:, 1] = mid - side

    sos_dc = butter(1, 22.0, btype="highpass", fs=sr, output="sos")
    out_buf[:, 0] = sosfilt(sos_dc, out_buf[:, 0])
    out_buf[:, 1] = sosfilt(sos_dc, out_buf[:, 1])

    fi = min(480, total_frames)
    out_buf[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)[:, None]
    fo = min(int(2.2 * sr), total_frames)
    out_buf[-fo:] *= (np.linspace(1.0, 0.0, fo, dtype=np.float32) ** 1.6)[:, None]

    peak = float(np.max(np.abs(out_buf)))
    target_db = float(tcfg.get("target_db", -5.5))
    if not math.isfinite(target_db) or not (-96.0 <= target_db <= 6.0):
        raise ValueError(f"Track '{fname}' target_db={target_db} out of range [-96, 6].")
    normalize_exact = bool(tcfg.get("normalize_exact", False))

    role_ceiling = role_profile.get("ceiling_db")
    if role != "ensemble" and role_ceiling is not None and not normalize_exact:
        effective_target_db = min(target_db, float(role_ceiling))
    else:
        effective_target_db = target_db

    max_gain_db = tcfg.get("max_gain_db")
    if max_gain_db is None:
        max_gain_db = role_profile.get("max_gain_db")
    if max_gain_db is not None:
        mg_f = float(max_gain_db)
        if not math.isfinite(mg_f) or not (-96.0 <= mg_f <= 60.0):
            raise ValueError(f"Track '{fname}' max_gain_db={max_gain_db} out of range [-96, 60].")
        max_gain_db = mg_f
    if peak > 1e-6:
        desired_gain = (10.0 ** (effective_target_db / 20.0)) / peak
        if max_gain_db is not None and not normalize_exact:
            gain = min(desired_gain, 10.0 ** (float(max_gain_db) / 20.0))
        else:
            gain = desired_gain
        out_buf *= gain

    peak_db = 20.0 * math.log10(max(float(np.max(np.abs(out_buf))), 1e-12))
    rms_db = 20.0 * math.log10(max(float(np.sqrt(np.mean(out_buf ** 2))), 1e-12))
    sf.write(out_path, out_buf, sr, subtype="PCM_24")
    return fname, peak_db, rms_db, time.time() - t0


def render_score(score_json_path: str, out_dir: str = None, sso_dir: str = None,
                 only_tracks=None, max_workers: int = 8, backend: Optional[str] = None,
                 symphony_size=None):
    """Render all (or selected) tracks in a score JSON into 48 kHz / 24-bit stereo stems."""
    t_all = time.time()
    spec = load_json_bounded(score_json_path)
    if not isinstance(spec, dict):
        raise ValueError(f"Score JSON must be an object: {score_json_path}")

    if symphony_size is not None:
        spec = scale_score_for_symphony_size(spec, symphony_size)

    sr = int(spec["sample_rate"])
    total_frames = int(spec["total_samples"])
    if total_frames < 64 or total_frames > MAX_SCORE_TOTAL_SAMPLES or total_frames > (2**31 // 2 - 1):
        raise ValueError(f"Invalid total_samples in score: {total_frames}")
    if sr < 8000 or sr > 384000:
        raise ValueError(f"Invalid sample_rate in score: {sr}")
    # Never trust an arbitrary `out_dir` path embedded inside an untrusted score.json.
    stem_dir = out_dir or os.path.join(os.path.dirname(os.path.abspath(score_json_path)), "stems")
    os.makedirs(stem_dir, exist_ok=True)
    sso_root = resolve_sso_dir(sso_dir)

    tracks = spec["tracks"]
    if not isinstance(tracks, list) or len(tracks) > MAX_SCORE_TRACKS:
        raise ValueError(f"Invalid tracks list in score (max {MAX_SCORE_TRACKS}).")
    if only_tracks:
        allow = set(only_tracks)
        tracks = [t for t in tracks if t["filename"] in allow]

    binfo = get_engine_backend_info(backend=backend)
    hall_irs = build_concert_hall_irs(sr)
    safe_max_workers = max(1, min(int(max_workers), 64))
    workers = min(safe_max_workers, os.cpu_count() or 4, max(1, len(tracks)))
    sz_info = spec.get("symphony_size")
    sz_tag = f", {sz_info['musicians']}-piece {sz_info['tier']}" if isinstance(sz_info, dict) and "musicians" in sz_info else ""
    print(f"Rendering {len(tracks)} real symphonic stems via [{binfo['backend']}]{sz_tag} ({workers} threads, {total_frames/sr:.1f}s @ {sr} Hz)...")

    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(render_one_track, t, total_frames, sr, stem_dir, hall_irs, sso_root, backend) for t in tracks]
        for fut in concurrent.futures.as_completed(futs):
            fname, pdb, rdb, dt = fut.result()
            results.append((fname, pdb, rdb, dt))
            print(f"  rendered {fname:40s} | peak={pdb:+6.2f} dB | rms={rdb:+6.2f} dB | {dt:.2f}s", flush=True)

    results.sort(key=lambda x: x[0])
    print(f"Finished {len(results)} stems in {time.time() - t_all:.1f}s -> {stem_dir}")
    return results
