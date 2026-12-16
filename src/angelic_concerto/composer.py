"""Reusable symphonic composition framework: ConductorMap, OrchTrack, and 200-Piece Roster."""

import json
import math
import os
import random


# Modal JRPG / Symphonic Harmonic Palette (Base D minor / D Major; seamlessly transposable)
# Each entry: (bass_root_midi, orch_voicing_5, harp_mana_arp_8)
SYMPHONIC_CHORDS = {
    "i":      (38, [50, 53, 57, 62, 65], [50, 57, 62, 64, 65, 69, 65, 62]),  # Dm9
    "IV_dor": (31, [43, 50, 55, 59, 62], [43, 50, 55, 59, 62, 67, 62, 59]),  # G Maj (Dorian bright IV)
    "bVI":    (34, [46, 53, 58, 62, 65], [46, 53, 58, 60, 62, 65, 62, 58]),  # Bbmaj7
    "bVII":   (36, [48, 55, 60, 64, 67], [48, 55, 60, 62, 64, 67, 64, 60]),  # Cadd9
    "bIII":   (29, [41, 48, 53, 57, 60], [41, 48, 53, 55, 57, 60, 57, 53]),  # Fmaj7
    "iv":     (31, [43, 50, 55, 58, 62], [43, 50, 55, 58, 62, 65, 62, 58]),  # Gm7
    "V7":     (33, [45, 52, 55, 61, 64], [45, 52, 57, 61, 64, 67, 64, 61]),  # A7
    "v":      (33, [45, 52, 57, 60, 64], [45, 52, 57, 60, 64, 67, 64, 60]),  # Am7
    "bII":    (39, [51, 55, 58, 63, 67], [51, 55, 58, 63, 67, 70, 67, 63]),  # Eb (Phrygian bII)
    "II7":    (40, [52, 56, 59, 62, 64], [52, 56, 59, 62, 64, 68, 64, 59]),  # E7
    "IMaj":   (38, [50, 54, 57, 62, 66], [50, 52, 54, 57, 62, 66, 69, 66]),  # Dmaj9
    "vi":     (35, [47, 54, 59, 62, 66], [47, 54, 59, 61, 62, 66, 62, 59]),  # Bm9
    "iii":    (30, [42, 49, 54, 57, 61], [42, 49, 54, 57, 61, 64, 61, 57]),  # F#m7
    "VMaj":   (33, [45, 52, 57, 61, 64], [45, 52, 57, 59, 61, 64, 69, 64]),  # Aadd9
}


class ConductorMap:
    """Live-conductor multi-tempo timeline with organic phrase rubato and exact sample mapping."""

    def __init__(self, segments, sample_rate: int = 48000):
        """
        segments: list of tuples (name, start_bar, num_bars, bpm, rubato_ms, key_label)
                  or 5-tuples without key_label.
        """
        self.sr = int(sample_rate)
        self.segments = []
        self.total_bars = sum(int(s[2]) for s in segments)
        self.bar_start_sec = [0.0] * (self.total_bars + 1)
        self.bar_bpm = [80.0] * self.total_bars
        self.bar_rubato = [0.0] * self.total_bars

        cur_t = 0.0
        for seg in segments:
            name, sb, nb, bpm, rub = seg[0], int(seg[1]), int(seg[2]), float(seg[3]), float(seg[4])
            key_label = seg[5] if len(seg) > 5 else None
            t_start = cur_t
            bar_sec = 4.0 * 60.0 / bpm
            for i in range(nb):
                b = sb + i
                self.bar_start_sec[b] = cur_t
                self.bar_bpm[b] = bpm
                self.bar_rubato[b] = rub
                cur_t += bar_sec
            self.segments.append({
                "name": name, "start_bar": sb, "num_bars": nb,
                "bpm": bpm, "rubato_ms": rub, "key": key_label,
                "start_sec": round(t_start, 6), "end_sec": round(cur_t, 6),
            })
        self.bar_start_sec[self.total_bars] = cur_t
        self.total_seconds = cur_t
        self.total_samples = int(round(cur_t * self.sr))

    def beat_to_sec(self, global_beat: float) -> float:
        if global_beat <= 0.0:
            return 0.0
        if global_beat >= self.total_bars * 4.0:
            return self.total_seconds
        bar = int(global_beat // 4.0)
        frac_b = global_beat - bar * 4.0
        t = self.bar_start_sec[bar] + frac_b * (60.0 / self.bar_bpm[bar])
        rub_ms = self.bar_rubato[bar]
        if rub_ms > 0.0:
            t += math.sin(((global_beat % 16.0) / 16.0) * 2.0 * math.pi) * (rub_ms * 0.001)
        return max(0.0, min(self.total_seconds - 0.005, t))

    def beat_samp(self, global_beat: float, rng: random.Random = None, jitter_ms: float = 0.0) -> int:
        t = self.beat_to_sec(global_beat)
        if jitter_ms > 0.0 and rng is not None:
            t += rng.uniform(-jitter_ms, jitter_ms) * 0.001
        return max(0, min(self.total_samples - 128, int(round(t * self.sr))))


class OrchTrack:
    """Single orchestral section stem with pitch-range clamping, humanization & continuous CC1/CC11."""

    def __init__(self, conductor: ConductorMap, filename: str, sfz_files, key_range,
                 bus: str = "High Strings Bus", display_name: str = None, color=None,
                 fader_db: float = 0.0, hall_send_db: float = -7.5, echo_send_db=None,
                 pan: float = 0.0, desks: int = 1, pan_spread: float = 0.14,
                 timing_ms: float = 8.0, detune_cents: float = 4.0,
                 vib_rate: float = 5.2, vib_depth: float = 0.0, vib_delay: float = 0.25,
                 hall_tier: str = "mid_winds_keys", target_db: float = -5.5,
                 auto_sustain_loop: bool = False, attack_override=None,
                 release_override=None, offset_override=None, veltrack_override=None,
                 eq_params=None, use_compressor: bool = False, rng: random.Random = None):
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
        self.notes = []
        self.cc1 = []
        self.cc11 = []

    def fit_pitch(self, p: float):
        p = int(round(p))
        while p < self.lo:
            p += 12
        while p > self.hi:
            p -= 12
        return p if self.lo <= p <= self.hi else None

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
        for i in range(steps + 1):
            frac = i / float(steps)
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
            "auto_sustain_loop": self.auto_sustain_loop,
            "notes": self.notes,
            "cc1": self.cc1,
            "cc11": self.cc11,
        }
        if self.attack_override is not None: d["attack_override"] = self.attack_override
        if self.release_override is not None: d["release_override"] = self.release_override
        if self.offset_override is not None: d["offset_override"] = self.offset_override
        if self.veltrack_override is not None: d["veltrack_override"] = self.veltrack_override
        return d


def place_melody(track: OrchTrack, start_bar: int, melody, transpose: int = 0,
                 vel: float = 110, oct_shift: int = 0, legato: float = 0.06):
    b0 = start_bar * 4.0
    for bo, midi_pitch, dur_beats in melody:
        track.note(midi_pitch + transpose + oct_shift, b0 + bo, dur_beats + legato, vel, jitter_ms=4.5)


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
