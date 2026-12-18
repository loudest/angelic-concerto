"""Reusable symphonic composition framework: ConductorMap, OrchTrack, and 200-Piece Roster."""

import bisect
import itertools
import json
import math
import os
import random
from typing import Any, Dict, List, Optional, Sequence, Tuple

VALID_ROLES = ("solo", "lead", "counter", "rhythm", "pad", "bass", "percussion", "ensemble")


# Modal JRPG / Symphonic Harmonic Palette (Base D minor / D Major; seamlessly transposable)
# Each entry: (bass_root_midi, orch_voicing_5, harp_mana_arp_8)
SYMPHONIC_CHORDS = {
    "i":      (38, [50, 53, 57, 62, 65], [50, 57, 62, 64, 65, 69, 65, 62]),  # Dm(add9)
    "IV_dor": (31, [43, 50, 55, 59, 62], [43, 50, 55, 59, 62, 67, 62, 59]),  # G Maj (Dorian bright IV)
    "bVI":    (34, [46, 53, 58, 62, 65], [46, 53, 58, 60, 62, 65, 62, 58]),  # Bb(add9)
    "bVII":   (36, [48, 55, 60, 64, 67], [48, 55, 60, 62, 64, 67, 64, 60]),  # C(add9)
    "bIII":   (29, [41, 48, 53, 57, 60], [41, 48, 53, 55, 57, 60, 57, 53]),  # F(add9)
    "iv":     (31, [43, 50, 55, 58, 62], [43, 50, 55, 58, 62, 65, 62, 58]),  # Gm (arp Gm7)
    "V7":     (33, [45, 52, 55, 61, 64], [45, 52, 57, 61, 64, 67, 64, 61]),  # A7
    "v":      (33, [45, 52, 57, 60, 64], [45, 52, 57, 60, 64, 67, 64, 60]),  # Am (arp Am7)
    "bII":    (39, [51, 55, 58, 63, 67], [51, 55, 58, 63, 67, 70, 67, 63]),  # Eb (Phrygian bII)
    "II7":    (40, [52, 56, 59, 62, 64], [52, 56, 59, 62, 64, 68, 64, 59]),  # E7
    "IMaj":   (38, [50, 54, 57, 62, 66], [50, 52, 54, 57, 62, 66, 69, 66]),  # D(add9)
    "vi":     (35, [47, 54, 59, 62, 66], [47, 54, 59, 61, 62, 66, 62, 59]),  # Bm(add9)
    "iii":    (30, [42, 49, 54, 57, 61], [42, 49, 54, 57, 61, 64, 61, 57]),  # F#m (arp F#m7)
    "VMaj":   (33, [45, 52, 57, 61, 64], [45, 52, 57, 59, 61, 64, 69, 64]),  # A(add9)
}


class ConductorMap:
    """Live-conductor multi-tempo timeline with organic multi-scale rubato and exact sample mapping."""

    def __init__(self, segments, sample_rate: int = 48000):
        """
        segments: list of tuples (name, start_bar, num_bars, bpm, rubato_ms, key_label)
                  or 5-tuples without key_label.
        """
        self.sr = int(sample_rate)
        if not (8000 <= self.sr <= 384000):
            raise ValueError(f"Invalid sample_rate for ConductorMap: {self.sr}")
        self.segments: List[Dict[str, Any]] = []
        self.total_bars = sum(int(s[2]) for s in segments)
        if self.total_bars <= 0 or self.total_bars > 2048:
            raise ValueError(f"ConductorMap total_bars out of range [1, 2048]: {self.total_bars}")
        self.bar_start_sec = [0.0] * (self.total_bars + 1)
        self.bar_bpm = [80.0] * self.total_bars
        self.bar_rubato = [0.0] * self.total_bars
        self.bar_seg_idx = [0] * self.total_bars

        cur_t = 0.0
        for seg_idx, seg in enumerate(segments):
            name, sb, nb, bpm, rub = seg[0], int(seg[1]), int(seg[2]), float(seg[3]), float(seg[4])
            if not math.isfinite(bpm) or bpm <= 0.0:
                raise ValueError(f"Segment '{name}' has invalid BPM: {bpm}")
            if nb < 0 or sb < 0 or (sb + nb) > self.total_bars:
                raise ValueError(f"Segment '{name}' bar range [{sb}, {sb + nb}) out of bounds [0, {self.total_bars}].")
            key_label = seg[5] if len(seg) > 5 else None
            t_start = cur_t
            bar_sec = 4.0 * 60.0 / bpm
            for i in range(nb):
                b = sb + i
                self.bar_start_sec[b] = cur_t
                self.bar_bpm[b] = bpm
                self.bar_rubato[b] = rub
                self.bar_seg_idx[b] = seg_idx
                cur_t += bar_sec
            self.segments.append({
                "name": name, "start_bar": sb, "num_bars": nb,
                "bpm": bpm, "rubato_ms": rub, "key": key_label,
                "start_sec": round(t_start, 6), "end_sec": round(cur_t, 6),
            })
        self.bar_start_sec[self.total_bars] = cur_t
        self.total_seconds = cur_t
        self.total_samples = int(round(cur_t * self.sr))

    def _organic_rubato_offset(self, seg_idx: int, local_beat: float, seg_beats: float, bpm: float, rub_ms: float) -> float:
        """
        Multi-scale organic phrasing rubato (in seconds) guaranteed to:
          - equal 0.0 exactly at movement boundaries (local_beat == 0 or seg_beats),
          - remain strictly monotonic (never reverses musical time),
          - combine non-repeating macro drift, varied 4-bar agogic swell + phrase breath,
            and subtle cadential ritardando over the last 1-2 beats of each phrase & movement.
        """
        if rub_ms <= 0.0 or seg_beats <= 0.0 or local_beat <= 0.0 or local_beat >= seg_beats:
            return 0.0

        beat_sec = 60.0 / max(1.0, bpm)
        # Bound effective rubato scale so even extreme rubato_ms stays strictly monotonic
        rub_sec = min(rub_ms * 0.001, 0.18 * beat_sec)
        p = local_beat / seg_beats

        # 1. Smooth non-repeating macro drift (vanishes at p=0 and p=1)
        w1 = 0.36 * math.cos(seg_idx * 1.61803398875 + 0.42)
        w2 = 0.24 * math.sin(seg_idx * 2.23606797750 + 1.15)
        w3 = 0.15 * math.cos(seg_idx * 0.78539816340 + 2.05)
        macro_drift = (
            w1 * math.sin(math.pi * p)
            + w2 * math.sin(2.0 * math.pi * p)
            + w3 * math.sin(3.0 * math.pi * p)
        )

        # 2. Phrase-level agogic swell + subtle phrase-end cadential breath (non-identical per 4-bar phrase)
        phrase_len = 16.0 if seg_beats >= 16.0 else seg_beats
        ph_idx = int(local_beat // phrase_len)
        u_ph = local_beat - ph_idx * phrase_len
        ph_span = min(phrase_len, seg_beats - ph_idx * phrase_len)
        if ph_span > 1e-6:
            q = u_ph / ph_span
            # Golden-ratio modulation so consecutive phrases never repeat mechanically
            ph_mod = 0.76 + 0.24 * math.sin((ph_idx + 1) * 1.61803398875 + seg_idx * 1.13)
            # Agogic swell: gently flows through phrase mid-body, broadens at phrase cadence
            ph_swell = 0.65 * math.sin(2.0 * math.pi * q) - 0.12 * math.sin(4.0 * math.pi * q)
            # C2-smooth zero-boundary cadential ritardando deepening across the last ~1.5 beats of each phrase
            r_ph = min(1.5, ph_span * 0.25)
            d_ph = ph_span - u_ph
            k_ph = ((1.0 - d_ph / r_ph) ** 3) if (r_ph > 1e-6 and d_ph < r_ph) else 0.0
            ph_rit = k_ph - q
            phrase_term = ph_mod * (ph_swell + 0.38 * ph_rit)
        else:
            phrase_term = 0.0

        # 3. Movement-level cadential ritardando deepening over the final 1-2 beats (zero at boundaries)
        r_seg = min(2.0, seg_beats * 0.25)
        d_seg = seg_beats - local_beat
        k_seg = ((1.0 - d_seg / r_seg) ** 3) if (r_seg > 1e-6 and d_seg < r_seg) else 0.0
        seg_rit = k_seg - p

        return rub_sec * (0.55 * macro_drift + 0.48 * phrase_term + 0.45 * seg_rit)

    def beat_to_sec(self, global_beat: float) -> float:
        if global_beat <= 0.0:
            return 0.0
        if global_beat >= self.total_bars * 4.0:
            return self.total_seconds
        bar = int(global_beat // 4.0)
        frac_b = global_beat - bar * 4.0
        bpm = self.bar_bpm[bar]
        t = self.bar_start_sec[bar] + frac_b * (60.0 / bpm)
        rub_ms = self.bar_rubato[bar]
        if rub_ms > 0.0:
            seg_idx = self.bar_seg_idx[bar]
            seg = self.segments[seg_idx]
            local_beat = global_beat - seg["start_bar"] * 4.0
            seg_beats = seg["num_bars"] * 4.0
            t += self._organic_rubato_offset(seg_idx, local_beat, seg_beats, bpm, rub_ms)
        return max(0.0, min(self.total_seconds - 0.005, t))

    def beat_samp(self, global_beat: float, rng: Optional[random.Random] = None, jitter_ms: float = 0.0) -> int:
        t = self.beat_to_sec(global_beat)
        if jitter_ms > 0.0 and rng is not None:
            t += rng.uniform(-jitter_ms, jitter_ms) * 0.001
        return max(0, min(self.total_samples - 128, int(round(t * self.sr))))


class OrchTrack:
    """Single orchestral section stem with pitch-range clamping, humanization & continuous CC1/CC11."""

    def __init__(self, conductor: ConductorMap, filename: str, sfz_files, key_range,
                 bus: str = "High Strings Bus", display_name: Optional[str] = None, color=None,
                 fader_db: float = 0.0, hall_send_db: float = -7.5, echo_send_db=None,
                 pan: float = 0.0, desks: int = 1, pan_spread: float = 0.14,
                 timing_ms: float = 8.0, detune_cents: float = 4.0,
                 vib_rate: float = 5.2, vib_depth: float = 0.0, vib_delay: float = 0.25,
                 hall_tier: str = "mid_winds_keys", target_db: float = -5.5,
                 auto_sustain_loop: bool = False, attack_override=None,
                 release_override=None, offset_override=None, veltrack_override=None,
                 eq_params=None, use_compressor: bool = False, rng: Optional[random.Random] = None,
                 role: str = "ensemble", max_gain_db: Optional[float] = None):
        self.conductor = conductor
        self.rng = rng or random.Random(42)
        self.filename = filename
        self.display_name = display_name or filename.replace(".wav", "")
        self.sfz_files = sfz_files
        self.lo, self.hi = key_range
        self.bus = bus
        self.color = color or [200, 200, 220]
        self.fader_db = float(fader_db)
        self.hall_send_db = float(hall_send_db)
        self.echo_send_db = echo_send_db
        self.pan = pan
        self.desks = desks
        self.pan_spread = pan_spread
        self.timing_ms = timing_ms
        self.detune_cents = detune_cents
        self.vib_rate = vib_rate
        self.vib_depth = vib_depth
        self.vib_delay = vib_delay
        self.hall_tier = hall_tier
        self.target_db = target_db
        self.auto_sustain_loop = auto_sustain_loop
        self.attack_override = attack_override
        self.release_override = release_override
        self.offset_override = offset_override
        self.veltrack_override = veltrack_override
        self.eq_params = eq_params or {}
        self.use_compressor = use_compressor
        self.role = str(role or "ensemble")
        self.max_gain_db = float(max_gain_db) if max_gain_db is not None else None
        self.notes: List[List[int]] = []
        self.cc1: List[List[float]] = []
        self.cc11: List[List[float]] = []

    def fit_pitch(self, p: float):
        if not math.isfinite(float(p)):
            return None
        pi = int(round(p))
        if pi < self.lo:
            pi += ((self.lo - pi + 11) // 12) * 12
        elif pi > self.hi:
            pi -= ((pi - self.hi + 11) // 12) * 12
        return pi if self.lo <= pi <= self.hi else None

    def note(self, pitch: float, start_beat: float, dur_beats: float, vel: float,
             jitter_ms: float = 3.5, exact_pitch: bool = False):
        p = int(round(pitch)) if exact_pitch else self.fit_pitch(pitch)
        if p is None or p < self.lo or p > self.hi:
            return
        s0 = self.conductor.beat_samp(start_beat, self.rng, jitter_ms=jitter_ms)
        s0 = min(s0, max(0, self.conductor.total_samples - 256))
        s1 = min(
            self.conductor.total_samples,
            max(s0 + 256, self.conductor.beat_samp(start_beat + dur_beats, self.rng, jitter_ms=jitter_ms * 0.4)),
        )
        v = max(1, min(127, int(round(vel + self.rng.uniform(-3, 3)))))
        if s1 > s0:
            self.notes.append([s0, s1, p, v])

    def dyn(self, beat: float, cc1_val: float, cc11_val=None):
        s = self.conductor.beat_samp(beat)
        self.cc1.append([s, max(1.0, min(127.0, float(cc1_val)))])
        if cc11_val is not None:
            self.cc11.append([s, max(1.0, min(127.0, float(cc11_val)))])

    def swell(self, start_beat: float, dur_beats: float, v0: float, vp: float, v1: float, steps: int = 8):
        steps_i = max(1, min(1024, int(steps)))
        for i in range(steps_i + 1):
            frac = i / float(steps_i)
            val = (
                v0 + (vp - v0) * math.sin((frac / 0.62) * math.pi * 0.5)
                if frac < 0.62
                else vp + (v1 - vp) * ((frac - 0.62) / 0.38)
            )
            self.dyn(start_beat + frac * dur_beats, val, min(127.0, val * 1.05))

    def to_dict(self) -> dict:
        self.notes.sort(key=lambda x: x[0])
        self.cc1.sort(key=lambda x: x[0])
        self.cc11.sort(key=lambda x: x[0])
        d = {
            "filename": self.filename,
            "display_name": self.display_name,
            "sfz_files": self.sfz_files,
            "bus": self.bus,
            "color": self.color,
            "fader_db": self.fader_db,
            "hall_send_db": self.hall_send_db,
            "echo_send_db": self.echo_send_db,
            "eq_params": self.eq_params,
            "use_compressor": self.use_compressor,
            "pan": self.pan,
            "desks": self.desks,
            "pan_spread": self.pan_spread,
            "timing_ms": self.timing_ms,
            "detune_cents": self.detune_cents,
            "vib_rate": self.vib_rate,
            "vib_depth": self.vib_depth,
            "vib_delay": self.vib_delay,
            "hall_tier": self.hall_tier,
            "target_db": self.target_db,
            "role": self.role,
            "auto_sustain_loop": self.auto_sustain_loop,
            "notes": self.notes,
            "cc1": self.cc1,
            "cc11": self.cc11,
        }
        if self.attack_override is not None: d["attack_override"] = self.attack_override
        if self.release_override is not None: d["release_override"] = self.release_override
        if self.offset_override is not None: d["offset_override"] = self.offset_override
        if self.veltrack_override is not None: d["veltrack_override"] = self.veltrack_override
        if self.max_gain_db is not None: d["max_gain_db"] = self.max_gain_db
        return d


def _pitch_class_candidates(pc: int, lo: int, hi: int) -> List[int]:
    """Return all MIDI pitches in [lo, hi] matching pitch class `pc` (0..11)."""
    cands = [m for m in range(lo, hi + 1) if m % 12 == pc]
    if cands:
        return cands
    # Range narrower than an octave: pick closest pitch in [lo, hi] to pitch class
    best = min(range(lo, hi + 1), key=lambda m: min((m - pc) % 12, (pc - m) % 12))
    return [best]


def voice_lead_chord(
    prev_voicing: Optional[Sequence[int]],
    target_pitches: Sequence[int],
    lo: int = 43,
    hi: int = 76,
) -> List[int]:
    """
    Smooth SATB / orchestral voice-leading helper minimizing voice movement between
    consecutive chords while retaining common tones and staying within [lo, hi].

    Args:
        prev_voicing: Previous chord MIDI pitches (or None / empty for initial voicing).
        target_pitches: Target chord MIDI pitches (defines target pitch-class multiset & voice count).
        lo: Lowest allowed MIDI pitch (default 43 = G2).
        hi: Highest allowed MIDI pitch (default 76 = E5).

    Returns:
        Ascending list of `len(target_pitches)` integer MIDI pitches inside `[lo, hi]`.
    """
    if not target_pitches:
        return []
    lo_i, hi_i = int(lo), int(hi)
    if lo_i > hi_i:
        lo_i, hi_i = hi_i, lo_i

    raw = [int(round(p)) for p in target_pitches]
    n = len(raw)
    center = 0.5 * (lo_i + hi_i)

    # Initial chord (no previous voicing): preserve clean close/open orchestral layout in [lo, hi]
    if not prev_voicing:
        mean_raw = sum(raw) / float(n)
        shift_oct = 0
        while mean_raw + shift_oct * 12 < lo_i + 3 and mean_raw + (shift_oct + 1) * 12 <= hi_i:
            shift_oct += 1
        while mean_raw + shift_oct * 12 > hi_i - 3 and mean_raw + (shift_oct - 1) * 12 >= lo_i:
            shift_oct -= 1
        placed: List[int] = []
        for p in raw:
            q = p + shift_oct * 12
            while q < lo_i and q + 12 <= hi_i:
                q += 12
            while q > hi_i and q - 12 >= lo_i:
                q -= 12
            placed.append(max(lo_i, min(hi_i, q)))
        placed.sort()
        return placed

    prev_sorted = sorted(int(round(p)) for p in prev_voicing)
    # Adapt reference voice anchors cleanly if voice count changed between bars
    if len(prev_sorted) == n:
        prev_ref = prev_sorted
    elif n == 1:
        prev_ref = [int(round(sum(prev_sorted) / float(len(prev_sorted))))]
    else:
        m_prev = len(prev_sorted)
        prev_ref = []
        for i in range(n):
            pos = i * (m_prev - 1) / float(n - 1)
            idx0 = int(math.floor(pos))
            idx1 = min(m_prev - 1, idx0 + 1)
            frac = pos - idx0
            prev_ref.append(int(round(prev_sorted[idx0] * (1.0 - frac) + prev_sorted[idx1] * frac)))

    target_pcs = [p % 12 for p in raw]
    pc_cands: Dict[int, List[int]] = {pc: _pitch_class_candidates(pc, lo_i, hi_i) for pc in set(target_pcs)}

    def _voice_step_cost(cand: int, ref_p: int) -> float:
        d = abs(cand - ref_p)
        cost = float(d)
        if d == 0:
            cost -= 0.35  # Retain common tones smoothly
        elif d > 3:
            cost += 0.14 * float((d - 3) ** 2)
        cost += 0.02 * abs(cand - center)  # Gentle tie-break preventing gradual register drift
        return cost

    def _spacing_cost(prev_c: int, cur_c: int) -> float:
        if cur_c < prev_c:
            return 8.5 + float(prev_c - cur_c)  # Penalize voice crossing
        if cur_c == prev_c:
            return 5.5  # Prefer distinct octaves over duplicate unison when range permits
        gap = cur_c - prev_c
        if gap > 14:
            return 0.25 * float(gap - 14)  # Avoid hollow 2-octave inner gaps
        return 0.0

    # Exact optimal assignment via DP over unique pitch-class permutations for N <= 6
    if n <= 6:
        unique_perms = set(itertools.permutations(target_pcs))
        best_cost = float("inf")
        best_voicing: Optional[List[int]] = None

        for perm in unique_perms:
            # DP state: list of (pitch, cumulative_cost, chosen_path) for voice i
            ref0 = prev_ref[0]
            cands0 = sorted(pc_cands[perm[0]], key=lambda c: abs(c - ref0))[:4]
            dp: List[Tuple[int, float, List[int]]] = [
                (c, _voice_step_cost(c, ref0), [c]) for c in cands0
            ]
            for i in range(1, n):
                ref_i = prev_ref[i]
                cands_i = sorted(pc_cands[perm[i]], key=lambda c: abs(c - ref_i))[:4]
                next_dp: List[Tuple[int, float, List[int]]] = []
                for c in cands_i:
                    v_cost = _voice_step_cost(c, ref_i)
                    best_prev_cost = float("inf")
                    best_prev_path: Optional[List[int]] = None
                    for prev_c, acc_cost, path in dp:
                        tot = acc_cost + v_cost + _spacing_cost(prev_c, c)
                        if tot < best_prev_cost:
                            best_prev_cost = tot
                            best_prev_path = path
                    if best_prev_path is not None:
                        next_dp.append((c, best_prev_cost, best_prev_path + [c]))
                dp = next_dp

            for _, tot_cost, path in dp:
                if tot_cost < best_cost:
                    best_cost = tot_cost
                    best_voicing = path

        if best_voicing is not None:
            return sorted(best_voicing)

    # Greedy fallback for large voicings (N > 6)
    remaining = list(target_pcs)
    chosen: List[int] = []
    used_exact: Dict[int, int] = {}
    for ref_p in prev_ref:
        best_idx = 0
        best_pitch = lo_i
        best_sc = float("inf")
        for idx, pc in enumerate(remaining):
            for c in pc_cands[pc]:
                sc = _voice_step_cost(c, ref_p) + 4.5 * used_exact.get(c, 0)
                if sc < best_sc:
                    best_sc = sc
                    best_idx = idx
                    best_pitch = c
        remaining.pop(best_idx)
        used_exact[best_pitch] = used_exact.get(best_pitch, 0) + 1
        chosen.append(best_pitch)
    chosen.sort()
    return chosen


def place_melody(track: OrchTrack, start_bar: int, melody, transpose: int = 0,
                 vel: float = 110, oct_shift: int = 0, legato: float = 0.06):
    b0 = start_bar * 4.0
    for bo, midi_pitch, dur_beats in melody:
        track.note(midi_pitch + transpose + oct_shift, b0 + bo, dur_beats + legato, vel, jitter_ms=4.5)


def place_expressive_melody(
    track: OrchTrack,
    start_bar: int,
    melody: Sequence[Tuple[float, float, float]],
    transpose: int = 0,
    base_vel: float = 100,
    oct_shift: int = 0,
    phrase_arch: bool = True,
    breath_beats: float = 0.06,
    dynamic_hairpin: bool = True,
    legato_overlap: float = 0.04,
    ornament_prob: float = 0.0,
) -> None:
    """
    Human soloist phrasing engine for symphonic melodies.

    - Shapes velocity smoothly along melodic pitch contour & sub-phrase arch
      (soft pickup -> expressive swell to melodic apex -> tapered cadential release).
    - Inserts natural breath gaps at sub-phrase boundaries (gaps >= 0.5 beats or every 4 bars).
    - Differentiates singing legato overlap vs clean portato re-articulation on repeated pitches.
    - Optionally adds subtle in-key grace-note ornaments (`ornament_prob > 0`).
    - Writes matching smooth CC1/CC11 dynamic hairpins per sub-phrase (`dynamic_hairpin=True`).
    """
    if not melody:
        return

    b0 = float(start_bar) * 4.0
    events = [(float(item[0]), int(round(item[1])) + int(transpose) + int(oct_shift), float(item[2])) for item in melody]
    events.sort(key=lambda x: x[0])

    # Segment melody into natural sub-phrases (explicit rest >= 0.5 beats OR 4-bar boundary)
    sub_phrases: List[List[Tuple[float, int, float]]] = []
    cur_phrase: List[Tuple[float, int, float]] = [events[0]]
    for prev_ev, ev in zip(events[:-1], events[1:]):
        prev_bo, _, prev_dur = prev_ev
        cur_bo, _, _ = ev
        gap = cur_bo - (prev_bo + prev_dur)
        crossed_4bar = (int(cur_bo // 16.0) > int(prev_bo // 16.0)) and (prev_bo + prev_dur <= cur_bo + 0.05)
        if gap >= 0.5 or crossed_4bar:
            sub_phrases.append(cur_phrase)
            cur_phrase = [ev]
        else:
            cur_phrase.append(ev)
    sub_phrases.append(cur_phrase)

    eff_breath = max(0.0, float(breath_beats))
    eff_legato = max(0.0, float(legato_overlap))

    for ph_idx, phrase in enumerate(sub_phrases):
        ph_start = phrase[0][0]
        ph_end = max(n[0] + n[2] for n in phrase)
        ph_span = max(0.25, ph_end - ph_start)

        pitches = [n[1] for n in phrase]
        p_min = min(pitches)
        p_max = max(pitches)
        p_mean = sum(pitches) / float(len(pitches))

        # Locate melodic apex position (blended with natural ~60% golden-section phrase arch)
        apex_note = max(phrase, key=lambda n: (n[1], n[2]))
        raw_apex_u = (apex_note[0] - ph_start) / ph_span
        apex_u = max(0.32, min(0.76, 0.55 * raw_apex_u + 0.45 * 0.60))

        # Write matching CC1/CC11 phrase hairpin
        if dynamic_hairpin and ph_span >= 0.5:
            c1_start = max(30.0, min(120.0, base_vel * 0.84))
            c1_peak = max(40.0, min(127.0, base_vel * 1.08))
            c1_end = max(28.0, min(118.0, base_vel * 0.82))
            steps = max(4, min(12, int(round(ph_span * 1.25))))
            margin = min(0.02, ph_span * 0.05)
            for si in range(steps + 1):
                frac = si / float(steps)
                if frac <= apex_u:
                    c1_val = c1_start + (c1_peak - c1_start) * math.sin((frac / max(0.05, apex_u)) * math.pi * 0.5)
                else:
                    tail_u = (frac - apex_u) / max(0.05, 1.0 - apex_u)
                    c1_val = c1_peak - (c1_peak - c1_end) * (tail_u ** 1.15)
                c11_val = max(56.0, min(127.0, c1_val * 1.06))
                beat_pos = b0 + ph_start + margin + frac * max(0.05, ph_span - 2.0 * margin)
                track.dyn(beat_pos, c1_val, c11_val)

        # Next sub-phrase start beat (if another phrase follows)
        next_phrase_bo = sub_phrases[ph_idx + 1][0][0] if ph_idx + 1 < len(sub_phrases) else None

        for i, (bo, pitch, dur) in enumerate(phrase):
            u = 0.5 if len(phrase) == 1 else (bo - ph_start) / ph_span
            u = max(0.0, min(1.0, u))

            # 1. Phrase arch velocity envelope
            if phrase_arch:
                if u <= apex_u:
                    arch = 0.88 + 0.20 * math.sin((u / max(0.05, apex_u)) * math.pi * 0.5)
                else:
                    tail_u = (u - apex_u) / max(0.05, 1.0 - apex_u)
                    arch = 1.08 - 0.22 * (tail_u ** 1.25)
            else:
                arch = 1.0

            # 2. Melodic pitch contour & metric agogic nuance
            contour = ((pitch - p_mean) / max(4.0, (p_max - p_min) * 0.5)) * 0.075
            contour = max(-0.075, min(0.085, contour))

            metric = 0.0
            if dur <= 0.55:
                metric -= 0.05
            elif dur >= 1.5:
                metric += 0.04
            bar_pos = bo % 4.0
            if bar_pos < 0.08:
                metric += 0.03
            elif abs(bar_pos - round(bar_pos)) > 0.15:
                metric -= 0.03

            shaped_vel = max(28.0, min(127.0, float(base_vel) * (arch + contour + metric)))

            # 3. Articulation: breath at phrase ends, portato on repeated pitches, legato across intervals
            is_last_in_phrase = (i == len(phrase) - 1)
            if is_last_in_phrase:
                if next_phrase_bo is not None:
                    avail = next_phrase_bo - bo
                    target_gap = max(eff_breath, 0.05) if eff_breath > 0.0 else 0.0
                    if avail - dur < target_gap:
                        eff_dur = max(min(dur, 0.16), avail - target_gap)
                    else:
                        eff_dur = max(0.16, dur - eff_breath * 0.5)
                else:
                    eff_dur = max(0.18, dur - eff_breath * 0.4)
            else:
                next_bo, next_pitch, _ = phrase[i + 1]
                gap_to_next = next_bo - (bo + dur)
                if next_pitch == pitch:
                    # Portato separation on repeated notes so consecutive identical pitches articulate cleanly
                    sep = max(0.05, eff_breath * 0.9)
                    eff_dur = max(0.12, min(dur, next_bo - bo) - sep)
                elif gap_to_next < 0.15:
                    # Connected lyrical line: smooth legato overlap (gentler across wide leaps)
                    interval = abs(next_pitch - pitch)
                    ov = eff_legato if interval <= 5 else eff_legato * 0.35
                    eff_dur = dur + ov
                else:
                    eff_dur = dur

            # 4. Subtle in-key grace-note ornament (borrows neighboring pitch already present in phrase)
            onset_beat = b0 + bo
            jit = 3.2 if dur <= 0.6 else 4.5
            placed_ornament = False
            if ornament_prob > 0.0 and 0 < i < len(phrase) - 1 and dur >= 1.25:
                prev_pitch = phrase[i - 1][1]
                step = abs(pitch - prev_pitch)
                if 1 <= step <= 3 and track.rng.random() < ornament_prob:
                    grace_dur = min(0.12, eff_dur * 0.14)
                    track.note(prev_pitch, onset_beat, grace_dur + 0.02, max(24.0, shaped_vel * 0.80), jitter_ms=2.0)
                    track.note(pitch, onset_beat + grace_dur, max(0.15, eff_dur - grace_dur), shaped_vel * 0.98, jitter_ms=jit)
                    placed_ornament = True

            if not placed_ornament:
                track.note(pitch, onset_beat, eff_dur, shaped_vel, jitter_ms=jit)


def _is_unpitched_percussion_track(track_dict: Dict[str, Any]) -> bool:
    name = (str(track_dict.get("filename", "")) + " " + str(track_dict.get("display_name", ""))).lower()
    if any(k in name for k in ("drum", "snare", "cassa", "cymb", "piatti", "tamtam", "gong", "conga", "shaker", "tambourine")):
        return True
    role = str(track_dict.get("role", "")).lower()
    if role == "percussion" and not any(k in name for k in ("timp", "marimba", "vibe", "vibraphone", "celest", "glock", "xylo")):
        return True
    return False


def _is_rhythmic_grid_track(track_dict: Dict[str, Any]) -> bool:
    if _is_unpitched_percussion_track(track_dict):
        return False
    role = str(track_dict.get("role", "")).lower()
    if role == "rhythm":
        return True
    name = (str(track_dict.get("filename", "")) + " " + str(track_dict.get("display_name", ""))).lower()
    return any(k in name for k in ("piano", "harp", "marimba", "vibe", "vibraphone", "celest", "pizz", "stac"))


def _is_melodic_lead_track(track_dict: Dict[str, Any]) -> bool:
    if _is_unpitched_percussion_track(track_dict):
        return False
    role = str(track_dict.get("role", "")).lower()
    if role in ("solo", "lead", "counter"):
        return True
    if role in ("pad", "bass", "rhythm", "percussion"):
        return False
    name = (str(track_dict.get("filename", "")) + " " + str(track_dict.get("display_name", ""))).lower()
    if any(k in name for k in ("stac", "pizz", "trem", "organ", "choir", "tuba", "tromb", "bass", "timp", "harp", "marimba", "vibe", "celest", "viola", "vln2", "violins2", "horns_sus", "sustain (8p)", "clarinet")):
        return False
    return any(k in name for k in ("piano", "solo", "concertmaster", "flute", "picc", "oboe", "cor_anglais", "anglais", "violins1_leg", "vln1_leg", "violins i legato", "horns_hero", "horns heroic", "trumpet"))


def _string_section_articulation(track_dict: Dict[str, Any]) -> Optional[Tuple[str, str]]:
    """Return (section_key, 'legato'|'staccato') for section string tracks, else None."""
    name = (str(track_dict.get("filename", "")) + " " + str(track_dict.get("display_name", ""))).lower()
    if "solo" in name or "celest" in name or "bassoon" in name or "drum" in name or "tromb" in name:
        return None
    if "stac" in name:
        art = "staccato"
    elif "leg" in name or "sustain" in name:
        art = "legato"
    else:
        return None
    if any(k in name for k in ("violins1", "vln1", "1st violin", "violins i ")):
        return ("vln1", art)
    if any(k in name for k in ("violins2", "vln2", "2nd violin", "violins ii")):
        return ("vln2", art)
    if any(k in name for k in ("viola", "vla_")):
        return ("vla", art)
    if any(k in name for k in ("cello", "celli", "cel_")):
        return ("cel", art)
    if any(k in name for k in ("basses", "contrabass", "bas_")):
        return ("bas", art)
    return None


def audit_score_collisions(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Quantitative score-domain collision & human-musicality audit on a compiled score payload dict.

    Measures:
      - Simultaneous active tracks per bar (max, mean, bars > 12 tracks)
      - 8th-note grid collision rate among piano / harp / pitched percussion / pizzicato / staccato
      - Same-register sub-150 Hz bass stacking (MIDI <= 50) and 200-550 Hz midrange stacking (MIDI 55..73)
      - Same-pitch unison stacking across pitched tracks in melodic register (MIDI >= 60)
      - Verbatim 4-bar melodic phrase repetition score (transposition-invariant copy-paste loop detector)
      - Per-movement breakdown and top collision hotspots.
    """
    sr = int(payload.get("sample_rate", 48000))
    total_samples = int(payload.get("total_samples", sr * 4))
    tracks = payload.get("tracks", [])
    segments = payload.get("segments", [])

    if segments:
        total_bars = max(int(s["start_bar"]) + int(s["num_bars"]) for s in segments)
        seg_starts = [float(s["start_sec"]) for s in segments]
    else:
        bpm_default = 120.0
        total_bars = max(1, int(math.ceil((total_samples / float(sr)) / (4.0 * 60.0 / bpm_default))))
        segments = [{
            "name": "Full Score", "start_bar": 0, "num_bars": total_bars,
            "bpm": bpm_default, "rubato_ms": 0.0, "start_sec": 0.0,
            "end_sec": total_samples / float(sr),
        }]
        seg_starts = [0.0]

    # Precompute bar sample boundaries and fast sample -> global_beat converter
    bar_bounds: List[Tuple[int, int]] = [(0, total_samples)] * total_bars
    for seg in segments:
        sb = int(seg["start_bar"])
        nb = int(seg["num_bars"])
        t0 = float(seg["start_sec"])
        seg_bpm = float(seg["bpm"])
        if not math.isfinite(seg_bpm) or seg_bpm <= 0.0:
            raise ValueError(f"Segment '{seg.get('name', '?')}' has invalid BPM: {seg_bpm}")
        bar_sec = 4.0 * 60.0 / seg_bpm
        for i in range(nb):
            b = sb + i
            if 0 <= b < total_bars:
                s_a = int(round((t0 + i * bar_sec) * sr))
                s_b = int(round((t0 + (i + 1) * bar_sec) * sr))
                bar_bounds[b] = (s_a, min(total_samples, s_b))

    def samp_to_beat(s: int) -> float:
        sec = s / float(sr)
        idx = bisect.bisect_right(seg_starts, sec) - 1
        idx = max(0, min(len(segments) - 1, idx))
        seg = segments[idx]
        local_beat = (sec - float(seg["start_sec"])) * (float(seg["bpm"]) / 60.0)
        return float(seg["start_bar"]) * 4.0 + local_beat

    bar_active_tracks: List[set] = [set() for _ in range(total_bars)]
    bar_str_art: List[Dict[str, set]] = [{} for _ in range(total_bars)]
    # 8th-note grid slot -> track -> set of MIDI pitches
    eighth_slots: Dict[int, Dict[str, set]] = {}
    # 8th-note beat-grid active pitches per register across ALL pitched tracks
    # slot -> set of tracks in bass (<=50), mid (55..73), and pitch -> set of tracks (pitch >= 60)
    bass_slot_tracks: Dict[int, set] = {}
    mid_slot_tracks: Dict[int, set] = {}
    unison_slot_pitch_tracks: Dict[Tuple[int, int], set] = {}

    # 4-bar melodic phrase windows for verbatim copy-paste repetition detection
    melodic_windows: List[Tuple[int, str, Tuple[Tuple[int, int], ...]]] = []

    min_bar_overlap_samps = int(round(0.04 * sr))
    total_8th_slots = total_bars * 8

    for t_idx, tr in enumerate(tracks):
        t_id = str(tr.get("filename") or tr.get("display_name") or f"track_{t_idx}")
        notes = tr.get("notes", [])
        if not notes:
            continue

        is_unpitched = _is_unpitched_percussion_track(tr)
        is_rhythm = _is_rhythmic_grid_track(tr)
        is_melodic = _is_melodic_lead_track(tr)
        str_art = _string_section_articulation(tr)

        # Group onsets by 4-bar window if melodic/lead track
        win_onsets: Dict[int, Dict[int, int]] = {}

        for note in notes:
            s0, s1, pitch, _vel = int(note[0]), int(note[1]), int(note[2]), int(note[3])
            if s1 <= s0:
                continue
            b_start = samp_to_beat(s0)
            b_end = samp_to_beat(s1)
            bar0 = max(0, min(total_bars - 1, int(b_start // 4.0)))
            bar1 = max(0, min(total_bars - 1, int(max(b_start, b_end - 0.01) // 4.0)))
            for b in range(bar0, bar1 + 1):
                bs0, bs1 = bar_bounds[b]
                if min(s1, bs1) - max(s0, bs0) >= min_bar_overlap_samps:
                    bar_active_tracks[b].add(t_id)
                    if str_art is not None:
                        bar_str_art[b].setdefault(str_art[0], set()).add(str_art[1])

            if is_rhythm:
                nearest_slot = int(round(b_start * 2.0))
                if 0 <= nearest_slot < total_8th_slots and abs(b_start * 2.0 - nearest_slot) <= 0.36:
                    slot_map = eighth_slots.setdefault(nearest_slot, {})
                    slot_map.setdefault(t_id, set()).add(pitch)

            if not is_unpitched:
                slot_a = max(0, int(round(b_start * 2.0)))
                slot_b = min(total_8th_slots - 1, int(math.floor(max(b_start, b_end - 0.08) * 2.0)))
                if slot_b < slot_a:
                    slot_b = min(total_8th_slots - 1, slot_a)
                for sl in range(slot_a, slot_b + 1):
                    if pitch <= 50:
                        bass_slot_tracks.setdefault(sl, set()).add(t_id)
                    if 55 <= pitch <= 73:
                        mid_slot_tracks.setdefault(sl, set()).add(t_id)
                    if pitch >= 60:
                        unison_slot_pitch_tracks.setdefault((sl, pitch), set()).add(t_id)

            if is_melodic and pitch >= 55:
                w_idx = int(b_start // 16.0)
                if w_idx >= 0:
                    q16 = int(round((b_start - w_idx * 16.0) * 4.0))
                    if 0 <= q16 < 64:
                        w_map = win_onsets.setdefault(w_idx, {})
                        # Keep highest voice at each onset so accompanying chords do not mask melody
                        if q16 not in w_map or pitch > w_map[q16]:
                            w_map[q16] = pitch

        if is_melodic:
            for w_idx, qmap in sorted(win_onsets.items()):
                if len(qmap) >= 5:
                    items = sorted(qmap.items())
                    distinct_pitches = len(set(p for _, p in items))
                    if distinct_pitches >= 3:
                        p0 = items[0][1]
                        sig = tuple((q_off, p - p0) for q_off, p in items)
                        melodic_windows.append((w_idx, t_id, sig))

    # Aggregate bar-level density & register stacking
    active_counts = [len(s) for s in bar_active_tracks]
    max_sim_tracks = max(active_counts) if active_counts else 0
    avg_sim_tracks = round(sum(active_counts) / float(max(1, len(active_counts))), 3)
    bars_over_12 = sum(1 for c in active_counts if c > 12)

    bar_max_bass = [0] * total_bars
    bar_max_mid = [0] * total_bars
    bar_max_unison = [0] * total_bars

    for sl, tset in bass_slot_tracks.items():
        b = sl // 8
        if 0 <= b < total_bars and len(tset) > bar_max_bass[b]:
            bar_max_bass[b] = len(tset)

    for sl, tset in mid_slot_tracks.items():
        b = sl // 8
        if 0 <= b < total_bars and len(tset) > bar_max_mid[b]:
            bar_max_mid[b] = len(tset)

    for (sl, _p), tset in unison_slot_pitch_tracks.items():
        b = sl // 8
        if 0 <= b < total_bars and len(tset) > bar_max_unison[b]:
            bar_max_unison[b] = len(tset)

    max_bass_stack = max(bar_max_bass) if bar_max_bass else 0
    bass_stack_bars = sum(1 for c in bar_max_bass if c >= 4)
    max_mid_stack = max(bar_max_mid) if bar_max_mid else 0
    mid_stack_bars = sum(1 for c in bar_max_mid if c >= 6)
    max_unison_tracks = max(bar_max_unison) if bar_max_unison else 0
    unison_collision_bars = sum(1 for c in bar_max_unison if c >= 3)

    bar_leg_stac_pairs = [
        sum(1 for arts in bar_str_art[b].values() if "legato" in arts and "staccato" in arts)
        for b in range(total_bars)
    ]
    leg_stac_overlap_bars = sum(1 for c in bar_leg_stac_pairs if c > 0)
    leg_stac_overlap_pairs = sum(bar_leg_stac_pairs)

    # Aggregate 8th-note rhythmic/mallet/piano/harp/stac collisions
    active_8th = len(eighth_slots)
    coll_3plus = 0
    coll_unison_pitch = 0
    coll_combined = 0
    bar_8th_active = [0] * total_bars
    bar_8th_coll = [0] * total_bars

    for sl, t_pitches in eighth_slots.items():
        b = sl // 8
        if 0 <= b < total_bars:
            bar_8th_active[b] += 1
        n_tracks = len(t_pitches)
        has_3plus = n_tracks >= 3
        # Check exact MIDI pitch unison across >= 2 tracks in rhythmic group
        pitch_counts: Dict[int, int] = {}
        for pset in t_pitches.values():
            for p in pset:
                pitch_counts[p] = pitch_counts.get(p, 0) + 1
        has_unison = any(cnt >= 2 for cnt in pitch_counts.values())
        if has_3plus:
            coll_3plus += 1
        if has_unison:
            coll_unison_pitch += 1
        if has_3plus or has_unison:
            coll_combined += 1
            if 0 <= b < total_bars:
                bar_8th_coll[b] += 1

    eighth_rate = round(coll_combined / float(max(1, active_8th)), 4)
    eighth_3plus_rate = round(coll_3plus / float(max(1, active_8th)), 4)
    eighth_unison_rate = round(coll_unison_pitch / float(max(1, active_8th)), 4)

    # Verbatim 4-bar melodic phrase repetition across distinct 4-bar windows
    melodic_windows.sort(key=lambda x: x[0])
    seen_sig_earliest_win: Dict[Tuple[Tuple[int, int], ...], int] = {}
    repeated_windows = 0
    for w_idx, _t_id, sig in melodic_windows:
        if sig in seen_sig_earliest_win and seen_sig_earliest_win[sig] < w_idx:
            repeated_windows += 1
        elif sig not in seen_sig_earliest_win:
            seen_sig_earliest_win[sig] = w_idx
    total_phrases = len(melodic_windows)
    verbatim_rep_score = round(repeated_windows / float(max(1, total_phrases)), 4)

    # Per-movement summary & top hotspots
    per_movement: List[Dict[str, Any]] = []
    for seg in segments:
        sb = int(seg["start_bar"])
        nb = int(seg["num_bars"])
        eb = min(total_bars, sb + nb)
        seg_active = active_counts[sb:eb]
        seg_8_act = sum(bar_8th_active[sb:eb])
        seg_8_col = sum(bar_8th_coll[sb:eb])
        per_movement.append({
            "name": seg["name"],
            "start_bar": sb,
            "num_bars": nb,
            "max_simultaneous_tracks": max(seg_active) if seg_active else 0,
            "avg_simultaneous_tracks": round(sum(seg_active) / float(max(1, len(seg_active))), 2),
            "eighth_note_grid_collision_rate": round(seg_8_col / float(max(1, seg_8_act)), 4) if seg_8_act else 0.0,
            "max_bass_stacking": max(bar_max_bass[sb:eb]) if sb < eb else 0,
            "max_midrange_stacking": max(bar_max_mid[sb:eb]) if sb < eb else 0,
            "max_unison_pitch_tracks": max(bar_max_unison[sb:eb]) if sb < eb else 0,
            "legato_staccato_overlap_bars": sum(1 for c in bar_leg_stac_pairs[sb:eb] if c > 0),
        })

    # Top offending bars ranked by combined collision severity
    scored_bars: List[Tuple[int, int]] = []
    for b in range(total_bars):
        sev = (
            max(0, active_counts[b] - 12) * 2
            + max(0, bar_max_bass[b] - 3) * 4
            + max(0, bar_max_mid[b] - 5) * 2
            + max(0, bar_max_unison[b] - 2) * 3
            + bar_8th_coll[b]
        )
        if sev > 0:
            scored_bars.append((sev, b))
    scored_bars.sort(reverse=True)
    hotspots = [
        {
            "bar": b,
            "active_tracks": active_counts[b],
            "bass_tracks": bar_max_bass[b],
            "midrange_tracks": bar_max_mid[b],
            "unison_pitch_tracks": bar_max_unison[b],
            "eighth_grid_collisions": bar_8th_coll[b],
        }
        for _sev, b in scored_bars[:10]
    ]

    return {
        "total_bars": total_bars,
        "total_tracks": len(tracks),
        "non_empty_tracks": sum(1 for t in tracks if t.get("notes")),
        "max_simultaneous_tracks_per_bar": max_sim_tracks,
        "avg_simultaneous_tracks_per_bar": avg_sim_tracks,
        "bars_over_12_tracks": bars_over_12,
        "eighth_note_grid_collision_rate": eighth_rate,
        "eighth_note_3plus_collision_rate": eighth_3plus_rate,
        "eighth_note_unison_collision_rate": eighth_unison_rate,
        "eighth_note_grid_active_slots": active_8th,
        "eighth_note_grid_collision_slots": coll_combined,
        "max_bass_stacking": max_bass_stack,
        "bass_stacking_bars": bass_stack_bars,
        "max_midrange_stacking": max_mid_stack,
        "midrange_stacking_bars": mid_stack_bars,
        "max_unison_pitch_tracks": max_unison_tracks,
        "unison_pitch_collision_bars": unison_collision_bars,
        "legato_staccato_overlap_bars": leg_stac_overlap_bars,
        "legato_staccato_overlap_pairs": leg_stac_overlap_pairs,
        "verbatim_phrase_repetition_score": verbatim_rep_score,
        "repeated_4bar_phrases": repeated_windows,
        "total_4bar_phrases": total_phrases,
        "per_movement": per_movement,
        "hotspots": hotspots,
    }


def add_harp_glissando(harp_track: OrchTrack, scale_notes, start_beat: float,
                       dur_beats: float = 2.4, start_vel: int = 86):
    n = max(2, len(scale_notes))
    for i, m in enumerate(scale_notes):
        harp_track.note(m, start_beat + (i / float(n - 1)) * dur_beats, 1.9, min(127, start_vel + i * 2), jitter_ms=1.5)


def add_brass_fanfare_pickup(trumpets: OrchTrack, horns: OrchTrack, bar: int, base_midi: int, vel: int = 124):
    b0 = bar * 4.0
    for bo, m, db in [(2.0, base_midi, 0.30), (2.33, base_midi, 0.30), (2.66, base_midi, 0.30), (3.0, base_midi + 5, 0.95)]:
        trumpets.note(m, b0 + bo, db, vel, jitter_ms=2.0)
        horns.note(m - 12, b0 + bo, db, vel, jitter_ms=2.0)


def write_score_project(out_json: str, title: str, conductor: ConductorMap, tracks,
                        key_changes=None, markers=None, bus_configs=None, metadata=None):
    os.makedirs(os.path.dirname(os.path.abspath(out_json)), exist_ok=True)
    payload = {
        "title": title,
        "sample_rate": conductor.sr,
        "total_samples": conductor.total_samples,
        "total_seconds": conductor.total_seconds,
        "segments": conductor.segments,
        "key_changes": key_changes or [],
        "markers": markers or [],
        "bus_configs": bus_configs or [],
        "metadata": metadata or {},
        "tracks": [t.to_dict() for t in tracks],
    }
    with open(out_json, "w") as f:
        json.dump(payload, f)
    tot_notes = sum(len(t["notes"]) for t in payload["tracks"])
    print(f"Wrote {len(tracks)} symphonic tracks ({tot_notes} notes, {conductor.total_seconds:.3f}s) -> {out_json}")
    return payload
