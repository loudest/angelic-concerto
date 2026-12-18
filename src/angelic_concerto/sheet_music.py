"""
Orchestral Sheet Music Export Engine for Angelic Concerto.

Converts any compiled Angelic Concerto `score.json` into:
  - Standard MusicXML 4.0 (`.musicxml`) and compressed MusicXML (`.mxl`) for
    MuseScore, Dorico, Sibelius, Finale, Logic Pro, and Flat.io
  - Engraved multi-page printable vector PDF sheet music (`.pdf`) via Matplotlib
  - Multi-track Standard MIDI File Format 1 (`.mid`) with tempo map & markers

Supports three score layouts:
  - `full`: Full conductor's orchestral score (articulation stems consolidated onto
    authentic orchestral staves with staccato/tremolo/pizzicato markings and grand staves)
  - `condensed`: Readable 8-staff condensed concert score for study & rehearsal
  - `piano`: Playable 2-staff Concert Grand Piano reduction (Treble + Bass grand staff)
"""

import json
import math
import os
import re
import struct
import xml.etree.ElementTree as ET
import zipfile
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

from .validator import MAX_SCORE_TRACKS, load_json_bounded, safe_child_path, sanitize_filename_prefix

_XML_INVALID_CTRL_RE = re.compile(r"[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]")


def _clean_xml_text(val: Any, fallback: str = "") -> str:
    if val is None:
        return fallback
    return _XML_INVALID_CTRL_RE.sub("", str(val))

# Standard print/tablet PDF page presets (width_inches, height_inches)
PDF_PAGE_PRESETS: Dict[str, Tuple[float, float]] = {
    "letter": (8.5, 11.0),
    "letter-landscape": (11.0, 8.5),
    "a4": (8.27, 11.69),
    "a4-landscape": (11.69, 8.27),
    "a3": (11.69, 16.54),
    "a3-landscape": (16.54, 11.69),
    "tabloid": (11.0, 17.0),
    "tabloid-landscape": (17.0, 11.0),
    "ledger": (17.0, 11.0),
    "concert": (9.0, 12.0),
    "concert-landscape": (12.0, 9.0),
    "conductor": (11.0, 14.0),
    "conductor-landscape": (14.0, 11.0),
    "ipad": (8.5, 11.3),
    "ipad-landscape": (11.3, 8.5),
}


def parse_pdf_page_size(
    page_size: Optional[Union[str, Sequence[float]]] = None,
    page_width: Optional[float] = None,
    page_height: Optional[float] = None,
    layout: str = "condensed",
) -> Tuple[float, float]:
    """
    Resolve `(width_inches, height_inches)` for engraved sheet music PDFs from a preset
    name (`letter`, `a4`, `a4-landscape`, `a3`, `tabloid`, `concert`, `conductor`, `ipad`),
    a custom dimension string (`11x17`, `9x12in`, `210x297mm`, `21x29.7cm`, `612x792pt`),
    a `(w, h)` tuple in inches, or explicit `page_width` / `page_height` overrides in inches.
    """
    default_sizes = {
        "piano": (8.5, 11.0),
        "condensed": (11.0, 8.5),
        "full": (11.0, 14.0),
    }
    base_w, base_h = default_sizes.get((layout or "condensed").lower(), (11.0, 8.5))

    ps_w: Optional[float] = None
    ps_h: Optional[float] = None
    if page_size is not None:
        if isinstance(page_size, (tuple, list)) and len(page_size) == 2:
            ps_w, ps_h = float(page_size[0]), float(page_size[1])
        elif isinstance(page_size, str):
            raw = page_size.strip().lower()
            key = raw.replace("_", "-").replace(" ", "-")
            if raw in PDF_PAGE_PRESETS:
                ps_w, ps_h = PDF_PAGE_PRESETS[raw]
            elif key in PDF_PAGE_PRESETS:
                ps_w, ps_h = PDF_PAGE_PRESETS[key]
            else:
                m = re.match(
                    r"^\s*(\d+(?:\.\d+)?)\s*[x\u00d7,\s]\s*(\d+(?:\.\d+)?)\s*(in|mm|cm|pt)?\s*$",
                    raw,
                )
                if not m:
                    known = ", ".join(sorted({"letter", "letter-landscape", "a4", "a4-landscape", "a3", "tabloid", "concert", "conductor", "ipad"}))
                    raise ValueError(
                        f"Invalid PDF page_size '{page_size}'. Use 'WxH' (e.g. '11x17', '210x297mm') or a preset ({known})."
                    )
                val_w, val_h, unit = float(m.group(1)), float(m.group(2)), (m.group(3) or "in")
                scale_to_in = {"in": 1.0, "mm": 1.0 / 25.4, "cm": 1.0 / 2.54, "pt": 1.0 / 72.0}[unit]
                ps_w, ps_h = val_w * scale_to_in, val_h * scale_to_in
        else:
            raise ValueError(f"Unsupported page_size value: {page_size!r}")

    req_w = float(page_width) if page_width is not None else ps_w
    req_h = float(page_height) if page_height is not None else ps_h

    if req_w is not None and req_h is not None:
        out_w, out_h = req_w, req_h
    elif req_w is not None:
        out_w = req_w
        out_h = req_w * (base_h / base_w)
    elif req_h is not None:
        out_h = req_h
        out_w = req_h * (base_w / base_h)
    else:
        out_w, out_h = base_w, base_h

    if not (3.0 <= out_w <= 60.0 and 3.0 <= out_h <= 60.0):
        raise ValueError(f"PDF page dimensions must be between 3 and 60 inches (got {out_w:.2f}x{out_h:.2f} in).")
    return round(out_w, 3), round(out_h, 3)

# Divisions per quarter note: 12 supports quarters (12), eighths (6), sixteenths (3),
# dotted values (9, 18, 36), and eighth/quarter triplets (4, 8) cleanly.
DIVISIONS = 12
MEASURE_DIVS = 4 * DIVISIONS  # 48 divisions per 4/4 measure

# Musical key signature mapping: key label -> (fifths, mode)
KEY_SIGNATURES: Dict[str, Tuple[int, str]] = {
    "c major": (0, "major"),    "a minor": (0, "minor"),
    "g major": (1, "major"),    "e minor": (1, "minor"),
    "d major": (2, "major"),    "b minor": (2, "minor"),
    "a major": (3, "major"),    "f# minor": (3, "minor"),  "f♯ minor": (3, "minor"),
    "e major": (4, "major"),    "c# minor": (4, "minor"),  "c♯ minor": (4, "minor"),
    "b major": (5, "major"),    "g# minor": (5, "minor"),  "g♯ minor": (5, "minor"),
    "f# major": (6, "major"),   "d# minor": (6, "minor"),
    "f major": (-1, "major"),   "d minor": (-1, "minor"),
    "bb major": (-2, "major"),  "b♭ major": (-2, "major"), "g minor": (-2, "minor"),
    "eb major": (-3, "major"),  "e♭ major": (-3, "major"), "c minor": (-3, "minor"),
    "ab major": (-4, "major"),  "a♭ major": (-4, "major"), "f minor": (-4, "minor"),
    "db major": (-5, "major"),  "d♭ major": (-5, "major"), "bb minor": (-5, "minor"),
    "gb major": (-6, "major"),  "eb minor": (-6, "minor"),
}

# Pitch-class spelling tables (step, alter) for sharp vs flat keys
SHARP_SPELLING: List[Tuple[str, int]] = [
    ("C", 0), ("C", 1), ("D", 0), ("D", 1), ("E", 0), ("F", 0),
    ("F", 1), ("G", 0), ("G", 1), ("A", 0), ("A", 1), ("B", 0),
]
FLAT_SPELLING: List[Tuple[str, int]] = [
    ("C", 0), ("D", -1), ("D", 0), ("E", -1), ("E", 0), ("F", 0),
    ("G", -1), ("G", 0), ("A", -1), ("A", 0), ("B", -1), ("B", 0),
]

STEP_TO_DIATONIC = {"C": 0, "D": 1, "E": 2, "F": 3, "G": 4, "A": 5, "B": 6}
SHARP_ORDER = ["F", "C", "G", "D", "A", "E", "B"]
FLAT_ORDER = ["B", "E", "A", "D", "G", "C", "F"]

# Clean single-symbol note durations (in divisions, DIVISIONS = 12)
# Maps div length -> (musicxml_type, dots)
STANDARD_DURATIONS: List[Tuple[int, str, int]] = [
    (48, "whole", 0),
    (36, "half", 1),
    (24, "half", 0),
    (18, "quarter", 1),
    (12, "quarter", 0),
    (9,  "eighth", 1),
    (6,  "eighth", 0),
    (4,  "eighth", 0),    # triplet eighth (handled with time-modification)
    (3,  "16th", 0),
    (2,  "16th", 0),      # triplet 16th fallback
    (1,  "32nd", 0),
]


def _parse_key(key_label: Optional[str]) -> Tuple[int, str]:
    if not key_label:
        return (0, "major")
    norm = key_label.strip().lower()
    if norm in KEY_SIGNATURES:
        return KEY_SIGNATURES[norm]
    # Try simple normalization (e.g., "D Dorian/Dm" -> "d minor")
    for k, v in KEY_SIGNATURES.items():
        if k in norm:
            return v
    return (0, "major")


def _key_accidental_map(fifths: int) -> Dict[str, int]:
    acc = {s: 0 for s in STEP_TO_DIATONIC}
    if fifths > 0:
        for s in SHARP_ORDER[:min(7, fifths)]:
            acc[s] = 1
    elif fifths < 0:
        for s in FLAT_ORDER[:min(7, -fifths)]:
            acc[s] = -1
    return acc


def _midi_to_pitch(midi: int, fifths: int) -> Tuple[str, int, int]:
    """Return (step, alter, octave) spelled idiomatically for the active key signature."""
    pc = int(midi) % 12
    octave = (int(midi) // 12) - 1
    use_flats = fifths < 0
    step, alter = (FLAT_SPELLING if use_flats else SHARP_SPELLING)[pc]
    return step, alter, octave


def _pitch_to_diatonic(step: str, octave: int) -> int:
    return octave * 7 + STEP_TO_DIATONIC[step]


def _classify_instrument(track: Dict[str, Any]) -> Dict[str, Any]:
    """
    Map an Angelic Concerto audio stem track to its canonical orchestral score part,
    symphonic score order, clef(s), GM MIDI program, and articulation tag.
    """
    raw = f"{track.get('filename', '')} {track.get('display_name', '')}".lower()

    articulation = "legato"
    if "staccato" in raw or "stac" in raw or "spiccato" in raw:
        articulation = "staccato"
    elif "pizzicato" in raw or "pizz" in raw:
        articulation = "pizzicato"
    elif "tremolo" in raw or "trem" in raw:
        articulation = "tremolo"
    elif "marcato" in raw or "fanfare" in raw or "power" in raw:
        articulation = "marcato"

    # Canonical symphonic score order (Woodwinds -> Brass -> Percussion -> Harp/Keys -> Choir -> Strings)
    rules = [
        (("piccolo",),                   "piccolo",    "Piccolo & Flutes",   "Picc.",  10, "treble", 1, 73, False, "Woodwinds"),
        (("flute",),                     "flute",      "Flute",              "Fl.",    11, "treble", 1, 74, False, "Woodwinds"),
        (("cor anglais", "english horn"),"cor_anglais","Cor Anglais",        "E.Hn.",  13, "treble", 1, 70, False, "Woodwinds"),
        (("oboe",),                      "oboe",       "Oboe",               "Ob.",    12, "treble", 1, 69, False, "Woodwinds"),
        (("clarinet",),                  "clarinet",   "Clarinet",           "Cl.",    14, "treble", 1, 72, False, "Woodwinds"),
        (("bassoon",),                   "bassoon",    "Bassoon",            "Bsn.",   15, "bass",   1, 71, False, "Woodwinds"),
        (("horn",),                      "horn",       "French Horns",       "Hn.",    20, "treble", 1, 61, False, "Brass"),
        (("trumpet",),                   "trumpet",    "Trumpets",           "Tpt.",   21, "treble", 1, 57, False, "Brass"),
        (("trombone",),                  "trombone",   "Trombones",          "Tbn.",   22, "bass",   1, 58, False, "Brass"),
        (("tuba",),                      "tuba",       "Tuba",               "Tba.",   23, "bass",   1, 59, False, "Brass"),
        (("timpani",),                   "timpani",    "Timpani",            "Timp.",  30, "bass",   1, 48, False, "Percussion"),
        (("conga",),                     "conga",      "Hand Congas",        "Cga.",   31, "perc",   1, 117, True, "Percussion"),
        (("gran cassa", "snare", "drum"),"drums",      "Bass Drum & Snare",  "Perc.",  32, "perc",   1, 118, True, "Percussion"),
        (("cymbal", "piatti", "tamtam"), "cymbals",    "Cymbals & Tam-Tam",  "Cymb.",  33, "perc",   1, 120, True, "Percussion"),
        (("marimba",),                   "marimba",    "Marimba",            "Mar.",   35, "treble", 1, 13, False, "Mallets & Harp"),
        (("vibraphone", "vibe"),         "vibraphone", "Vibraphone",         "Vib.",   36, "treble", 1, 12, False, "Mallets & Harp"),
        (("celesta", "celeste"),         "celesta",    "Celesta",            "Cel.",   37, "treble", 1, 9,  False, "Mallets & Harp"),
        (("harp",),                      "harp",       "Concert Harp",       "Hp.",    40, "grand",  2, 47, False, "Mallets & Harp"),
        (("piano",),                     "piano",      "Concert Grand Piano","Pno.",   41, "grand",  2, 1,  False, "Piano & Organ"),
        (("organ",),                     "organ",      "Cathedral Pipe Organ","Org.",  42, "grand",  2, 20, False, "Piano & Organ"),
        (("female", "soprano"),          "choir_f",    "Choir (Soprano/Alto)","S.A.",  50, "treble", 1, 53, False, "Choir"),
        (("male", "tenor"),              "choir_m",    "Choir (Tenor/Bass)", "T.B.",   51, "bass",   1, 53, False, "Choir"),
        (("choir", "chorus"),            "choir_f",    "Opera Choir",        "Ch.",    52, "treble", 1, 53, False, "Choir"),
        (("concertmaster", "violin solo", "solo violin"), "solo_vln", "Solo Violin", "S.Vln.", 60, "treble", 1, 41, False, "Strings"),
        (("violins2", "violins ii", "2nd violin"),        "vln2",     "Violins II",  "Vln. II",62, "treble", 1, 49, False, "Strings"),
        (("violins1", "violins i", "1st violin"),         "vln1",     "Violins I",   "Vln. I", 61, "treble", 1, 49, False, "Strings"),
        (("viola",),                                      "viola",    "Violas",      "Vla.",   63, "alto",   1, 49, False, "Strings"),
        (("solo cello", "principal solo cello"),          "solo_cel", "Solo Cello",  "S.Vc.",  64, "bass",   1, 43, False, "Strings"),
        (("cello", "celli"),                              "cello",    "Cellos",      "Vc.",    65, "bass",   1, 49, False, "Strings"),
        (("contrabass", "basses"),                        "bass",     "Contrabasses","Cb.",    66, "bass",   1, 49, False, "Strings"),
        (("pizzicato", "tremolo"),                        "vln1",     "Violins I",   "Vln. I", 61, "treble", 1, 49, False, "Strings"),
    ]
    for kws, group_id, name, abbr, order, clef, staves, gm, is_perc, condensed_group in rules:
        if any(kw in raw for kw in kws):
            return {
                "group_id": group_id,
                "name": name,
                "abbr": abbr,
                "order": order,
                "clef": clef,
                "staves": staves,
                "gm_program": gm,
                "is_perc": is_perc,
                "articulation": articulation,
                "condensed_group": condensed_group,
                "role": track.get("role", "ensemble"),
            }
    return {
        "group_id": track.get("filename", "inst").replace(".wav", ""),
        "name": track.get("display_name", "Ensemble"),
        "abbr": "Ens.",
        "order": 70,
        "clef": "treble",
        "staves": 1,
        "gm_program": 49,
        "is_perc": False,
        "articulation": articulation,
        "condensed_group": "Strings",
        "role": track.get("role", "ensemble"),
    }


MAX_TOTAL_BARS = 2048
VALID_SHEET_LAYOUTS = {"full", "condensed", "piano"}


def _build_bar_timeline(spec: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], int]:
    """Build exact per-bar metadata (start_sec, end_sec, bpm, key, fifths, mode, segment_name)."""
    segments = spec.get("segments") or []
    sr = int(spec.get("sample_rate", 48000))
    if not (8000 <= sr <= 384000):
        raise ValueError(f"Invalid sample_rate in score: {sr}")
    total_sec = float(spec.get("total_seconds", spec.get("total_samples", sr * 4) / float(sr)))
    if not math.isfinite(total_sec) or total_sec < 0.0:
        raise ValueError(f"Invalid total_seconds in score: {total_sec}")

    if not segments:
        num_bars = max(1, int(round(total_sec / 2.0)))
        segments = [{
            "name": spec.get("title", "Movement I"),
            "start_bar": 0, "num_bars": num_bars,
            "bpm": 120.0, "key": "C major",
            "start_sec": 0.0, "end_sec": total_sec,
        }]

    # Map key_changes by timestamp
    key_changes = sorted(spec.get("key_changes") or [], key=lambda k: float(k.get("sec", 0.0)))

    def key_at(sec: float, fallback: Optional[str]) -> str:
        cur = fallback or "C major"
        for kc in key_changes:
            if float(kc.get("sec", 0.0)) <= sec + 0.05:
                cur = kc.get("key", cur)
        return cur

    bars: List[Dict[str, Any]] = []
    for seg_idx, seg in enumerate(segments):
        nb = int(seg["num_bars"])
        if nb < 0 or (len(bars) + nb) > MAX_TOTAL_BARS:
            raise ValueError(f"Total bar count exceeds maximum allowed ({MAX_TOTAL_BARS}).")
        bpm = float(seg["bpm"])
        if not math.isfinite(bpm) or not (10.0 <= bpm <= 400.0):
            raise ValueError(f"Invalid segment BPM in score: {bpm} (expected [10, 400]).")
        bar_sec = 240.0 / bpm
        s0 = float(seg["start_sec"])
        seg_key = seg.get("key")
        for i in range(nb):
            t0 = s0 + i * bar_sec
            t1 = t0 + bar_sec
            kl = key_at(t0, seg_key)
            fifths, mode = _parse_key(kl)
            bars.append({
                "index": len(bars),
                "number": len(bars) + 1,
                "start_sec": t0,
                "end_sec": t1,
                "bpm": bpm,
                "key_label": kl,
                "fifths": fifths,
                "mode": mode,
                "seg_idx": seg_idx,
                "seg_start": (i == 0),
                "seg_name": seg.get("name", f"Movement {seg_idx + 1}"),
            })
    return bars, len(bars)


def _sec_to_global_div(sec: float, bars: List[Dict[str, Any]]) -> int:
    """Invert a physical timestamp (seconds) cleanly onto the quantized musical division grid."""
    if not bars or sec <= 0.0:
        return 0
    if sec >= bars[-1]["end_sec"]:
        return len(bars) * MEASURE_DIVS
    # Binary search active bar
    lo, hi = 0, len(bars) - 1
    while lo < hi:
        mid = (lo + hi) // 2
        if sec < bars[mid]["end_sec"]:
            hi = mid
        else:
            lo = mid + 1
    b = bars[lo]
    bar_sec = max(1e-6, b["end_sec"] - b["start_sec"])
    frac = max(0.0, min(1.0, (sec - b["start_sec"]) / bar_sec))
    raw_div = frac * MEASURE_DIVS
    # Snap cleanly to 16th-note grid (multiples of 3) unless unmistakably triplet (4, 8, 16, 20, ...)
    snap16 = int(round(raw_div / 3.0)) * 3
    snap_trip = int(round(raw_div / 4.0)) * 4
    chosen = snap_trip if (abs(raw_div - snap_trip) + 0.35 < abs(raw_div - snap16)) else snap16
    return lo * MEASURE_DIVS + chosen


def _split_duration_divs(dur: int, offset_in_measure: int) -> List[int]:
    """
    Split an arbitrary positive division duration into clean standard notation chunks
    that respect metric beat boundaries cleanly.
    """
    chunks: List[int] = []
    rem = int(dur)
    pos = int(offset_in_measure)
    while rem > 0:
        # Prefer standard duration <= rem, avoiding awkward cross-half-bar syncopation
        best = 1
        for cand, _, _ in STANDARD_DURATIONS:
            if cand <= rem:
                # Keep notes starting on off-16ths short to realign to beat grid
                if (pos % 6 == 3) and cand > 3 and rem > 3:
                    continue
                if (pos % 12 == 6) and cand > 12 and (pos % 24 == 18):
                    continue
                if (pos < 24 < pos + cand) and cand not in (24, 36, 48):
                    continue
                best = cand
                break
        chunks.append(best)
        rem -= best
        pos += best
    return chunks


def _div_to_note_type(dur: int) -> Tuple[str, int, bool]:
    """Return (xml_type, dots, is_triplet) for a standard chunk division."""
    for d, ntype, dots in STANDARD_DURATIONS:
        if d == dur:
            return ntype, dots, (dur in (2, 4))
    return "16th", 0, False


def _vel_to_dynamic(vel: int) -> str:
    if vel < 42:
        return "pp"
    if vel < 60:
        return "p"
    if vel < 76:
        return "mp"
    if vel < 92:
        return "mf"
    if vel < 108:
        return "f"
    if vel < 121:
        return "ff"
    return "fff"


def _prepare_parts(
    spec: Dict[str, Any],
    layout: str = "full",
    consolidate_articulations: bool = True,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Convert raw sample-indexed `score.json` tracks into clean quantized musical parts
    organized by layout (`full`, `condensed`, or `piano`).
    """
    sr = float(spec.get("sample_rate", 48000))
    if not math.isfinite(sr) or not (8000.0 <= sr <= 384000.0):
        raise ValueError(f"Invalid sample_rate in score: {sr}")
    raw_tracks = spec.get("tracks", [])
    if not isinstance(raw_tracks, list) or len(raw_tracks) > MAX_SCORE_TRACKS:
        raise ValueError(f"Invalid tracks list in score (max {MAX_SCORE_TRACKS}).")
    bars, total_bars = _build_bar_timeline(spec)
    total_divs = total_bars * MEASURE_DIVS

    grouped: Dict[str, Dict[str, Any]] = {}

    for t_idx, track in enumerate(raw_tracks):
        notes = track.get("notes") or []
        if not notes:
            continue
        info = _classify_instrument(track)

        if layout == "piano":
            key = "piano_reduction"
            part_meta = {
                "id": "P1", "name": "Grand Piano", "abbr": "Pno.",
                "order": 1, "clef": "grand", "staves": 2, "gm_program": 1, "is_perc": False,
            }
            if info["is_perc"]:
                continue  # Skip unpitched drums/cymbals/congas in playable piano reduction
        elif layout == "condensed":
            cg = info["condensed_group"]
            cond_map = {
                "Woodwinds":      ("C_WW",  "Woodwinds",       "W.W.", 10, "treble", 1, 74, False),
                "Brass":          ("C_BR",  "Brass",           "Br.",  20, "treble", 1, 61, False),
                "Mallets & Harp": ("C_MH",  "Harp & Mallets",  "Hp.",  30, "grand",  2, 47, False),
                "Piano & Organ":  ("C_PO",  "Grand Piano",     "Pno.", 35, "grand",  2, 1,  False),
                "Choir":          ("C_CH",  "Opera Choir",     "Ch.",  40, "grand",  2, 53, False),
                "Strings":        ("C_ST",  "Strings",         "Str.", 50, "grand",  2, 49, False),
                "Percussion":     ("C_PC",  "Timpani & Perc.", "Perc.",60, "bass",   1, 48, False),
            }
            cid, cname, cabbr, corder, cclef, cstaves, cgm, cperc = cond_map.get(
                cg, ("C_EN", "Ensemble", "Ens.", 70, "treble", 1, 49, False)
            )
            if info["is_perc"]:
                continue  # Keep pitched Timpani in Percussion condensed staff, skip unpitched noise
            key = cid
            part_meta = {
                "id": cid, "name": cname, "abbr": cabbr, "order": corder,
                "clef": cclef, "staves": cstaves, "gm_program": cgm, "is_perc": cperc,
            }
        else:
            if consolidate_articulations:
                key = info["group_id"]
                part_meta = {
                    "id": key, "name": info["name"], "abbr": info["abbr"], "order": info["order"],
                    "clef": info["clef"], "staves": info["staves"],
                    "gm_program": info["gm_program"], "is_perc": info["is_perc"],
                }
            else:
                key = f"T{t_idx + 1:02d}"
                part_meta = {
                    "id": key, "name": track.get("display_name", info["name"]), "abbr": info["abbr"],
                    "order": t_idx, "clef": info["clef"], "staves": info["staves"],
                    "gm_program": info["gm_program"], "is_perc": info["is_perc"],
                }

        if key not in grouped:
            grouped[key] = dict(part_meta)
            grouped[key]["events"] = []

        ev_list = grouped[key]["events"]
        art = info["articulation"]
        role = info["role"]
        # Priority weighting for thinning crowded chords in piano reduction
        prio = {"solo": 4, "lead": 3, "counter": 2, "bass": 2, "rhythm": 1, "pad": 0}.get(role, 1)

        for n in notes:
            s0, s1, pitch, vel = int(n[0]), int(n[1]), int(n[2]), int(n[3])
            d0 = _sec_to_global_div(s0 / sr, bars)
            d1 = _sec_to_global_div(s1 / sr, bars)
            if layout == "piano":
                # Keep playable piano reduction on clean eighth-note grid so dense orchestral passages stay legible
                d0 = int(round(d0 / 6.0)) * 6
                d1 = int(round(d1 / 6.0)) * 6
            if d0 >= total_divs:
                continue
            min_step = 6 if layout == "piano" else 3
            d1 = min(total_divs, max(d0 + min_step, d1))
            if art == "staccato":
                d1 = min(d1, d0 + 6)
            ev_list.append({
                "start": d0,
                "dur": d1 - d0,
                "pitch": pitch,
                "vel": vel,
                "art": art,
                "prio": prio,
            })

    parts = sorted(grouped.values(), key=lambda p: (p["order"], p["name"]))
    for idx, p in enumerate(parts):
        p["id"] = f"P{idx + 1}"
        # Deduplicate simultaneous identical pitches & thin dense piano reductions cleanly
        by_onset: Dict[int, Dict[int, Dict[str, Any]]] = {}
        for ev in p["events"]:
            slot = by_onset.setdefault(ev["start"], {})
            prev = slot.get(ev["pitch"])
            if prev is None or (ev["prio"], ev["vel"], ev["dur"]) > (prev["prio"], prev["vel"], prev["dur"]):
                slot[ev["pitch"]] = ev
        cleaned: List[Dict[str, Any]] = []
        max_poly = 5 if layout == "piano" else (6 if p["staves"] == 2 else 4)
        for onset in sorted(by_onset.keys()):
            evs = list(by_onset[onset].values())
            if len(evs) > max_poly:
                # Keep lowest bass note + highest lead notes + highest-priority inner tones
                evs_pitch = sorted(evs, key=lambda e: e["pitch"])
                keep = [evs_pitch[0], evs_pitch[-1]]
                middle = sorted(evs_pitch[1:-1], key=lambda e: (-e["prio"], -e["vel"], -e["pitch"]))
                keep.extend(middle[:max_poly - 2])
                evs = keep
            evs.sort(key=lambda e: e["pitch"])
            cleaned.extend(evs)
        p["events"] = cleaned

    return bars, parts


def _build_voice_measures(
    events: List[Dict[str, Any]],
    num_bars: int,
) -> List[List[Dict[str, Any]]]:
    """
    Build strictly measure-balanced monophonic/chordal voice timelines (`sum(dur) == MEASURE_DIVS`
    for every measure) with proper barline ties and rest filling.
    """
    # Group simultaneous onsets into chords and clip overlaps against the next chord onset
    by_onset: Dict[int, List[Dict[str, Any]]] = {}
    for ev in events:
        by_onset.setdefault(ev["start"], []).append(ev)

    onsets = sorted(by_onset.keys())
    # Expand chords across barlines with tie metadata
    per_bar: List[List[Dict[str, Any]]] = [[] for _ in range(num_bars)]

    for i, onset in enumerate(onsets):
        chord_evs = sorted(by_onset[onset], key=lambda e: e["pitch"])
        next_onset = onsets[i + 1] if i + 1 < len(onsets) else (num_bars * MEASURE_DIVS)
        # Representative chord duration capped cleanly at next onset so voice remains monophonic-chordal
        raw_dur = max(e["dur"] for e in chord_evs)
        dur = min(raw_dur, max(3, next_onset - onset))
        if onset >= num_bars * MEASURE_DIVS:
            continue
        dur = min(dur, num_bars * MEASURE_DIVS - onset)

        cur_pos = onset
        rem = dur
        first_piece = True
        while rem > 0 and cur_pos < num_bars * MEASURE_DIVS:
            bar_i = cur_pos // MEASURE_DIVS
            bar_off = cur_pos % MEASURE_DIVS
            space = MEASURE_DIVS - bar_off
            piece = min(rem, space)
            chunks = _split_duration_divs(piece, bar_off)
            sub_off = bar_off
            for ci, ch in enumerate(chunks):
                is_first_overall = first_piece and (ci == 0)
                is_last_overall = (rem - ch <= 0) and (ci == len(chunks) - 1)
                per_bar[bar_i].append({
                    "offset": sub_off,
                    "dur": ch,
                    "pitches": [e["pitch"] for e in chord_evs],
                    "vel": max(e["vel"] for e in chord_evs),
                    "art": chord_evs[-1]["art"] if is_first_overall else "legato",
                    "tie_start": not is_last_overall,
                    "tie_stop": not is_first_overall,
                })
                sub_off += ch
            rem -= piece
            cur_pos += piece
            first_piece = False

    # Fill all gaps with clean metric rests so every measure sums strictly to MEASURE_DIVS
    filled: List[List[Dict[str, Any]]] = []
    for bar_i in range(num_bars):
        items = sorted(per_bar[bar_i], key=lambda x: x["offset"])
        out: List[Dict[str, Any]] = []
        cursor = 0
        for item in items:
            if item["offset"] > cursor:
                gap = item["offset"] - cursor
                for rc in _split_duration_divs(gap, cursor):
                    out.append({"offset": cursor, "dur": rc, "rest": True})
                    cursor += rc
            elif item["offset"] < cursor:
                # Defensive overlap guard
                trim = cursor - item["offset"]
                if item["dur"] <= trim:
                    continue
                item = dict(item)
                item["offset"] = cursor
                item["dur"] -= trim
            out.append(item)
            cursor += item["dur"]
        if cursor < MEASURE_DIVS:
            gap = MEASURE_DIVS - cursor
            for rc in _split_duration_divs(gap, cursor):
                out.append({"offset": cursor, "dur": rc, "rest": True})
                cursor += rc
        filled.append(out)
    return filled


def _indent_xml(elem: ET.Element, level: int = 0) -> None:
    i = "\n" + level * "  "
    if len(elem):
        if not elem.text or not elem.text.strip():
            elem.text = i + "  "
        if not elem.tail or not elem.tail.strip():
            elem.tail = i
        for child in elem:
            _indent_xml(child, level + 1)
        if not elem[-1].tail or not elem[-1].tail.strip():
            elem[-1].tail = i
    else:
        if level and (not elem.tail or not elem.tail.strip()):
            elem.tail = i


def _append_xml_items(
    measure_el: ET.Element,
    items: List[Dict[str, Any]],
    staff_num: int,
    voice_num: int,
    fifths: int,
    is_perc: bool,
    last_dyn: Optional[str],
    emit_dynamics: bool,
) -> Optional[str]:
    key_acc = _key_accidental_map(fifths)
    cur_acc: Dict[Tuple[str, int], int] = {}
    emitted_dyn_in_measure = False

    for item in items:
        dur = int(item["dur"])
        ntype, dots, is_trip = _div_to_note_type(dur)

        if item.get("rest"):
            n_el = ET.SubElement(measure_el, "note")
            r_el = ET.SubElement(n_el, "rest")
            if dur == MEASURE_DIVS:
                r_el.set("measure", "yes")
            ET.SubElement(n_el, "duration").text = str(dur)
            ET.SubElement(n_el, "voice").text = str(voice_num)
            ET.SubElement(n_el, "type").text = ntype
            for _ in range(dots):
                ET.SubElement(n_el, "dot")
            if staff_num > 0:
                ET.SubElement(n_el, "staff").text = str(staff_num)
            continue

        # Emit at most one clean phrase-level dynamic marking per measure when dynamic tier shifts
        if emit_dynamics and not emitted_dyn_in_measure and not item.get("tie_stop"):
            dyn = _vel_to_dynamic(int(item.get("vel", 80)))
            if dyn != last_dyn:
                dir_el = ET.SubElement(measure_el, "direction", {"placement": "below"})
                dt_el = ET.SubElement(dir_el, "direction-type")
                dyns_el = ET.SubElement(dt_el, "dynamics")
                ET.SubElement(dyns_el, dyn)
                if staff_num > 0:
                    ET.SubElement(dir_el, "staff").text = str(staff_num)
                last_dyn = dyn
                emitted_dyn_in_measure = True

        pitches = item["pitches"]
        for pi, midi in enumerate(pitches):
            n_el = ET.SubElement(measure_el, "note")
            if pi > 0:
                ET.SubElement(n_el, "chord")

            if is_perc:
                up = ET.SubElement(n_el, "unpitched")
                # Place unpitched percussion clearly on staff lines
                d_step, d_oct = [("F", 4), ("C", 5), ("E", 5), ("A", 4)][int(midi) % 4]
                ET.SubElement(up, "display-step").text = d_step
                ET.SubElement(up, "display-octave").text = str(d_oct)
            else:
                step, alter, octave = _midi_to_pitch(midi, fifths)
                p_el = ET.SubElement(n_el, "pitch")
                ET.SubElement(p_el, "step").text = step
                if alter != 0:
                    ET.SubElement(p_el, "alter").text = str(alter)
                ET.SubElement(p_el, "octave").text = str(octave)

            ET.SubElement(n_el, "duration").text = str(dur)
            if item.get("tie_stop"):
                ET.SubElement(n_el, "tie", {"type": "stop"})
            if item.get("tie_start"):
                ET.SubElement(n_el, "tie", {"type": "start"})
            ET.SubElement(n_el, "voice").text = str(voice_num)
            ET.SubElement(n_el, "type").text = ntype
            for _ in range(dots):
                ET.SubElement(n_el, "dot")

            if not is_perc:
                step, alter, octave = _midi_to_pitch(midi, fifths)
                expected = cur_acc.get((step, octave), key_acc[step])
                if alter != expected and not item.get("tie_stop"):
                    acc_name = {1: "sharp", -1: "flat", 0: "natural"}.get(alter, "natural")
                    ET.SubElement(n_el, "accidental").text = acc_name
                    cur_acc[(step, octave)] = alter

            if is_trip:
                tm = ET.SubElement(n_el, "time-modification")
                ET.SubElement(tm, "actual-notes").text = "3"
                ET.SubElement(tm, "normal-notes").text = "2"

            if staff_num > 0:
                ET.SubElement(n_el, "staff").text = str(staff_num)

            # Notations (ties + articulations/tremolo)
            has_notations = (
                item.get("tie_start")
                or item.get("tie_stop")
                or (pi == 0 and item.get("art") in ("staccato", "marcato", "tremolo"))
            )
            if has_notations:
                not_el = ET.SubElement(n_el, "notations")
                if item.get("tie_stop"):
                    ET.SubElement(not_el, "tied", {"type": "stop"})
                if item.get("tie_start"):
                    ET.SubElement(not_el, "tied", {"type": "start"})
                if pi == 0 and item.get("art") == "staccato":
                    art_el = ET.SubElement(not_el, "articulations")
                    ET.SubElement(art_el, "staccato")
                elif pi == 0 and item.get("art") == "marcato":
                    art_el = ET.SubElement(not_el, "articulations")
                    ET.SubElement(art_el, "strong-accent")
                elif pi == 0 and item.get("art") == "tremolo":
                    orn_el = ET.SubElement(not_el, "ornaments")
                    ET.SubElement(orn_el, "tremolo", {"type": "single"}).text = "3"
    return last_dyn


def export_musicxml(
    score_json_path: str,
    out_path: str,
    layout: str = "full",
    consolidate_articulations: bool = True,
) -> Dict[str, Any]:
    """
    Export a compiled `score.json` to MusicXML 4.0 (`.musicxml`) or compressed `.mxl`.

    Returns a summary dict with `path`, `layout`, `parts`, `measures`, and `note_events`.
    """
    if layout not in VALID_SHEET_LAYOUTS:
        raise ValueError(f"Invalid sheet music layout '{layout}'; expected one of {sorted(VALID_SHEET_LAYOUTS)}.")

    spec = load_json_bounded(score_json_path)
    if not isinstance(spec, dict):
        raise ValueError(f"Score JSON must be an object: {score_json_path}")

    bars, parts = _prepare_parts(spec, layout=layout, consolidate_articulations=consolidate_articulations)
    num_bars = len(bars)

    root = ET.Element("score-partwise", {"version": "4.0"})
    work = ET.SubElement(root, "work")
    title = _clean_xml_text(spec.get("title", "Angelic Concerto Symphony"), "Angelic Concerto Symphony")
    ET.SubElement(work, "work-title").text = title

    ident = ET.SubElement(root, "identification")
    meta = spec.get("metadata") or {}
    ET.SubElement(ident, "creator", {"type": "composer"}).text = _clean_xml_text(meta.get("artist", "Angelic Concerto"), "Angelic Concerto")
    enc = ET.SubElement(ident, "encoding")
    ET.SubElement(enc, "software").text = "Angelic Concerto Sheet Music Engine"

    part_list = ET.SubElement(root, "part-list")
    for p in parts:
        sp = ET.SubElement(part_list, "score-part", {"id": p["id"]})
        p_name_clean = _clean_xml_text(p["name"], "Part")
        ET.SubElement(sp, "part-name").text = p_name_clean
        ET.SubElement(sp, "part-abbreviation").text = _clean_xml_text(p["abbr"], "Pt.")
        si = ET.SubElement(sp, "score-instrument", {"id": f"{p['id']}-I1"})
        ET.SubElement(si, "instrument-name").text = p_name_clean
        mi = ET.SubElement(sp, "midi-instrument", {"id": f"{p['id']}-I1"})
        ET.SubElement(mi, "midi-channel").text = "10" if p["is_perc"] else "1"
        ET.SubElement(mi, "midi-program").text = str(p["gm_program"])

    total_events = 0
    for p_idx, p in enumerate(parts):
        part_el = ET.SubElement(root, "part", {"id": p["id"]})
        is_grand = (p["staves"] == 2)
        total_events += len(p["events"])

        if is_grand:
            rh_events = [e for e in p["events"] if e["pitch"] >= 60]
            lh_events = [e for e in p["events"] if e["pitch"] < 60]
            rh_bars = _build_voice_measures(rh_events, num_bars)
            lh_bars = _build_voice_measures(lh_events, num_bars)
        else:
            single_bars = _build_voice_measures(p["events"], num_bars)

        prev_fifths: Optional[int] = None
        prev_mode: Optional[str] = None
        prev_bpm: Optional[float] = None
        last_dyn: Optional[str] = None

        for bi, b in enumerate(bars):
            m_el = ET.SubElement(part_el, "measure", {"number": str(b["number"])})

            need_attrs = (bi == 0) or (b["fifths"] != prev_fifths) or (b["mode"] != prev_mode)
            if need_attrs:
                attrs = ET.SubElement(m_el, "attributes")
                if bi == 0:
                    ET.SubElement(attrs, "divisions").text = str(DIVISIONS)
                key_el = ET.SubElement(attrs, "key")
                ET.SubElement(key_el, "fifths").text = str(b["fifths"])
                ET.SubElement(key_el, "mode").text = b["mode"]
                if bi == 0:
                    time_el = ET.SubElement(attrs, "time")
                    ET.SubElement(time_el, "beats").text = "4"
                    ET.SubElement(time_el, "beat-type").text = "4"
                    if is_grand:
                        ET.SubElement(attrs, "staves").text = "2"
                        c1 = ET.SubElement(attrs, "clef", {"number": "1"})
                        ET.SubElement(c1, "sign").text = "G"
                        ET.SubElement(c1, "line").text = "2"
                        c2 = ET.SubElement(attrs, "clef", {"number": "2"})
                        ET.SubElement(c2, "sign").text = "F"
                        ET.SubElement(c2, "line").text = "4"
                    else:
                        clef_el = ET.SubElement(attrs, "clef")
                        c_kind = p["clef"]
                        if c_kind == "bass":
                            ET.SubElement(clef_el, "sign").text = "F"
                            ET.SubElement(clef_el, "line").text = "4"
                        elif c_kind == "alto":
                            ET.SubElement(clef_el, "sign").text = "C"
                            ET.SubElement(clef_el, "line").text = "3"
                        elif c_kind == "perc":
                            ET.SubElement(clef_el, "sign").text = "percussion"
                            ET.SubElement(clef_el, "line").text = "2"
                        else:
                            ET.SubElement(clef_el, "sign").text = "G"
                            ET.SubElement(clef_el, "line").text = "2"
                prev_fifths, prev_mode = b["fifths"], b["mode"]

            # Rehearsal / movement label + metronome mark on top part at movement starts or tempo changes
            if p_idx == 0 and (b["seg_start"] or prev_bpm != b["bpm"]):
                dir_el = ET.SubElement(m_el, "direction", {"placement": "above"})
                if b["seg_start"]:
                    dt_w = ET.SubElement(dir_el, "direction-type")
                    ET.SubElement(dt_w, "words", {"font-weight": "bold"}).text = _clean_xml_text(b["seg_name"], "Movement")
                if prev_bpm != b["bpm"]:
                    dt_m = ET.SubElement(dir_el, "direction-type")
                    met = ET.SubElement(dt_m, "metronome")
                    ET.SubElement(met, "beat-unit").text = "quarter"
                    ET.SubElement(met, "per-minute").text = str(int(round(b["bpm"])))
                    ET.SubElement(dir_el, "sound", {"tempo": f"{b['bpm']:.1f}"})
                    prev_bpm = b["bpm"]

            if is_grand:
                last_dyn = _append_xml_items(
                    m_el, rh_bars[bi], staff_num=1, voice_num=1,
                    fifths=b["fifths"], is_perc=False, last_dyn=last_dyn, emit_dynamics=True,
                )
                bk = ET.SubElement(m_el, "backup")
                ET.SubElement(bk, "duration").text = str(MEASURE_DIVS)
                _append_xml_items(
                    m_el, lh_bars[bi], staff_num=2, voice_num=2,
                    fifths=b["fifths"], is_perc=False, last_dyn=last_dyn, emit_dynamics=False,
                )
            else:
                last_dyn = _append_xml_items(
                    m_el, single_bars[bi], staff_num=0, voice_num=1,
                    fifths=b["fifths"], is_perc=p["is_perc"], last_dyn=last_dyn, emit_dynamics=True,
                )

            # Double barline at movement boundary, final barline at end
            if bi == num_bars - 1:
                bl = ET.SubElement(m_el, "barline", {"location": "right"})
                ET.SubElement(bl, "bar-style").text = "light-heavy"
            elif bi + 1 < num_bars and bars[bi + 1]["seg_start"]:
                bl = ET.SubElement(m_el, "barline", {"location": "right"})
                ET.SubElement(bl, "bar-style").text = "light-light"

    _indent_xml(root)
    xml_body = ET.tostring(root, encoding="unicode")
    xml_text = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<!DOCTYPE score-partwise PUBLIC "-//Recordare//DTD MusicXML 4.0 Partwise//EN" '
        '"http://www.musicxml.org/dtds/partwise.dtd">\n'
        + xml_body + "\n"
    )

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    if out_path.lower().endswith(".mxl"):
        inner_stem = sanitize_filename_prefix(os.path.splitext(os.path.basename(out_path))[0], fallback="score")
        inner_name = f"{inner_stem}.musicxml"
        c_root = ET.Element("container")
        c_rfs = ET.SubElement(c_root, "rootfiles")
        ET.SubElement(
            c_rfs,
            "rootfile",
            {
                "full-path": inner_name,
                "media-type": "application/vnd.recordare.musicxml+xml",
            },
        )
        container = ET.tostring(c_root, encoding="utf-8", xml_declaration=True) + b"\n"
        with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("META-INF/container.xml", container)
            zf.writestr(inner_name, xml_text.encode("utf-8"))
    else:
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(xml_text)

    return {
        "path": os.path.abspath(out_path),
        "layout": layout,
        "parts": len(parts),
        "part_names": [p["name"] for p in parts],
        "measures": num_bars,
        "note_events": total_events,
    }


def _vlq(val: int) -> bytes:
    """Encode a non-negative integer as a MIDI Variable-Length Quantity."""
    val = max(0, int(val))
    out = [val & 0x7F]
    val >>= 7
    while val > 0:
        out.append((val & 0x7F) | 0x80)
        val >>= 7
    out.reverse()
    return bytes(out)


def _midi_chunk(tag: bytes, payload: bytes) -> bytes:
    return tag + struct.pack(">I", len(payload)) + payload


def export_midi(score_json_path: str, out_path: str, consolidate_articulations: bool = True) -> Dict[str, Any]:
    """Export a compiled `score.json` to a Standard MIDI File (SMF Format 1, 480 TPQ)."""
    spec = load_json_bounded(score_json_path)
    if not isinstance(spec, dict):
        raise ValueError(f"Score JSON must be an object: {score_json_path}")

    tpq = 480
    ticks_per_div = tpq // DIVISIONS  # 40 ticks per division
    bars, parts = _prepare_parts(spec, layout="full", consolidate_articulations=consolidate_articulations)

    # Track 0: Tempo map, time signature, key signatures, and movement markers
    meta_events: List[Tuple[int, bytes]] = [
        (0, b"\xFF\x58\x04\x04\x02\x18\x08"),  # 4/4 time
    ]
    title_b = spec.get("title", "Angelic Concerto").encode("utf-8", errors="ignore")[:120]
    meta_events.append((0, b"\xFF\x03" + _vlq(len(title_b)) + title_b))

    prev_bpm: Optional[float] = None
    prev_key: Optional[Tuple[int, str]] = None
    for b in bars:
        tick = b["index"] * MEASURE_DIVS * ticks_per_div
        if prev_bpm != b["bpm"]:
            us_per_qn = max(1, min(0xFFFFFF, int(round(60_000_000.0 / b["bpm"]))))
            meta_events.append((tick, b"\xFF\x51\x03" + us_per_qn.to_bytes(3, "big")))
            prev_bpm = b["bpm"]
        if prev_key != (b["fifths"], b["mode"]):
            sf_byte = b["fifths"] & 0xFF
            mi_byte = 1 if b["mode"] == "minor" else 0
            meta_events.append((tick, bytes([0xFF, 0x59, 0x02, sf_byte, mi_byte])))
            prev_key = (b["fifths"], b["mode"])
        if b["seg_start"]:
            mb = b["seg_name"].encode("utf-8", errors="ignore")[:120]
            meta_events.append((tick, b"\xFF\x06" + _vlq(len(mb)) + mb))

    def encode_track(events: List[Tuple[int, bytes]]) -> bytes:
        events.sort(key=lambda x: x[0])
        buf = bytearray()
        prev_t = 0
        for t, msg in events:
            buf.extend(_vlq(max(0, t - prev_t)))
            buf.extend(msg)
            prev_t = max(prev_t, t)
        buf.extend(b"\x00\xFF\x2F\x00")
        return _midi_chunk(b"MTrk", bytes(buf))

    tracks_bytes = [encode_track(meta_events)]
    melodic_channels = [c for c in range(16) if c != 9]

    melodic_idx = 0
    for p in parts:
        if p["is_perc"]:
            ch = 9
            port = 0
        else:
            port = melodic_idx // len(melodic_channels)
            ch = melodic_channels[melodic_idx % len(melodic_channels)]
            melodic_idx += 1
        t_evs: List[Tuple[int, bytes]] = []
        nb = p["name"].encode("utf-8", errors="ignore")[:80]
        t_evs.append((0, b"\xFF\x03" + _vlq(len(nb)) + nb))
        if not p["is_perc"]:
            t_evs.append((0, bytes([0xFF, 0x21, 0x01, port & 0x7F])))
            prog = max(0, min(127, int(p["gm_program"]) - 1))
            t_evs.append((0, bytes([0xC0 | ch, prog])))
        for ev in p["events"]:
            t0 = int(ev["start"]) * ticks_per_div
            t1 = max(t0 + 20, (int(ev["start"]) + int(ev["dur"])) * ticks_per_div - 4)
            pitch = max(0, min(127, int(ev["pitch"])))
            vel = max(1, min(127, int(ev["vel"])))
            t_evs.append((t0, bytes([0x90 | ch, pitch, vel])))
            t_evs.append((t1, bytes([0x80 | ch, pitch, 0])))
        tracks_bytes.append(encode_track(t_evs))

    header = _midi_chunk(b"MThd", struct.pack(">HHH", 1, len(tracks_bytes), tpq))
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "wb") as f:
        f.write(header)
        for tb in tracks_bytes:
            f.write(tb)

    return {
        "path": os.path.abspath(out_path),
        "tracks": len(parts),
        "measures": len(bars),
    }


def _draw_clef_label(ax, x: float, y_bottom: float, step_h: float, clef: str) -> None:
    """Draw a crisp classical clef emblem on a 5-line staff."""
    y_mid = y_bottom + 4.0 * step_h
    if clef == "bass":
        # Stylized F-clef dot + curve + two dots straddling line 4
        y_f = y_bottom + 6.0 * step_h
        ax.plot([x - 0.14], [y_f], "o", color="#181818", markersize=4.5, zorder=5)
        t = [i / 24.0 for i in range(25)]
        cx = [x - 0.14 + 0.34 * math.sin(v * math.pi * 0.92) for v in t]
        cy = [y_f + 1.9 * step_h * math.sin(v * math.pi * 0.55) - 5.2 * step_h * (v ** 1.7) for v in t]
        ax.plot(cx, cy, color="#181818", linewidth=1.7, solid_capstyle="round", zorder=5)
        ax.plot([x + 0.30, x + 0.30], [y_f + 0.9 * step_h, y_f - 0.9 * step_h],
                "o", color="#181818", markersize=2.2, zorder=5)
    elif clef == "alto":
        # C-clef twin vertical bars + center pointer
        ax.plot([x - 0.12, x - 0.12], [y_bottom, y_bottom + 8.0 * step_h], color="#181818", linewidth=2.2, zorder=5)
        ax.plot([x + 0.02, x + 0.02], [y_bottom, y_bottom + 8.0 * step_h], color="#181818", linewidth=1.0, zorder=5)
        ax.plot([x + 0.05, x + 0.28, x + 0.05], [y_mid + 3.5 * step_h, y_mid + 1.5 * step_h, y_mid],
                color="#181818", linewidth=1.4, zorder=5)
        ax.plot([x + 0.05, x + 0.28, x + 0.05], [y_mid - 3.5 * step_h, y_mid - 1.5 * step_h, y_mid],
                color="#181818", linewidth=1.4, zorder=5)
    else:
        # Stylized G-clef spiral around G4 line (line 2)
        y_g = y_bottom + 2.0 * step_h
        ax.plot([x + 0.02, x - 0.04], [y_bottom + 10.2 * step_h, y_bottom - 2.3 * step_h],
                color="#181818", linewidth=1.3, zorder=5)
        t = [i / 28.0 for i in range(29)]
        gx = [x + 0.22 * math.sin(v * 2.0 * math.pi) * (0.45 + 0.55 * v) for v in t]
        gy = [y_g + 2.2 * step_h * math.cos(v * 2.0 * math.pi) * (0.4 + 0.6 * v) for v in t]
        ax.plot(gx, gy, color="#181818", linewidth=1.35, zorder=5)
        ax.plot([x - 0.04], [y_bottom - 2.3 * step_h], "o", color="#181818", markersize=2.6, zorder=5)


def _draw_key_sig(ax, x_start: float, y_bottom: float, step_h: float, clef: str, fifths: int) -> float:
    """Draw sharp/flat key signature accidentals on the staff and return right-edge x."""
    if fifths == 0:
        return x_start
    # Diatonic offsets from bottom staff line (0 = line 1, 8 = line 5)
    if clef == "bass":
        sharp_pos = [6, 3, 7, 4, 1, 5, 2]
        flat_pos = [2, 5, 1, 4, 0, 3, -1]
    elif clef == "alto":
        sharp_pos = [7, 4, 8, 5, 2, 6, 3]
        flat_pos = [3, 6, 2, 5, 1, 4, 0]
    else:
        sharp_pos = [8, 5, 9, 6, 3, 7, 4]
        flat_pos = [4, 7, 3, 6, 2, 5, 1]

    sym = "\u266f" if fifths > 0 else "\u266d"
    positions = sharp_pos[:min(7, fifths)] if fifths > 0 else flat_pos[:min(7, -fifths)]
    x = x_start
    for p in positions:
        y = y_bottom + p * step_h
        ax.text(x, y, sym, fontsize=8.4, fontweight="bold", ha="center", va="center",
                color="#181818", family="DejaVu Serif", zorder=6)
        x += 0.21
    return x + 0.08


def _staff_diatonic_ref(clef: str) -> int:
    """Diatonic index of the bottom line (line 1) of a 5-line staff."""
    if clef == "bass":
        return _pitch_to_diatonic("G", 2)  # G2 = 18
    if clef == "alto":
        return _pitch_to_diatonic("F", 3)  # F3 = 24
    return _pitch_to_diatonic("E", 4)      # E4 = 30


def _draw_engraved_staff_notes(
    ax,
    items: List[Dict[str, Any]],
    x0: float,
    measure_w: float,
    y_bottom: float,
    step_h: float,
    clef: str,
    fifths: int,
    show_dynamics: bool,
    last_dyn: Optional[str],
) -> Optional[str]:
    from matplotlib.patches import Ellipse

    ref_diat = _staff_diatonic_ref(clef)
    key_acc = _key_accidental_map(fifths)
    cur_acc: Dict[Tuple[str, int], int] = {}
    pad_l = measure_w * 0.07
    usable_w = measure_w * 0.87
    emitted_dyn_in_measure = False

    for item in items:
        dur = int(item["dur"])
        x = x0 + pad_l + (float(item["offset"]) / float(MEASURE_DIVS)) * usable_w
        ntype, dots, _ = _div_to_note_type(dur)

        if item.get("rest"):
            if dur >= 48:
                ax.plot([x + usable_w * 0.35 - 0.14, x + usable_w * 0.35 + 0.14],
                        [y_bottom + 5.6 * step_h, y_bottom + 5.6 * step_h],
                        color="#222222", linewidth=3.2, solid_capstyle="butt", zorder=5)
            elif dur >= 24:
                ax.plot([x - 0.12, x + 0.12],
                        [y_bottom + 4.4 * step_h, y_bottom + 4.4 * step_h],
                        color="#222222", linewidth=3.2, solid_capstyle="butt", zorder=5)
            elif dur >= 12:
                # Crisp quarter rest zigzag
                ax.plot(
                    [x - 0.05, x + 0.07, x - 0.06, x + 0.06],
                    [y_bottom + 6.2 * step_h, y_bottom + 4.8 * step_h, y_bottom + 3.4 * step_h, y_bottom + 2.0 * step_h],
                    color="#303030", linewidth=1.35, zorder=5,
                )
            else:
                ax.plot([x + 0.05, x - 0.06], [y_bottom + 5.2 * step_h, y_bottom + 2.4 * step_h],
                        color="#383838", linewidth=1.1, zorder=5)
                ax.plot([x - 0.03], [y_bottom + 5.0 * step_h], "o", color="#383838", markersize=2.1, zorder=5)
            continue

        if show_dynamics and not emitted_dyn_in_measure and not item.get("tie_stop"):
            dyn = _vel_to_dynamic(int(item.get("vel", 80)))
            if dyn != last_dyn:
                ax.text(x, y_bottom - 3.0 * step_h, dyn, fontsize=6.8, fontweight="bold",
                        style="italic", ha="center", va="top", color="#1C1C1C", family="DejaVu Serif", zorder=6)
                last_dyn = dyn
                emitted_dyn_in_measure = True

        pitches = item["pitches"]
        pos_list = []
        for midi in pitches:
            step, alter, octave = _midi_to_pitch(midi, fifths)
            diat_off = _pitch_to_diatonic(step, octave) - ref_diat
            diat_off = max(-7, min(15, diat_off))  # Keep visual ledger lines readable
            pos_list.append((diat_off, step, alter, octave))

        avg_off = sum(p[0] for p in pos_list) / float(len(pos_list))
        stem_up = avg_off < 4.0
        is_hollow = ntype in ("whole", "half")
        has_stem = ntype != "whole"

        # Noteheads + ledger lines + accidentals
        head_w = min(0.24, usable_w * 0.075)
        head_h = step_h * 1.72
        for diat_off, step, alter, octave in pos_list:
            ny = y_bottom + diat_off * step_h
            # Ledger lines below or above staff
            if diat_off <= -2:
                for lpos in range(-2, diat_off - 1, -2):
                    ly = y_bottom + lpos * step_h
                    ax.plot([x - head_w * 0.9, x + head_w * 0.9], [ly, ly], color="#333333", linewidth=0.7, zorder=4)
            elif diat_off >= 10:
                for lpos in range(10, diat_off + 1, 2):
                    ly = y_bottom + lpos * step_h
                    ax.plot([x - head_w * 0.9, x + head_w * 0.9], [ly, ly], color="#333333", linewidth=0.7, zorder=4)

            ell = Ellipse(
                (x, ny), width=head_w, height=head_h, angle=20.0,
                facecolor="#FFFFFF" if is_hollow else "#151515",
                edgecolor="#151515", linewidth=1.05 if is_hollow else 0.7, zorder=6,
            )
            ax.add_patch(ell)

            # Dotted note
            if dots > 0:
                dot_y = ny + (0.4 * step_h if diat_off % 2 == 0 else 0.0)
                ax.plot([x + head_w * 0.85], [dot_y], "o", color="#151515", markersize=1.6, zorder=7)

            # Measure-scoped accidental with authentic Unicode musical glyphs
            expected = cur_acc.get((step, octave), key_acc[step])
            if alter != expected and not item.get("tie_stop"):
                acc_sym = {1: "\u266f", -1: "\u266d", 0: "\u266e"}.get(alter, "")
                if acc_sym:
                    ax.text(x - head_w * 1.15, ny, acc_sym, fontsize=7.4, fontweight="bold",
                            ha="center", va="center", color="#151515", family="DejaVu Serif", zorder=7)
                    cur_acc[(step, octave)] = alter

        # Stem + flags + articulation
        min_y = y_bottom + min(p[0] for p in pos_list) * step_h
        max_y = y_bottom + max(p[0] for p in pos_list) * step_h
        if has_stem:
            sx = x + (head_w * 0.44 if stem_up else -head_w * 0.44)
            s_y0 = min_y if stem_up else max_y
            s_y1 = (max_y + 5.8 * step_h) if stem_up else (min_y - 5.8 * step_h)
            ax.plot([sx, sx], [s_y0, s_y1], color="#151515", linewidth=0.85, zorder=5)
            # Flags for 8th / 16th / 32nd
            n_flags = {"eighth": 1, "16th": 2, "32nd": 3}.get(ntype, 0)
            for fi in range(n_flags):
                fy = s_y1 - fi * 1.45 * step_h if stem_up else s_y1 + fi * 1.45 * step_h
                fy_end = fy - 2.3 * step_h if stem_up else fy + 2.3 * step_h
                ax.plot([sx, sx + 0.16], [fy, fy_end], color="#151515", linewidth=1.15, zorder=6)

        if item.get("art") == "staccato":
            sy = (min_y - 1.7 * step_h) if stem_up else (max_y + 1.7 * step_h)
            ax.plot([x], [sy], "o", color="#151515", markersize=1.8, zorder=7)
        elif item.get("art") == "tremolo" and has_stem:
            mid_s = 0.5 * (s_y0 + s_y1)
            for ti in (-1, 0, 1):
                ty = mid_s + ti * 0.9 * step_h
                ax.plot([sx - 0.10, sx + 0.10], [ty - 0.35 * step_h, ty + 0.35 * step_h],
                        color="#151515", linewidth=0.95, zorder=6)

        # Tie arc to next chunk
        if item.get("tie_start"):
            tx1 = min(x0 + measure_w, x + (float(dur) / float(MEASURE_DIVS)) * usable_w)
            ty = (min_y - 1.1 * step_h) if stem_up else (max_y + 1.1 * step_h)
            dir_s = -1.0 if stem_up else 1.0
            ts = [k / 10.0 for k in range(11)]
            ax.plot(
                [x + 0.08 + (tx1 - x - 0.08) * v for v in ts],
                [ty + dir_s * 0.85 * step_h * math.sin(v * math.pi) for v in ts],
                color="#181818", linewidth=0.85, zorder=6,
            )

    return last_dyn


def export_sheet_pdf(
    score_json_path: str,
    out_path: str,
    layout: str = "condensed",
    max_measures: Optional[int] = None,
    preview_png: Optional[str] = None,
    page_size: Optional[Union[str, Sequence[float]]] = None,
    page_width: Optional[float] = None,
    page_height: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Engrave a multi-page printable vector PDF sheet music score directly from `score.json`
    using Matplotlib's vector PDF backend (zero external engraving dependencies).

    Supports custom page sizes via `page_size` (preset name like `'a4'`, `'a4-landscape'`,
    `'tabloid'`, `'concert'`, `'conductor'`, `'ipad'`, or custom string like `'11x17'`,
    `'210x297mm'`) or explicit `page_width` / `page_height` in inches.
    """
    from .qc import _ensure_secure_mplconfigdir
    _ensure_secure_mplconfigdir()
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages

    if layout not in VALID_SHEET_LAYOUTS:
        raise ValueError(f"Invalid sheet music layout '{layout}'; expected one of {sorted(VALID_SHEET_LAYOUTS)}.")

    spec = load_json_bounded(score_json_path)
    if not isinstance(spec, dict):
        raise ValueError(f"Score JSON must be an object: {score_json_path}")

    bars, parts = _prepare_parts(spec, layout=layout, consolidate_articulations=True)
    if max_measures is not None:
        bars = bars[:max(1, int(max_measures))]
    num_bars = len(bars)

    # Pre-build per-staff measures for all parts
    staves_spec: List[Dict[str, Any]] = []
    for p in parts:
        if p["staves"] == 2:
            rh = _build_voice_measures([e for e in p["events"] if e["pitch"] >= 60], num_bars)
            lh = _build_voice_measures([e for e in p["events"] if e["pitch"] < 60], num_bars)
            staves_spec.append({"name": p["name"], "abbr": p["abbr"], "clef": "treble", "bars": rh, "grand_top": True, "grand_bot": False})
            staves_spec.append({"name": "", "abbr": "", "clef": "bass", "bars": lh, "grand_top": False, "grand_bot": True})
        else:
            sb = _build_voice_measures(p["events"], num_bars)
            staves_spec.append({"name": p["name"], "abbr": p["abbr"], "clef": p["clef"], "bars": sb, "grand_top": False, "grand_bot": False})

    n_staves = len(staves_spec)
    figsize = parse_pdf_page_size(
        page_size=page_size,
        page_width=page_width,
        page_height=page_height,
        layout=layout,
    )
    if layout == "piano":
        bars_per_sys = 4 if figsize[0] < 13.0 else 6
        sys_per_page = 4 if figsize[1] >= 10.0 else 3
    elif layout == "condensed":
        bars_per_sys = 4 if figsize[0] < 14.0 else 6
        sys_per_page = 1 if (n_staves > 7 and figsize[1] < 13.0) else 2
    else:
        bars_per_sys = 4 if figsize[0] < 14.0 else 6
        sys_per_page = 1

    # Chunk measures into systems (cleanly breaking at movement boundaries when reasonable)
    systems: List[Tuple[int, int]] = []
    cur = 0
    while cur < num_bars:
        end = min(num_bars, cur + bars_per_sys)
        for k in range(cur + 1, end):
            if bars[k]["seg_start"]:
                end = k
                break
        systems.append((cur, end))
        cur = end

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    title = spec.get("title", "Angelic Concerto Symphony")
    meta = spec.get("metadata") or {}
    subtitle = f"{layout.title()} Score  |  {meta.get('artist', 'Angelic Concerto')}"

    last_dyns: List[Optional[str]] = [None] * n_staves
    page_count = 0

    with PdfPages(out_path) as pdf:
        for p_start in range(0, len(systems), sys_per_page):
            page_systems = systems[p_start:p_start + sys_per_page]
            page_count += 1
            fig = plt.figure(figsize=figsize, facecolor="#FFFDF8")
            ax = fig.add_axes([0.04, 0.04, 0.92, 0.92])
            ax.set_facecolor("#FFFDF8")
            ax.set_xlim(0.0, 20.0)
            ax.set_ylim(0.0, 26.0)
            ax.axis("off")

            top_y = 25.4
            if page_count == 1:
                ax.text(10.0, 25.35, title, fontsize=14.5, fontweight="bold",
                        ha="center", va="top", color="#111111", family="serif")
                ax.text(10.0, 24.55, subtitle, fontsize=9.0, style="italic",
                        ha="center", va="top", color="#444444", family="serif")
                top_y = 23.4
            else:
                ax.text(0.4, 25.55, title, fontsize=8.0, style="italic", ha="left", va="top", color="#555555", family="serif")
                ax.text(19.6, 25.55, f"Page {page_count}", fontsize=8.5, ha="right", va="top", color="#444444", family="serif")
                top_y = 24.4

            avail_h = top_y - 0.8
            sys_h = avail_h / float(max(1, len(page_systems)))

            for si, (b0, b1) in enumerate(page_systems):
                sys_top = top_y - si * sys_h
                sys_bot = sys_top - sys_h + 0.55
                usable_sys_h = max(2.5, sys_top - sys_bot - 0.65)
                # Compute vertical pitch per staff
                staff_pitch = usable_sys_h / float(max(1, n_staves))
                step_h = min(0.11, staff_pitch * 0.078)
                staff_h = 8.0 * step_h

                # System movement header / tempo marking cleanly separated above measure numbers
                first_bar = bars[b0]
                has_mvt_hdr = first_bar["seg_start"] or (page_count == 1 and si == 0)
                if has_mvt_hdr:
                    ax.text(
                        2.30, sys_top + 0.08,
                        f"{first_bar['seg_name']}   (Quarter = {int(round(first_bar['bpm']))} BPM, {first_bar['key_label']})",
                        fontsize=8.6, fontweight="bold", ha="left", va="top", color="#181818", family="DejaVu Serif",
                    )

                x_left = 2.30
                x_right = 19.65
                # Reserve clef + key sig + time sig header
                hdr_w = 1.15 + 0.21 * abs(first_bar["fifths"]) + (0.45 if b0 == 0 else 0.0)
                x_music0 = x_left + hdr_w
                n_bars_here = b1 - b0
                bar_w = (x_right - x_music0) / float(max(1, n_bars_here))

                # Measure numbers cleanly below movement header and above top staff
                for mb in range(n_bars_here):
                    mnum = bars[b0 + mb]["number"]
                    if has_mvt_hdr and mb == 0:
                        continue
                    mx = x_music0 + mb * bar_w
                    ax.text(mx + 0.06, sys_top - 0.56, str(mnum),
                            fontsize=6.8, ha="left", va="bottom", color="#555555", family="DejaVu Serif")

                staff_bottoms: List[float] = []
                for sti, st in enumerate(staves_spec):
                    y_bot = (sys_top - 0.92) - sti * staff_pitch - staff_h
                    # Tighten grand-staff pair spacing slightly without ever overlapping the next staff
                    if st["grand_bot"] and staff_bottoms:
                        gap_g = min(staff_pitch * 0.90, staff_h + max(0.42, staff_pitch * 0.36))
                        y_bot = staff_bottoms[-1] - gap_g
                    staff_bottoms.append(y_bot)

                    # 5 crisp staff lines
                    for ln in range(5):
                        ly = y_bot + ln * 2.0 * step_h
                        ax.plot([x_left, x_right], [ly, ly], color="#303030", linewidth=0.55, zorder=2)

                    # Instrument label on left margin
                    lbl = st["name"] if (page_count == 1 and si == 0) else st["abbr"]
                    if lbl:
                        ly_lbl = y_bot + 4.0 * step_h
                        if st["grand_top"]:
                            ly_lbl = y_bot - 0.32
                        ax.text(x_left - 0.20, ly_lbl, lbl[:18], fontsize=7.2, fontweight="bold",
                                ha="right", va="center", color="#1A1A1A", family="DejaVu Serif")

                    # Clef, Key Signature, and Time Signature
                    _draw_clef_label(ax, x_left + 0.36, y_bot, step_h, st["clef"])
                    x_after_key = _draw_key_sig(ax, x_left + 0.82, y_bot, step_h, st["clef"], first_bar["fifths"])
                    if b0 == 0:
                        ax.text(x_after_key + 0.16, y_bot + 6.0 * step_h, "4", fontsize=8.5, fontweight="bold",
                                ha="center", va="center", color="#181818", family="serif")
                        ax.text(x_after_key + 0.16, y_bot + 2.0 * step_h, "4", fontsize=8.5, fontweight="bold",
                                ha="center", va="center", color="#181818", family="serif")

                    # Draw notes in each measure
                    for mb in range(n_bars_here):
                        bar_idx = b0 + mb
                        mx0 = x_music0 + mb * bar_w
                        b_info = bars[bar_idx]
                        last_dyns[sti] = _draw_engraved_staff_notes(
                            ax,
                            st["bars"][bar_idx],
                            mx0, bar_w, y_bot, step_h, st["clef"], b_info["fifths"],
                            show_dynamics=(not st["grand_bot"]),
                            last_dyn=last_dyns[sti],
                        )

                # System left bracket & vertical barlines spanning staves
                if staff_bottoms:
                    sys_y_top = staff_bottoms[0] + staff_h
                    sys_y_bot = staff_bottoms[-1]
                    ax.plot([x_left, x_left], [sys_y_bot, sys_y_top], color="#181818", linewidth=1.4, zorder=4)
                    for mb in range(1, n_bars_here + 1):
                        bx = x_music0 + mb * bar_w
                        is_end_piece = (b0 + mb == num_bars)
                        is_end_seg = (b0 + mb < num_bars) and bars[b0 + mb]["seg_start"]
                        if is_end_piece:
                            ax.plot([bx - 0.10, bx - 0.10], [sys_y_bot, sys_y_top], color="#181818", linewidth=0.8, zorder=4)
                            ax.plot([bx, bx], [sys_y_bot, sys_y_top], color="#181818", linewidth=2.2, zorder=4)
                        elif is_end_seg:
                            ax.plot([bx - 0.08, bx - 0.08], [sys_y_bot, sys_y_top], color="#181818", linewidth=0.8, zorder=4)
                            ax.plot([bx, bx], [sys_y_bot, sys_y_top], color="#181818", linewidth=0.8, zorder=4)
                        else:
                            ax.plot([bx, bx], [sys_y_bot, sys_y_top], color="#282828", linewidth=0.75, zorder=4)

                    # Grand staff left braces
                    for sti, st in enumerate(staves_spec):
                        if st["grand_top"] and sti + 1 < len(staff_bottoms):
                            gy1 = staff_bottoms[sti] + staff_h
                            gy0 = staff_bottoms[sti + 1]
                            ax.plot([x_left - 0.08, x_left - 0.08], [gy0, gy1], color="#181818", linewidth=2.0, zorder=4)

            pdf.savefig(fig, dpi=180)
            if preview_png and page_count == 1:
                os.makedirs(os.path.dirname(os.path.abspath(preview_png)), exist_ok=True)
                fig.savefig(preview_png, dpi=160, facecolor="#FFFDF8")
            plt.close(fig)

    return {
        "path": os.path.abspath(out_path),
        "layout": layout,
        "page_size_inches": [round(figsize[0], 2), round(figsize[1], 2)],
        "staves": n_staves,
        "measures": num_bars,
        "pages": page_count,
        "preview_png": os.path.abspath(preview_png) if preview_png else None,
    }


def export_sheet_music(
    score_json_path: str,
    out_dir: str,
    prefix: Optional[str] = None,
    formats: Sequence[str] = ("musicxml", "mxl", "pdf", "mid"),
    layout: str = "full",
    pdf_layout: str = "condensed",
    preview_png: bool = False,
    page_size: Optional[Union[str, Sequence[float]]] = None,
    page_width: Optional[float] = None,
    page_height: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Unified high-level sheet music exporter producing MusicXML, compressed `.mxl`,
    printable engraved `.pdf` (with optional custom page dimensions), and multi-track `.mid`.
    """
    if layout not in VALID_SHEET_LAYOUTS:
        raise ValueError(f"Invalid sheet music layout '{layout}'; expected one of {sorted(VALID_SHEET_LAYOUTS)}.")
    if pdf_layout not in VALID_SHEET_LAYOUTS:
        raise ValueError(f"Invalid PDF layout '{pdf_layout}'; expected one of {sorted(VALID_SHEET_LAYOUTS)}.")

    spec = load_json_bounded(score_json_path)
    if not isinstance(spec, dict):
        raise ValueError(f"Score JSON must be an object: {score_json_path}")

    os.makedirs(out_dir, exist_ok=True)
    if not prefix:
        raw_t = spec.get("title", "angelic_concerto_score")
        prefix = sanitize_filename_prefix(raw_t, fallback="angelic_concerto_score")
    else:
        prefix = sanitize_filename_prefix(prefix, fallback="angelic_concerto_score")

    fmt_set = {fmt.lower().lstrip(".") for fmt in formats}
    outputs: Dict[str, Any] = {}

    if "musicxml" in fmt_set or "xml" in fmt_set:
        p = safe_child_path(out_dir, f"{prefix}_{layout}.musicxml", allow_abs_within_base=False)
        outputs["musicxml"] = export_musicxml(score_json_path, p, layout=layout)
    if "mxl" in fmt_set:
        p = safe_child_path(out_dir, f"{prefix}_{layout}.mxl", allow_abs_within_base=False)
        outputs["mxl"] = export_musicxml(score_json_path, p, layout=layout)
    if "pdf" in fmt_set:
        p = safe_child_path(out_dir, f"{prefix}_{pdf_layout}.pdf", allow_abs_within_base=False)
        png = (
            safe_child_path(out_dir, f"{prefix}_{pdf_layout}_page1.png", allow_abs_within_base=False)
            if preview_png
            else None
        )
        outputs["pdf"] = export_sheet_pdf(
            score_json_path,
            p,
            layout=pdf_layout,
            preview_png=png,
            page_size=page_size,
            page_width=page_width,
            page_height=page_height,
        )
    if "mid" in fmt_set or "midi" in fmt_set:
        p = safe_child_path(out_dir, f"{prefix}.mid", allow_abs_within_base=False)
        outputs["mid"] = export_midi(score_json_path, p)

    print(f"Exported sheet music ({', '.join(sorted(outputs.keys()))}) -> {out_dir}")
    return {"out_dir": os.path.abspath(out_dir), "prefix": prefix, "outputs": outputs}
