"""Score/Blueprint validation, path confinement helpers, and automated mastering QC gate evaluation."""

import json
import math
import os
import re
import stat
from typing import Dict, List, Tuple

from .symphony_size import parse_symphony_size

MAX_BLUEPRINT_MOVEMENTS = 24
MAX_BLUEPRINT_TOTAL_BARS = 512
MAX_MELODY_EVENTS_PER_MOVEMENT = 2048
MAX_SCORE_TOTAL_SAMPLES = 48000 * 3600  # 1 hour @ 48 kHz
MAX_SCORE_TRACKS = 128
MAX_VOICE_EVENTS_PER_TRACK = 500000
MAX_SCORE_JSON_BYTES = 64 * 1024 * 1024  # 64 MiB
MAX_DESKS = 16
MAX_BLUEPRINT_STR_LEN = 256
MAX_BLUEPRINT_NOTES_LEN = 4096

_SAFE_STEM_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}\.wav$", re.IGNORECASE)


def _reject_nonstandard_json_constant(token: str):
    raise ValueError(f"Non-standard JSON numeric constant not permitted: {token!r}")


def load_json_bounded(path: str, max_bytes: int = MAX_SCORE_JSON_BYTES):
    """Safely load a regular JSON file up to `max_bytes`, rejecting NaN/Infinity constants."""
    if not isinstance(path, str) or not path or "\x00" in path:
        raise ValueError(f"Invalid JSON path: {path!r}")
    st = os.stat(path)
    if not stat.S_ISREG(st.st_mode):
        raise ValueError(f"JSON path is not a regular file: {path!r}")
    if st.st_size > max_bytes:
        raise ValueError(f"JSON file exceeds maximum allowed size ({st.st_size} > {max_bytes} bytes): {path!r}")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f, parse_constant=_reject_nonstandard_json_constant)


def safe_child_path(base_dir: str, path: str, *, allow_abs_within_base: bool = True) -> str:
    """Resolve `path` and verify it remains strictly within `base_dir` (blocking path traversal)."""
    if not isinstance(path, str) or not path or "\x00" in path:
        raise ValueError(f"Invalid path value: {path!r}")
    real_base = os.path.realpath(base_dir)
    if os.path.isabs(path):
        if not allow_abs_within_base:
            raise ValueError(f"Absolute path not permitted here: {path!r}")
        real_target = os.path.realpath(path)
    else:
        real_target = os.path.realpath(os.path.join(real_base, path))
    try:
        common = os.path.commonpath([real_base, real_target])
    except ValueError as exc:
        raise ValueError(f"Path escapes allowed directory '{base_dir}': {path!r}") from exc
    if common != real_base:
        raise ValueError(f"Path escapes allowed directory '{base_dir}': {path!r}")
    return real_target


def safe_stem_filename(filename: str) -> str:
    """Validate that a stem filename is a safe single-segment `.wav` basename."""
    if not isinstance(filename, str) or not filename or "\x00" in filename:
        raise ValueError(f"Invalid stem filename: {filename!r}")
    if "/" in filename or "\\" in filename or ".." in filename:
        raise ValueError(f"Stem filename must not contain path separators or traversal: {filename!r}")
    if not _SAFE_STEM_RE.fullmatch(filename):
        raise ValueError(
            f"Stem filename must be a safe '.wav' basename matching {_SAFE_STEM_RE.pattern}: {filename!r}"
        )
    return filename


def sanitize_filename_prefix(prefix: str, fallback: str = "angelic_concerto_score") -> str:
    """Sanitize a filename prefix to alphanumeric/underscore/hyphen characters with no path traversal."""
    if not isinstance(prefix, str):
        return fallback
    safe = "".join(c if (c.isalnum() or c in ("_", "-")) else "_" for c in prefix).strip("_-.")
    while "__" in safe:
        safe = safe.replace("__", "_")
    safe = safe.lstrip("-.")
    return safe[:64] or fallback


def _to_finite_float(val):
    if isinstance(val, bool):
        raise ValueError("boolean is not a valid number")
    try:
        f = float(val)
    except OverflowError as exc:
        raise ValueError("number overflow") from exc
    if not math.isfinite(f):
        raise ValueError("non-finite number")
    return f


def _to_strict_int(val):
    if isinstance(val, bool):
        raise ValueError("boolean is not a valid integer")
    if isinstance(val, int):
        return val
    f = _to_finite_float(val)
    iv = int(round(f))
    if abs(f - iv) > 1e-6:
        raise ValueError("not an integer")
    return iv

VALID_CHORD_KEYS = {
    "i", "IV_dor", "bVI", "bVII", "bIII", "iv", "V7", "v",
    "bII", "II7", "IMaj", "vi", "iii", "VMaj", "IVMaj", "trit",
}

VALID_STYLES = {"pastoral", "forest", "adventure", "battle", "nocturne", "triumph", "epilogue", "omen"}


def validate_blueprint(bp: dict) -> List[str]:
    """Return a list of schema/musical validation issues (empty list means valid)."""
    errors: List[str] = []
    if not isinstance(bp, dict):
        return ["Blueprint must be a JSON object."]
    title = bp.get("title")
    if not isinstance(title, str) or not title.strip() or "\x00" in title:
        errors.append("Missing or invalid required top-level `title` string.")
    elif len(title) > MAX_BLUEPRINT_STR_LEN:
        errors.append(f"`title` length exceeds maximum {MAX_BLUEPRINT_STR_LEN} characters.")
    for opt_k, max_len in (("album", MAX_BLUEPRINT_STR_LEN), ("genre", MAX_BLUEPRINT_STR_LEN), ("conductor_notes", MAX_BLUEPRINT_NOTES_LEN)):
        opt_v = bp.get(opt_k)
        if opt_v is not None:
            if not isinstance(opt_v, str) or "\x00" in opt_v or len(opt_v) > max_len:
                errors.append(f"`{opt_k}` must be a string up to {max_len} characters without NUL bytes.")
    if bp.get("symphony_size") is not None:
        try:
            parse_symphony_size(bp["symphony_size"])
        except (ValueError, OverflowError) as exc:
            errors.append(f"Invalid `symphony_size`: {exc}")
    movements = bp.get("movements")
    if not isinstance(movements, list) or len(movements) == 0:
        errors.append("Blueprint must define a non-empty `movements` list.")
        return errors
    if len(movements) > MAX_BLUEPRINT_MOVEMENTS:
        errors.append(f"Blueprint defines too many movements ({len(movements)} > {MAX_BLUEPRINT_MOVEMENTS}).")
        return errors

    total_bars = 0
    for idx, mv in enumerate(movements):
        prefix = f"movements[{idx}]"
        if not isinstance(mv, dict):
            errors.append(f"{prefix} must be an object.")
            continue
        mv_name = mv.get("name")
        if not isinstance(mv_name, str) or not mv_name.strip() or "\x00" in mv_name or len(mv_name) > MAX_BLUEPRINT_STR_LEN:
            errors.append(f"{prefix}.name must be a non-empty string up to {MAX_BLUEPRINT_STR_LEN} characters.")
        mv_key = mv.get("key")
        if mv_key is not None and (not isinstance(mv_key, str) or "\x00" in mv_key or len(mv_key) > 64):
            errors.append(f"{prefix}.key must be a string up to 64 characters.")
        try:
            bpm = _to_finite_float(mv.get("bpm", 0))
            if not (40.0 <= bpm <= 200.0):
                errors.append(f"{prefix}.bpm={bpm} out of realistic orchestral range [40, 200].")
        except (TypeError, ValueError):
            errors.append(f"{prefix}.bpm must be a finite number in [40, 200].")
        try:
            bars = _to_strict_int(mv.get("bars", 0))
            if not (2 <= bars <= 64):
                errors.append(f"{prefix}.bars={bars} must be in [2, 64].")
            else:
                total_bars += bars
        except (TypeError, ValueError):
            errors.append(f"{prefix}.bars must be an integer in [2, 64].")
        if "rubato_ms" in mv and mv["rubato_ms"] is not None:
            try:
                rub = _to_finite_float(mv["rubato_ms"])
                if not (0.0 <= rub <= 200.0):
                    errors.append(f"{prefix}.rubato_ms={rub} must be in [0, 200].")
            except (TypeError, ValueError):
                errors.append(f"{prefix}.rubato_ms must be a finite number in [0, 200].")
        if "transpose" in mv and mv["transpose"] is not None:
            try:
                tr = _to_strict_int(mv["transpose"])
                if not (-24 <= tr <= 24):
                    errors.append(f"{prefix}.transpose={tr} must be in [-24, 24].")
            except (TypeError, ValueError):
                errors.append(f"{prefix}.transpose must be an integer in [-24, 24].")
        if "dynamics" in mv and mv["dynamics"] is not None:
            try:
                dyn = _to_strict_int(mv["dynamics"])
                if not (1 <= dyn <= 127):
                    errors.append(f"{prefix}.dynamics={dyn} must be in [1, 127].")
            except (TypeError, ValueError):
                errors.append(f"{prefix}.dynamics must be an integer in [1, 127].")
        style = mv.get("style", "pastoral")
        if style not in VALID_STYLES:
            errors.append(f"{prefix}.style='{style}' invalid; expected one of {sorted(VALID_STYLES)}.")
        chords = mv.get("chords", [])
        if not isinstance(chords, list) or len(chords) == 0:
            errors.append(f"{prefix}.chords must be a non-empty list of chord symbols.")
        elif len(chords) > 128:
            errors.append(f"{prefix}.chords length {len(chords)} exceeds maximum 128.")
        else:
            bad = [c for c in chords if not isinstance(c, str) or c not in VALID_CHORD_KEYS]
            if bad:
                errors.append(f"{prefix}.chords contains unknown symbols: {bad}")
        mel = mv.get("melody", [])
        if mel:
            if not isinstance(mel, list):
                errors.append(f"{prefix}.melody must be a list of [beat_offset, midi_pitch, dur_beats].")
            elif len(mel) > MAX_MELODY_EVENTS_PER_MOVEMENT:
                errors.append(f"{prefix}.melody length {len(mel)} exceeds maximum {MAX_MELODY_EVENTS_PER_MOVEMENT}.")
            else:
                for ni, item in enumerate(mel):
                    if not isinstance(item, (list, tuple)) or len(item) != 3:
                        errors.append(f"{prefix}.melody[{ni}] must be [beat_offset, midi_pitch, dur_beats].")
                        break
                    beat_off, pitch, dur = item
                    try:
                        bo_f = _to_finite_float(beat_off)
                        if not (0.0 <= bo_f <= 512.0):
                            errors.append(f"{prefix}.melody[{ni}] beat_offset must be in [0, 512].")
                    except (TypeError, ValueError):
                        errors.append(f"{prefix}.melody[{ni}] beat_offset must be finite.")
                    try:
                        p_i = _to_strict_int(pitch)
                        if not (36 <= p_i <= 96):
                            errors.append(f"{prefix}.melody[{ni}] pitch {pitch} outside [36, 96].")
                    except (TypeError, ValueError):
                        errors.append(f"{prefix}.melody[{ni}] pitch must be an integer in [36, 96].")
                    try:
                        dur_f = _to_finite_float(dur)
                        if not (0.0 < dur_f <= 64.0):
                            errors.append(f"{prefix}.melody[{ni}] duration must be in (0, 64].")
                    except (TypeError, ValueError):
                        errors.append(f"{prefix}.melody[{ni}] duration must be finite and in (0, 64].")
    if total_bars > MAX_BLUEPRINT_TOTAL_BARS:
        errors.append(f"Total bars across movements ({total_bars}) exceeds maximum {MAX_BLUEPRINT_TOTAL_BARS}.")
    return errors


def validate_score_payload(payload: dict) -> List[str]:
    """Audit a compiled score.json payload for duration, path safety, non-empty tracks, and note safety."""
    errors: List[str] = []
    if not isinstance(payload, dict):
        return ["Score payload must be a JSON object."]
    try:
        sr = _to_strict_int(payload.get("sample_rate", 0))
    except (TypeError, ValueError):
        sr = 0
    try:
        total_samples = _to_strict_int(payload.get("total_samples", 0))
    except (TypeError, ValueError):
        total_samples = 0
    if sr != 48000:
        errors.append(f"Expected 48000 Hz sample_rate, got {sr}.")
    if total_samples < 48000:
        errors.append(f"total_samples too small: {total_samples}.")
    elif total_samples > MAX_SCORE_TOTAL_SAMPLES:
        errors.append(f"total_samples too large: {total_samples} > {MAX_SCORE_TOTAL_SAMPLES}.")
    for s_idx, seg in enumerate(payload.get("segments", []) or []):
        if isinstance(seg, dict) and "bpm" in seg:
            try:
                bpm = _to_finite_float(seg["bpm"])
                if bpm <= 0.0:
                    errors.append(f"segments[{s_idx}].bpm must be > 0 (got {bpm}).")
            except (TypeError, ValueError):
                errors.append(f"segments[{s_idx}].bpm must be a positive finite number.")
    tracks = payload.get("tracks", [])
    if not isinstance(tracks, list) or not tracks:
        errors.append("Score has zero tracks.")
        return errors
    if len(tracks) > MAX_SCORE_TRACKS:
        errors.append(f"Score exceeds maximum track count ({len(tracks)} > {MAX_SCORE_TRACKS}).")
        return errors
    empty_tracks = [t.get("filename", "<unknown>") for t in tracks if isinstance(t, dict) and not t.get("notes")]
    if len(empty_tracks) == len(tracks):
        errors.append("All tracks have zero notes.")
    for t_idx, t in enumerate(tracks):
        if not isinstance(t, dict):
            errors.append(f"tracks[{t_idx}] must be an object.")
            continue
        fname = t.get("filename")
        try:
            safe_stem_filename(fname)
        except ValueError as exc:
            errors.append(f"tracks[{t_idx}]: {exc}")
        desks = 1
        desks_raw = t.get("desks", 1)
        try:
            desks = _to_strict_int(desks_raw)
            if not (1 <= desks <= MAX_DESKS):
                errors.append(f"tracks[{t_idx}].desks={desks} must be in [1, {MAX_DESKS}].")
                desks = 1
        except (TypeError, ValueError):
            errors.append(f"tracks[{t_idx}].desks must be an integer in [1, {MAX_DESKS}].")
        notes = t.get("notes", [])
        if not isinstance(notes, list):
            errors.append(f"tracks[{t_idx}].notes must be a list.")
            continue
        if len(notes) * desks > MAX_VOICE_EVENTS_PER_TRACK:
            errors.append(
                f"tracks[{t_idx}] exceeds maximum voice events ({len(notes) * desks} > {MAX_VOICE_EVENTS_PER_TRACK})."
            )
            continue
        for note in notes:
            if not isinstance(note, (list, tuple)) or len(note) != 4:
                errors.append(f"Invalid note tuple in {fname}: {note}")
                break
            try:
                s0 = _to_strict_int(note[0])
                s1 = _to_strict_int(note[1])
                p = _to_strict_int(note[2])
                v = _to_strict_int(note[3])
            except (TypeError, ValueError):
                errors.append(f"Non-integer note fields in {fname}: {note}")
                break
            if s0 < 0 or s1 > total_samples or s1 <= s0:
                errors.append(f"Invalid sample bounds in {fname}: {note}")
                break
            if not (0 <= p <= 127 and 1 <= v <= 127):
                errors.append(f"Invalid MIDI pitch/vel in {fname}: {note}")
                break
    return errors


def evaluate_qc_gates(qc_stats: dict, bounce_info: dict = None) -> Tuple[bool, List[str], Dict[str, float]]:
    """
    Evaluate symphonic mastering acceptance gates and return:
      (passed, findings, suggested_bus_fader_deltas_db)
    """
    findings: List[str] = []
    bus_deltas: Dict[str, float] = {}

    if qc_stats.get("clips", 0) > 0:
        findings.append(f"FAIL: Detected {qc_stats['clips']} clipped samples (>= 0 dBFS).")
        bus_deltas["__all__"] = -1.5
    if qc_stats.get("has_nan"):
        findings.append("FAIL: Master contains NaN or Inf values.")

    tail = float(qc_stats.get("tail_peak_db", 0.0))
    if tail > -55.0:
        findings.append(f"FAIL: Final 0.2s tail is not silent ({tail:+.2f} dBFS > -55.0 dBFS).")

    crest = float(qc_stats.get("crest_db", 0.0))
    if crest < 9.5:
        findings.append(f"WARN: Low crest factor ({crest:.2f} dB < 9.5 dB); mix may be over-compressed.")
        bus_deltas["__all__"] = min(bus_deltas.get("__all__", 0.0), -1.0)

    if bounce_info:
        tp = float(bounce_info.get("true_peak_db", -1.5))
        lufs = float(bounce_info.get("lufs", -12.5))
        if tp > -1.0:
            findings.append(f"FAIL: True peak overshoot ({tp:+.2f} dBTP > -1.0 dBTP).")
            bus_deltas["__all__"] = min(bus_deltas.get("__all__", 0.0), -1.2)
        if lufs > -10.5:
            findings.append(f"WARN: Loudness too hot for symphonic master ({lufs:.2f} LUFS > -10.5 LUFS).")
            bus_deltas["__all__"] = min(bus_deltas.get("__all__", 0.0), -1.2)
        elif lufs < -16.5:
            findings.append(f"WARN: Master quiet ({lufs:.2f} LUFS < -16.5 LUFS); raising ensemble bus headroom.")
            bus_deltas["__all__"] = max(bus_deltas.get("__all__", 0.0), +1.5)

    sections = qc_stats.get("sections", [])
    for sec in sections:
        if sec.get("corr", 1.0) < 0.15:
            findings.append(f"WARN: Low stereo correlation ({sec['corr']:+.2f}) in '{sec['name']}'.")
        low_pct = sec.get("bands", {}).get("low", 0.0)
        if low_pct > 45.0:
            findings.append(f"WARN: Heavy low-mid buildup ({low_pct:.1f}%) in '{sec['name']}'; attenuating Low Strings & Organ.")
            bus_deltas["Low Strings Bus"] = -1.2
            bus_deltas["Organ Choir Bus"] = -1.0

    passed = not any(f.startswith("FAIL:") for f in findings)
    return passed, findings, bus_deltas
