"""
Configurable N-Size Symphony Orchestra Engine for Angelic Concerto.

Supports any orchestra size from `MIN_SYMPHONY_SIZE = 16` (complete 4-family Chamber Symphony)
to `MAX_SYMPHONY_SIZE = 200` (Monumental 200-Piece Grand Symphony + Double Opera Choir),
with named presets:
  - `small`   = 35 musicians  (Modern Chamber / Classical Symphony)
  - `medium`  = 65 musicians  (Studio / Film-Scoring Symphony)
  - `large`   = 100 musicians (Full Modern Concert Philharmonic)
  - `x-large` = 200 musicians (Grand 200-Piece Symphony + Double Choir)
"""

import copy
import math
import re
from typing import Any, Dict, List, Optional, Tuple, Union

MIN_SYMPHONY_SIZE = 16
MAX_SYMPHONY_SIZE = 200
DEFAULT_SYMPHONY_SIZE = 200

SYMPHONY_SIZE_PRESETS: Dict[str, int] = {
    "small": 35,
    "medium": 65,
    "large": 100,
    "x-large": 200,
}

_SIZE_ALIASES: Dict[str, str] = {
    "s": "small",
    "sm": "small",
    "chamber": "small",
    "m": "medium",
    "med": "medium",
    "studio": "medium",
    "l": "large",
    "lg": "large",
    "philharmonic": "large",
    "xl": "x-large",
    "xlarge": "x-large",
    "extra-large": "x-large",
    "extralarge": "x-large",
    "grand": "x-large",
}

_SECTION_KEYS: Tuple[str, ...] = (
    "violins1",
    "violins2",
    "violas",
    "cellos",
    "basses",
    "woodwinds",
    "horns",
    "trumpets",
    "low_brass",
    "percussion",
    "keys_harp",
    "choir_organ",
)

# Canonical orchestral section distributions at anchor sizes (every anchor sums strictly to N):
#   16  -> complete 4-family chamber symphony minimum
#   35  -> small modern chamber symphony
#   65  -> medium film/studio scoring symphony
#   100 -> large modern concert philharmonic
#   200 -> x-large monumental grand symphony + chorus
_ANCHOR_ROSTERS: List[Tuple[int, Dict[str, int]]] = [
    (16, {
        "violins1": 2, "violins2": 2, "violas": 1, "cellos": 1, "basses": 1,
        "woodwinds": 4, "horns": 2, "trumpets": 1, "low_brass": 0,
        "percussion": 1, "keys_harp": 1, "choir_organ": 0,
    }),
    (35, {
        "violins1": 6, "violins2": 5, "violas": 4, "cellos": 4, "basses": 2,
        "woodwinds": 6, "horns": 2, "trumpets": 2, "low_brass": 1,
        "percussion": 1, "keys_harp": 2, "choir_organ": 0,
    }),
    (65, {
        "violins1": 12, "violins2": 10, "violas": 6, "cellos": 6, "basses": 4,
        "woodwinds": 8, "horns": 4, "trumpets": 3, "low_brass": 3,
        "percussion": 3, "keys_harp": 3, "choir_organ": 3,
    }),
    (100, {
        "violins1": 16, "violins2": 14, "violas": 12, "cellos": 10, "basses": 8,
        "woodwinds": 12, "horns": 6, "trumpets": 4, "low_brass": 5,
        "percussion": 5, "keys_harp": 4, "choir_organ": 4,
    }),
    (200, {
        "violins1": 32, "violins2": 28, "violas": 24, "cellos": 20, "basses": 16,
        "woodwinds": 12, "horns": 8, "trumpets": 6, "low_brass": 8,
        "percussion": 6, "keys_harp": 4, "choir_organ": 36,
    }),
]


def _tier_for_count(n: int) -> str:
    if n <= 49:
        return "small"
    if n <= 82:
        return "medium"
    if n <= 149:
        return "large"
    return "x-large"


def parse_symphony_size(value: Optional[Union[int, str]] = None) -> Tuple[int, str]:
    """
    Parse an orchestra size preset (`small`=35, `medium`=65, `large`=100, `x-large`=200),
    alias (`chamber`, `studio`, `philharmonic`, `xl`, `grand`), or integer `N` in `[16, 200]`.

    Returns `(musicians, tier_name)`. Raises `ValueError` for invalid or out-of-range values.
    """
    if value is None:
        return DEFAULT_SYMPHONY_SIZE, "x-large"

    if isinstance(value, bool):
        raise ValueError("symphony_size cannot be a boolean.")

    if isinstance(value, (int, float)):
        if isinstance(value, float) and not math.isfinite(value):
            raise ValueError(f"symphony_size must be finite (got {value}).")
        n = int(round(value))
        if abs(float(value) - float(n)) > 1e-6:
            raise ValueError(f"symphony_size must be a whole number of musicians (got {value}).")
        if not (MIN_SYMPHONY_SIZE <= n <= MAX_SYMPHONY_SIZE):
            raise ValueError(
                f"symphony_size={n} out of range [{MIN_SYMPHONY_SIZE}, {MAX_SYMPHONY_SIZE}] "
                f"(presets: small=35, medium=65, large=100, x-large=200)."
            )
        exact_preset = next((k for k, v in SYMPHONY_SIZE_PRESETS.items() if v == n), None)
        return n, (exact_preset or _tier_for_count(n))

    if isinstance(value, str):
        raw = value.strip().lower()
        key = raw.replace("_", "-").replace(" ", "-")
        if key in SYMPHONY_SIZE_PRESETS:
            return SYMPHONY_SIZE_PRESETS[key], key
        if key in _SIZE_ALIASES:
            canon = _SIZE_ALIASES[key]
            return SYMPHONY_SIZE_PRESETS[canon], canon
        # Accept strings like "100", "large=100", "75-piece", "120p", "48 musicians"
        m = re.match(r"^(?:[a-z_-]{1,32}\s*=\s*)?(\d{1,6})[\s-]*(?:p|pc|piece|pieces|person|musicians?|players?)?$", raw)
        if m:
            return parse_symphony_size(int(m.group(1)))
        raise ValueError(
            f"Invalid symphony_size '{value}'. Use small (35), medium (65), large (100), "
            f"x-large (200), or an integer between {MIN_SYMPHONY_SIZE} and {MAX_SYMPHONY_SIZE}."
        )

    raise ValueError(f"Unsupported symphony_size type: {type(value).__name__}")


def _interpolate_roster(n: int) -> Dict[str, int]:
    """Piecewise-linear Hamilton-apportioned roster summing strictly to `n` for all n in [16, 200]."""
    for anchor_n, roster in _ANCHOR_ROSTERS:
        if n == anchor_n:
            return dict(roster)

    lo_n, lo_r = _ANCHOR_ROSTERS[0]
    hi_n, hi_r = _ANCHOR_ROSTERS[-1]
    for i in range(len(_ANCHOR_ROSTERS) - 1):
        a_n, a_r = _ANCHOR_ROSTERS[i]
        b_n, b_r = _ANCHOR_ROSTERS[i + 1]
        if a_n <= n <= b_n:
            lo_n, lo_r = a_n, a_r
            hi_n, hi_r = b_n, b_r
            break

    frac = float(n - lo_n) / float(max(1, hi_n - lo_n))
    exact = {k: lo_r[k] + frac * (hi_r[k] - lo_r[k]) for k in _SECTION_KEYS}
    floors = {k: int(exact[k]) for k in _SECTION_KEYS}
    rem = n - sum(floors.values())
    if rem > 0:
        ranked = sorted(
            _SECTION_KEYS,
            key=lambda k: (exact[k] - floors[k], hi_r[k] - lo_r[k]),
            reverse=True,
        )
        for k in ranked[:rem]:
            floors[k] += 1
    return floors


def build_symphony_profile(symphony_size: Optional[Union[int, str]] = None) -> Dict[str, Any]:
    """
    Build a complete acoustic and orchestration scaling profile for an `N`-musician symphony
    (`16 <= N <= 200`), including exact section counts, multi-desk counts, stage spread,
    intonation/timing ensemble factors, and hall reverberation scale.
    """
    n, tier = parse_symphony_size(symphony_size)
    sections = _interpolate_roster(n)

    # Smooth normalized scale factor: 0.0 at N=16, 1.0 at N=200
    t = float(n - MIN_SYMPHONY_SIZE) / float(MAX_SYMPHONY_SIZE - MIN_SYMPHONY_SIZE)

    # Multi-desk counts scale authentically with physical player count
    desks_high_strings = 1 if n <= 40 else (2 if n <= 120 else 3)
    desks_low_strings = 1 if n <= 44 else (2 if n <= 130 else 3)
    desks_basses = 1 if n <= 48 else 2
    desks_ensemble = 1 if n <= 48 else 2

    pan_spread_scale = round(0.55 + 0.45 * (t ** 0.72), 3)
    detune_scale = round(0.45 + 0.55 * (t ** 0.75), 3)
    timing_scale = round(0.60 + 0.40 * (t ** 0.75), 3)
    hall_wet_scale = round(0.68 + 0.32 * (t ** 0.70), 3)

    return {
        "musicians": n,
        "tier": tier,
        "min_musicians": MIN_SYMPHONY_SIZE,
        "max_musicians": MAX_SYMPHONY_SIZE,
        "sections": sections,
        "string_players": (
            sections["violins1"] + sections["violins2"] + sections["violas"]
            + sections["cellos"] + sections["basses"]
        ),
        "desks": {
            "high_strings": desks_high_strings,
            "low_strings": desks_low_strings,
            "basses": desks_basses,
            "ensemble": desks_ensemble,
            "solo": 1,
        },
        "scales": {
            "pan_spread": pan_spread_scale,
            "detune": detune_scale,
            "timing": timing_scale,
            "hall_wet": hall_wet_scale,
        },
        "include_low_brass": sections["low_brass"] > 0,
        "include_choir_organ": sections["choir_organ"] > 0,
        "include_extra_percussion": sections["percussion"] >= 2,
        "include_harp_mallets": sections["keys_harp"] >= 2,
    }


def _rewrite_display_name(display_name: str, filename: str, sections: Dict[str, int]) -> str:
    """Update player-count parentheticals like `(32p)` or `(40v)` to match the scaled roster."""
    low = f"{filename} {display_name}".lower()
    mapping = [
        ("violins2", f"({sections['violins2']}p)"),
        ("violins ii", f"({sections['violins2']}p)"),
        ("violins1", f"({sections['violins1']}p)"),
        ("violins i", f"({sections['violins1']}p)"),
        ("viola", f"({sections['violas']}p)"),
        ("cello", f"({sections['cellos']}p)"),
        ("basses", f"({sections['basses']}p)"),
        ("contrabass", f"({sections['basses']}p)"),
        ("horn", f"({sections['horns']}p)"),
        ("trumpet", f"({sections['trumpets']}p)"),
        ("male_opera_choir", f"({max(1, sections['choir_organ'] // 2)}v)"),
        ("female_opera_choir", f"({max(1, sections['choir_organ'] - sections['choir_organ'] // 2)}v)"),
        ("male choir", f"({max(1, sections['choir_organ'] // 2)}v)"),
        ("female choir", f"({max(1, sections['choir_organ'] - sections['choir_organ'] // 2)}v)"),
    ]
    if "solo" in low or "concertmaster" in low or "principal" in low:
        return display_name
    for token, repl in mapping:
        if token in low:
            return re.sub(r"\(\d+[pv]\)", repl, display_name)
    return display_name


def _is_solo_track(t: Dict[str, Any]) -> bool:
    role = str(t.get("role", "")).lower()
    if role == "solo":
        return True
    low = f"{t.get('filename', '')} {t.get('display_name', '')}".lower()
    return any(tok in low for tok in (
        "solo", "concertmaster", "principal", "piano", "celesta", "marimba",
        "vibraphone", "timpani", "cymbal", "tamtam", "organ", "cor_anglais", "cor anglais",
    ))


def _is_high_or_low_string_section(t: Dict[str, Any]) -> Optional[str]:
    low = f"{t.get('filename', '')} {t.get('display_name', '')}".lower()
    if "solo" in low or "concertmaster" in low or "principal" in low:
        return None
    if any(tok in low for tok in ("violins1", "violins2", "violins i", "violins ii")):
        return "high_strings"
    if any(tok in low for tok in ("viola", "cello")):
        return "low_strings"
    if any(tok in low for tok in ("basses", "contrabass")):
        return "basses"
    return None


def scale_score_for_symphony_size(
    score_payload: Dict[str, Any],
    symphony_size: Optional[Union[int, str]] = None,
    trim_optional_tracks: bool = True,
) -> Dict[str, Any]:
    """
    Return a scaled copy of any compiled `score.json` payload adapted to an `N`-musician
    symphony (`16 <= N <= 200`), adjusting multi-desk counts, ensemble spread/detune/timing,
    concert-hall wetness, section labels, and chamber-sized track pruning.
    """
    profile = build_symphony_profile(symphony_size)
    out = copy.deepcopy(score_payload)
    out["symphony_size"] = profile

    scales = profile["scales"]
    desks_cfg = profile["desks"]
    sections = profile["sections"]

    scaled_tracks: List[Dict[str, Any]] = []
    for t in out.get("tracks", []):
        low = f"{t.get('filename', '')} {t.get('display_name', '')}".lower()
        bus_low = str(t.get("bus", "")).lower()

        if trim_optional_tracks:
            if not profile["include_choir_organ"] and (
                "choir" in low or "chorus" in low or "organ" in low or "organ choir" in bus_low
            ):
                continue
            if not profile["include_low_brass"] and (
                "trombone" in low or "tuba" in low or "low_brass" in low
            ):
                continue
            if not profile["include_extra_percussion"] and (
                "gran_cassa" in low or "snare" in low or "cymbal" in low or "tamtam" in low or "conga" in low
            ):
                continue
            if not profile["include_harp_mallets"] and (
                "harp" in low or "marimba" in low or "vibraphone" in low or "celesta" in low
            ):
                continue

        t_new = dict(t)
        is_solo = _is_solo_track(t_new)
        str_kind = _is_high_or_low_string_section(t_new)
        orig_desks = int(t_new.get("desks", 1))

        if is_solo or orig_desks <= 1:
            t_new["desks"] = 1
        elif str_kind:
            t_new["desks"] = min(orig_desks, desks_cfg[str_kind])
        else:
            t_new["desks"] = min(orig_desks, desks_cfg["ensemble"])

        if not is_solo:
            if "pan_spread" in t_new:
                t_new["pan_spread"] = round(float(t_new["pan_spread"]) * scales["pan_spread"], 4)
            if "detune_cents" in t_new:
                t_new["detune_cents"] = round(float(t_new["detune_cents"]) * scales["detune"], 3)
            if "timing_ms" in t_new:
                t_new["timing_ms"] = round(float(t_new["timing_ms"]) * scales["timing"], 3)

        orig_wet = t_new.get("hall_wet_scale")
        base_wet = float(orig_wet) if orig_wet is not None else 1.0
        t_new["hall_wet_scale"] = round(base_wet * scales["hall_wet"], 3)

        if "display_name" in t_new:
            t_new["display_name"] = _rewrite_display_name(
                str(t_new["display_name"]), str(t_new.get("filename", "")), sections,
            )
        scaled_tracks.append(t_new)

    # Safety fallback: never return zero tracks
    out["tracks"] = scaled_tracks if scaled_tracks else out.get("tracks", [])
    return out
