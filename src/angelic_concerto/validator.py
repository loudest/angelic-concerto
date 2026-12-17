"""Score/Blueprint validation and automated mastering QC gate evaluation."""

from typing import Dict, List, Tuple

from .symphony_size import parse_symphony_size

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
    if not bp.get("title"):
        errors.append("Missing required top-level `title`.")
    if bp.get("symphony_size") is not None:
        try:
            parse_symphony_size(bp["symphony_size"])
        except ValueError as exc:
            errors.append(f"Invalid `symphony_size`: {exc}")
    movements = bp.get("movements")
    if not isinstance(movements, list) or len(movements) == 0:
        errors.append("Blueprint must define a non-empty `movements` list.")
        return errors

    for idx, mv in enumerate(movements):
        prefix = f"movements[{idx}]"
        if not isinstance(mv, dict):
            errors.append(f"{prefix} must be an object.")
            continue
        bpm = float(mv.get("bpm", 0))
        if not (40.0 <= bpm <= 200.0):
            errors.append(f"{prefix}.bpm={bpm} out of realistic orchestral range [40, 200].")
        bars = int(mv.get("bars", 0))
        if not (2 <= bars <= 64):
            errors.append(f"{prefix}.bars={bars} must be in [2, 64].")
        style = mv.get("style", "pastoral")
        if style not in VALID_STYLES:
            errors.append(f"{prefix}.style='{style}' invalid; expected one of {sorted(VALID_STYLES)}.")
        chords = mv.get("chords", [])
        if not isinstance(chords, list) or len(chords) == 0:
            errors.append(f"{prefix}.chords must be a non-empty list of chord symbols.")
        else:
            bad = [c for c in chords if c not in VALID_CHORD_KEYS]
            if bad:
                errors.append(f"{prefix}.chords contains unknown symbols: {bad}")
        mel = mv.get("melody", [])
        if mel:
            for ni, item in enumerate(mel):
                if not isinstance(item, (list, tuple)) or len(item) != 3:
                    errors.append(f"{prefix}.melody[{ni}] must be [beat_offset, midi_pitch, dur_beats].")
                    break
                _, pitch, dur = item
                if not (36 <= int(pitch) <= 96):
                    errors.append(f"{prefix}.melody[{ni}] pitch {pitch} outside [36, 96].")
                if float(dur) <= 0.0:
                    errors.append(f"{prefix}.melody[{ni}] duration must be > 0.")
    return errors


def validate_score_payload(payload: dict) -> List[str]:
    """Audit a compiled score.json payload for duration, non-empty tracks, and note safety."""
    errors: List[str] = []
    sr = int(payload.get("sample_rate", 0))
    total_samples = int(payload.get("total_samples", 0))
    if sr != 48000:
        errors.append(f"Expected 48000 Hz sample_rate, got {sr}.")
    if total_samples < 48000:
        errors.append(f"total_samples too small: {total_samples}.")
    tracks = payload.get("tracks", [])
    if not tracks:
        errors.append("Score has zero tracks.")
        return errors
    empty_tracks = [t["filename"] for t in tracks if not t.get("notes")]
    if len(empty_tracks) == len(tracks):
        errors.append("All tracks have zero notes.")
    for t in tracks:
        for note in t.get("notes", []):
            s0, s1, p, v = note
            if s0 < 0 or s1 > total_samples or s1 <= s0:
                errors.append(f"Invalid sample bounds in {t['filename']}: {note}")
                break
            if not (0 <= p <= 127 and 1 <= v <= 127):
                errors.append(f"Invalid MIDI pitch/vel in {t['filename']}: {note}")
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
