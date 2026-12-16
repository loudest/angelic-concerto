#!/usr/bin/env python3
"""
Preset: Aeterna Fantasia — Requiem of the Fallen Star (4:00.000 · 200-Piece Final Fantasy Symphony)
Built for the Angelic Concerto Autonomous Orchestration Harness & Compositional Skill Suite.

Inspired by Nobuo Uematsu (FF Prelude, To Zanarkand, Liberi Fatali, One-Winged Angel,
Dancing Mad, Aerith's Theme, FF Main Theme) and Yoko Shimomura (Apocalypsis Noctis).
36 Real Studio-Recorded Sonatina Symphonic Orchestra Stems -> 46-Track SoundCraft Console.
Multi-Tempo Live Conductor Map: 80 -> 80 -> 140 -> 80 -> 144 -> 96 -> 60 BPM = 240.000 s EXACT!
"""

import math
import random
from angelic_concerto.composer import (
    ConductorMap,
    OrchTrack,
    add_brass_fanfare_pickup,
    add_harp_glissando,
    place_melody,
    write_score_project,
)

SEGMENTS = [
    ("I. Prelude of the Crystal",         0,   8,  80.0, 22.0, "C minor"),
    ("II. Omen: Requiem of the Star",     8,   8,  80.0, 14.0, "C minor"),
    ("III. Wings of the Apocalypse",     16,  28, 140.0,  5.0, "D minor"),
    ("IV. Promise of the Lifestream",    44,  10,  80.0, 26.0, "F major"),
    ("V. Apotheosis: Fallen God",        54,  36, 144.0,  4.0, "E minor -> F# minor"),
    ("VIa. Crystal Fanfare: Main Hymn",  90,  12,  96.0, 12.0, "D major"),
    ("VIb. Eternal Dawn: Grand Coda",   102,   6,  60.0, 24.0, "D major"),
]

# Final Fantasy Harmonic Palette (Base Dm / D Maj; transposed seamlessly)
# Tuple: (bass_root, voicing_5, ff_prelude_add9_4, triad_arp_6)
FF_CHORDS = {
    "i":     (38, [50, 53, 57, 62, 65], [50, 52, 53, 57], [50, 57, 62, 65, 69, 65]),
    "bVI":   (34, [46, 53, 58, 62, 65], [46, 48, 50, 53], [46, 53, 58, 62, 65, 62]),
    "bVII":  (36, [48, 55, 60, 64, 67], [48, 50, 52, 55], [48, 55, 60, 64, 67, 64]),
    "V7":    (33, [45, 52, 55, 61, 64], [45, 49, 52, 55], [45, 52, 57, 61, 64, 61]),
    "iv":    (31, [43, 50, 55, 58, 62], [43, 45, 46, 50], [43, 50, 55, 58, 62, 58]),
    "bIII":  (29, [41, 48, 53, 57, 60], [41, 43, 45, 48], [41, 48, 53, 57, 60, 57]),
    "bII":   (39, [51, 55, 58, 63, 67], [51, 53, 55, 58], [51, 55, 58, 63, 67, 63]),
    "trit":  (32, [44, 50, 56, 62, 65], [44, 50, 56, 62], [44, 50, 56, 62, 65, 62]),
    "II7":   (40, [52, 56, 59, 62, 64], [52, 56, 59, 64], [52, 56, 59, 64, 68, 64]),
    "IMaj":  (38, [50, 54, 57, 62, 66], [50, 52, 54, 57], [50, 54, 57, 62, 66, 69]),
    "IVMaj": (31, [43, 50, 55, 59, 62], [43, 45, 47, 50], [43, 50, 55, 59, 62, 67]),
    "VMaj":  (33, [45, 52, 57, 61, 64], [45, 47, 49, 52], [45, 52, 57, 61, 64, 69]),
    "vi":    (35, [47, 54, 59, 62, 66], [47, 49, 50, 54], [47, 54, 59, 62, 66, 62]),
    "iii":   (30, [42, 49, 54, 57, 61], [42, 44, 45, 49], [42, 49, 54, 57, 61, 57]),
}

PRELUDE_CELLO_8BAR = [
    (2.0, 57, 2.0), (4.0, 62, 3.0), (7.0, 65, 1.0),
    (8.0, 64, 2.0), (10.0, 62, 2.0), (12.0, 58, 3.0), (15.0, 57, 1.0),
    (16.0, 60, 3.0), (19.0, 62, 1.0), (20.0, 64, 2.0), (22.0, 67, 2.0),
    (24.0, 65, 2.0), (26.0, 62, 2.0), (28.0, 61, 3.6),
]

FF_BATTLE_A_8BAR = [
    (0.0, 74, 1.5), (1.5, 81, 1.5), (3.0, 79, 0.5), (3.5, 77, 0.5),
    (4.0, 82, 1.5), (5.5, 81, 0.5), (6.0, 79, 1.0), (7.0, 77, 1.0),
    (8.0, 79, 1.0), (9.0, 84, 1.5), (10.5, 82, 0.5), (11.0, 81, 0.5), (11.5, 79, 0.5),
    (12.0, 81, 2.5), (14.5, 77, 0.75), (15.25, 74, 0.75),
    (16.0, 79, 1.0), (17.0, 82, 1.0), (18.0, 86, 1.5), (19.5, 84, 0.5),
    (20.0, 82, 1.5), (21.5, 81, 0.5), (22.0, 77, 1.0), (23.0, 74, 0.5), (23.5, 77, 0.5),
    (24.0, 79, 1.0), (25.0, 81, 1.0), (26.0, 84, 1.0), (27.0, 88, 1.0),
    (28.0, 85, 2.0), (30.0, 81, 1.8),
]

FF_BATTLE_B_8BAR = [
    (0.0, 79, 2.0), (2.0, 77, 1.0), (3.0, 74, 1.0),
    (4.0, 76, 1.5), (5.5, 79, 0.5), (6.0, 84, 2.0),
    (8.0, 81, 2.0), (10.0, 77, 1.0), (11.0, 72, 1.0),
    (12.0, 74, 1.5), (13.5, 77, 0.5), (14.0, 82, 2.0),
    (16.0, 83, 1.5), (17.5, 80, 0.5), (18.0, 76, 2.0),
    (20.0, 82, 1.5), (21.5, 81, 0.5), (22.0, 77, 2.0),
    (24.0, 80, 1.5), (25.5, 77, 0.5), (26.0, 74, 1.0), (27.0, 71, 1.0),
    (28.0, 73, 1.5), (29.5, 76, 0.5), (30.0, 81, 1.8),
]

FF_LIFESTREAM_8BAR = [
    (0.0, 69, 1.0), (1.0, 72, 1.0), (2.0, 77, 1.5), (3.5, 76, 0.5),
    (4.0, 74, 2.0), (6.0, 69, 1.0), (7.0, 74, 1.0),
    (8.0, 79, 1.5), (9.5, 77, 0.5), (10.0, 74, 1.0), (11.0, 70, 1.0),
    (12.0, 72, 1.5), (13.5, 79, 1.5), (15.0, 76, 1.0),
    (16.0, 81, 1.5), (17.5, 79, 0.5), (18.0, 76, 1.0), (19.0, 72, 1.0),
    (20.0, 77, 1.5), (21.5, 76, 0.5), (22.0, 74, 1.0), (23.0, 81, 1.0),
    (24.0, 82, 1.5), (25.5, 81, 0.5), (26.0, 79, 1.0), (27.0, 77, 1.0),
    (28.0, 79, 2.0), (30.0, 76, 1.8),
]

FF_MAIN_HYMN_12BAR = [
    (0.0, 74, 1.0), (1.0, 76, 1.0), (2.0, 78, 1.0), (3.0, 81, 1.0),
    (4.0, 83, 1.5), (5.5, 81, 0.5), (6.0, 78, 1.0), (7.0, 74, 1.0),
    (8.0, 79, 1.0), (9.0, 83, 1.0), (10.0, 86, 1.5), (11.5, 83, 0.5),
    (12.0, 81, 2.5), (14.5, 79, 0.5), (15.0, 78, 0.5), (15.5, 76, 0.5),
    (16.0, 78, 1.0), (17.0, 81, 1.0), (18.0, 86, 1.5), (19.5, 85, 0.5),
    (20.0, 82, 1.5), (21.5, 81, 0.5), (22.0, 77, 1.0), (23.0, 74, 1.0),
    (24.0, 84, 1.5), (25.5, 83, 0.5), (26.0, 79, 1.0), (27.0, 76, 1.0),
    (28.0, 81, 1.5), (29.5, 85, 0.5), (30.0, 86, 2.0),
    (32.0, 79, 1.0), (33.0, 83, 1.0), (34.0, 86, 1.0), (35.0, 88, 1.0),
    (36.0, 88, 1.5), (37.5, 86, 0.5), (38.0, 85, 1.0), (39.0, 81, 1.0),
    (40.0, 82, 1.5), (41.5, 86, 1.5), (43.0, 89, 1.0),
    (44.0, 88, 1.5), (45.5, 84, 0.5), (46.0, 86, 1.0), (47.0, 88, 1.0),
]

FF200_BUS_CONFIGS = [
    {"name": "High Strings Bus",       "label": "High Strings & Solos Bus",  "color": [212, 162, 52],  "fader_db": -3.2, "saturate": False, "subharmonic": False},
    {"name": "Low Strings Bus",        "label": "Low Strings Bus",           "color": [174, 104, 38],  "fader_db": -3.4, "saturate": False, "subharmonic": True},
    {"name": "Woodwinds Bus",          "label": "Quadruple Woodwinds Bus",   "color": [58, 168, 138],  "fader_db": -4.0, "saturate": False, "subharmonic": False},
    {"name": "Grand Brass Bus",        "label": "Wagnerian Grand Brass Bus", "color": [214, 148, 36],  "fader_db": -3.0, "saturate": True,  "subharmonic": False},
    {"name": "Crystal Keys Organ Bus", "label": "Crystal Keys & Organ Bus",  "color": [98, 164, 224],  "fader_db": -2.4, "saturate": True,  "subharmonic": False},
    {"name": "Opera Choir Bus",        "label": "80-Voice Opera Choir Bus",  "color": [176, 92, 216],  "fader_db": -3.2, "saturate": True,  "subharmonic": False},
    {"name": "Percussion Bus",         "label": "Symphonic Percussion Bus",  "color": [176, 48, 58],   "fader_db": -2.4, "saturate": True,  "subharmonic": True},
]


def _build_chart():
    c = []
    c += [(k, -2) for k in ["i", "i", "bVI", "bVI", "bVII", "bVII", "iv", "V7"]]
    c += [(k, -2) for k in ["i", "bII", "i", "trit", "bVI", "bII", "bVII", "V7"]]
    c += [(k, 0) for k in ["i", "bVI", "bVII", "i", "iv", "bVI", "bVII", "V7"]]
    c += [(k, 0) for k in ["iv", "bVII", "bIII", "bVI", "II7", "bVI", "trit", "V7"]]
    c += [(k, 0) for k in ["i", "bII", "i", "bII", "bVI", "bVII", "i", "V7"]]
    c += [(k, 0) for k in ["bVI", "bVII", "bIII", "bIII"]]
    c += [(k, 3) for k in ["IMaj", "vi", "IVMaj", "VMaj", "iii", "vi", "IVMaj", "VMaj"]]
    c += [("i", 0), ("V7", 2)]
    c += [(k, 2) for k in ["i", "bII", "bVI", "V7", "i", "bVI", "bVII", "i"]]
    c += [(k, 2) for k in ["iv", "bVII", "bIII", "bVI", "bII", "trit", "V7", "V7"]]
    c += [(k, 4) for k in ["i", "bVI", "bVII", "i", "iv", "bVI", "bVII", "V7"]]
    c += [(k, 4) for k in ["i", "bII", "bVI", "bVII", "iv", "bVI", "trit", "V7"]]
    c += [("bVI", 4), ("bVII", 4), ("bVI", 0), ("VMaj", 0)]
    c += [(k, 0) for k in ["IMaj", "vi", "IVMaj", "VMaj", "IMaj", "bVI", "bVII", "IMaj"]]
    c += [(k, 0) for k in ["IVMaj", "VMaj", "bVI", "bVII"]]
    c += [(k, 0) for k in ["IMaj", "bVI", "bVII", "IMaj", "IMaj", "IMaj"]]
    return c


def compose(out_json: str):
    """Generate the complete 4:00.000 Aeterna Fantasia 200-Piece Final Fantasy Symphony score JSON."""
    rng = random.Random(19970131)
    cm = ConductorMap(SEGMENTS, sample_rate=48000)
    chart = _build_chart()
    assert len(chart) == cm.total_bars
    assert abs(cm.total_seconds - 240.0) < 1e-6

    def mk(*args, **kwargs):
        kwargs.setdefault("rng", rng)
        return OrchTrack(cm, *args, **kwargs)

    # 36 Real Studio-Sampled Sonatina Symphonic Orchestra Sections (200+ Musicians & 80-Voice Opera Choir)
    vln1_leg  = mk("01_violins1_legato_32p.wav",    ["Strings - Performance/1st Violins Sustain.sfz"],  (55, 96), bus="High Strings Bus", display_name="01 Violins I Legato (32p)", color=[248, 200, 74], fader_db=2.6, hall_send_db=-7.5, pan=-0.64, desks=3, pan_spread=0.18, timing_ms=13.0, detune_cents=5.0, vib_rate=5.3, vib_depth=14.0, vib_delay=0.22, hall_tier="front_strings", target_db=-4.8, auto_sustain_loop=True, use_compressor=True, eq_params={"hpf_on": 1.0, "hpf_freq": 175.0, "low_mid_freq": 350.0, "low_mid_gain": -1.5, "high_mid_freq": 3600.0, "high_mid_gain": 1.6, "high_shelf_freq": 9500.0, "high_shelf_gain": 2.4})
    vln1_stac = mk("02_violins1_staccato_32p.wav",  ["Strings - Performance/1st Violins Staccato.sfz"], (55, 96), bus="High Strings Bus", display_name="02 Violins I Staccato (32p)", color=[242, 182, 62], fader_db=2.2, hall_send_db=-9.5, pan=-0.60, desks=3, pan_spread=0.16, timing_ms=5.5, detune_cents=4.0, hall_tier="front_strings", target_db=-5.2, eq_params={"hpf_on": 1.0, "hpf_freq": 190.0, "high_mid_freq": 3200.0, "high_mid_gain": 2.0, "high_shelf_freq": 9500.0, "high_shelf_gain": 1.8})
    vln2_leg  = mk("03_violins2_legato_28p.wav",    ["Strings - Performance/2nd Violins Sustain.sfz"],  (55, 96), bus="High Strings Bus", display_name="03 Violins II Legato (28p)", color=[236, 174, 58], fader_db=-1.6, hall_send_db=-7.5, pan=-0.34, desks=3, pan_spread=0.18, timing_ms=14.0, detune_cents=5.2, vib_rate=5.1, vib_depth=12.0, vib_delay=0.24, hall_tier="front_strings", target_db=-5.2, auto_sustain_loop=True, eq_params={"hpf_on": 1.0, "hpf_freq": 155.0, "low_mid_freq": 340.0, "low_mid_gain": -1.8, "high_mid_freq": 2800.0, "high_mid_gain": -0.6})
    vln2_stac = mk("04_violins2_staccato_28p.wav",  ["Strings - Performance/2nd Violins Staccato.sfz"], (55, 96), bus="High Strings Bus", display_name="04 Violins II Staccato (28p)", color=[226, 158, 52], fader_db=1.6, hall_send_db=-9.5, pan=-0.32, desks=3, pan_spread=0.16, timing_ms=6.0, detune_cents=4.2, hall_tier="front_strings", target_db=-5.5, eq_params={"hpf_on": 1.0, "hpf_freq": 170.0, "high_mid_freq": 2900.0, "high_mid_gain": 1.4})
    vla_leg   = mk("05_violas_legato_24p.wav",      ["Strings - Performance/Violas Sustain.sfz"],       (48, 84), bus="Low Strings Bus", display_name="05 Violas Legato (24p)", color=[216, 144, 48], fader_db=-1.8, hall_send_db=-8.5, pan=0.05, desks=3, pan_spread=0.20, timing_ms=14.0, detune_cents=5.0, vib_rate=4.9, vib_depth=11.0, vib_delay=0.25, hall_tier="front_strings", target_db=-5.2, auto_sustain_loop=True, eq_params={"hpf_on": 1.0, "hpf_freq": 120.0, "low_mid_freq": 290.0, "low_mid_gain": -1.6, "mid_freq": 1100.0, "mid_gain": 0.9})
    vla_stac  = mk("06_violas_staccato_24p.wav",    ["Strings - Performance/Violas Staccato.sfz"],      (48, 84), bus="Low Strings Bus", display_name="06 Violas Staccato (24p)", color=[206, 134, 44], fader_db=1.4, hall_send_db=-10.5, pan=0.08, desks=3, pan_spread=0.18, timing_ms=6.0, detune_cents=4.2, hall_tier="front_strings", target_db=-5.5, eq_params={"hpf_on": 1.0, "hpf_freq": 135.0, "high_mid_freq": 2500.0, "high_mid_gain": 1.5})
    cel_leg   = mk("07_cellos_legato_20p.wav",      ["Strings - Performance/Celli Sustain.sfz"],        (36, 73), bus="Low Strings Bus", display_name="07 Cellos Legato (20p)", color=[196, 120, 40], fader_db=-0.4, hall_send_db=-9.0, pan=0.42, desks=3, pan_spread=0.18, timing_ms=14.0, detune_cents=4.8, vib_rate=4.7, vib_depth=12.0, vib_delay=0.24, hall_tier="front_strings", target_db=-4.8, auto_sustain_loop=True, eq_params={"hpf_on": 1.0, "hpf_freq": 58.0, "low_mid_freq": 260.0, "low_mid_gain": -1.8, "high_mid_freq": 2200.0, "high_mid_gain": 1.2})
    cel_stac  = mk("08_cellos_staccato_20p.wav",    ["Strings - Performance/Celli Staccato.sfz"],       (36, 73), bus="Low Strings Bus", display_name="08 Cellos Staccato (20p)", color=[186, 110, 38], fader_db=2.2, hall_send_db=-11.0, pan=0.44, desks=3, pan_spread=0.16, timing_ms=5.5, detune_cents=3.8, hall_tier="front_strings", target_db=-5.0, eq_params={"hpf_on": 1.0, "hpf_freq": 68.0, "low_mid_freq": 250.0, "low_mid_gain": -1.5, "high_mid_freq": 2400.0, "high_mid_gain": 1.8})
    bas_leg   = mk("09_basses_legato_16p.wav",      ["Strings - Performance/Basses Sustain.sfz"],       (24, 60), bus="Low Strings Bus", display_name="09 Contrabasses Legato (16p)", color=[172, 96, 34], fader_db=-0.6, hall_send_db=-12.5, pan=0.68, desks=2, pan_spread=0.16, timing_ms=13.0, detune_cents=4.2, hall_tier="front_strings", target_db=-4.8, auto_sustain_loop=True, eq_params={"hpf_on": 1.0, "hpf_freq": 28.0, "low_shelf_freq": 72.0, "low_shelf_gain": 3.5, "low_mid_freq": 230.0, "low_mid_gain": -2.4})
    bas_stac  = mk("10_basses_staccato_16p.wav",    ["Strings - Performance/Basses Staccato.sfz"],      (24, 60), bus="Low Strings Bus", display_name="10 Contrabasses Staccato (16p)", color=[162, 88, 32], fader_db=1.0, hall_send_db=-13.5, pan=0.66, desks=2, pan_spread=0.14, timing_ms=5.5, detune_cents=3.5, hall_tier="front_strings", target_db=-5.0, eq_params={"hpf_on": 1.0, "hpf_freq": 32.0, "low_shelf_freq": 75.0, "low_shelf_gain": 3.0, "low_mid_freq": 230.0, "low_mid_gain": -1.8, "high_mid_freq": 1800.0, "high_mid_gain": 1.6})
    str_trem  = mk("11_strings_tremolo.wav",        ["Strings - Performance/1st Violins Tremolo.sfz"],  (55, 96), bus="High Strings Bus", display_name="11 Strings Tremolo", color=[244, 156, 68], fader_db=-1.2, hall_send_db=-6.5, pan=-0.12, desks=2, pan_spread=0.35, timing_ms=12.0, detune_cents=5.0, hall_tier="front_strings", target_db=-5.5, eq_params={"hpf_on": 1.0, "hpf_freq": 220.0, "high_mid_freq": 4500.0, "high_mid_gain": 1.4, "high_shelf_freq": 10000.0, "high_shelf_gain": 1.4})
    solo_vln  = mk("12_solo_violin.wav",            ["Strings - Performance/Violin Solo 1 Sustain.sfz"],(55, 96), bus="High Strings Bus", display_name="12 Concertmaster Solo Violin", color=[255, 226, 118], fader_db=2.8, hall_send_db=-5.5, echo_send_db=-12.0, pan=-0.46, desks=1, timing_ms=4.0, detune_cents=1.5, vib_rate=5.6, vib_depth=18.0, vib_delay=0.18, hall_tier="front_strings", target_db=-5.2, auto_sustain_loop=True, use_compressor=True, eq_params={"hpf_on": 1.0, "hpf_freq": 190.0, "high_mid_freq": 3100.0, "high_mid_gain": 2.0, "high_shelf_freq": 9500.0, "high_shelf_gain": 1.6})
    solo_cel  = mk("13_solo_cello.wav",             ["Strings - Performance/Cello Solo Sustain.sfz"],   (36, 84), bus="High Strings Bus", display_name="13 Principal Solo Cello", color=[252, 194, 96], fader_db=2.6, hall_send_db=-6.0, pan=0.34, desks=1, timing_ms=4.5, detune_cents=1.5, vib_rate=5.0, vib_depth=16.0, vib_delay=0.20, hall_tier="front_strings", target_db=-5.0, auto_sustain_loop=True, use_compressor=True, eq_params={"hpf_on": 1.0, "hpf_freq": 65.0, "low_mid_freq": 270.0, "low_mid_gain": -1.0, "mid_freq": 1200.0, "mid_gain": 1.4, "high_mid_freq": 2800.0, "high_mid_gain": 1.5})

    picc_fl   = mk("14_piccolo_flutes.wav",         [("Woodwinds - Performance/Flutes Sustain (looped).sfz", 0.0), ("Woodwinds - Performance/Piccolo Solo Sustain (looped).sfz", -5.5)], (60, 96), bus="Woodwinds Bus", display_name="14 Piccolo & 4 Flutes", color=[128, 244, 204], fader_db=0.6, hall_send_db=-6.5, pan=-0.26, desks=2, pan_spread=0.14, timing_ms=9.0, detune_cents=4.0, vib_rate=5.4, vib_depth=10.0, vib_delay=0.22, hall_tier="mid_winds_keys", target_db=-6.2, eq_params={"hpf_on": 1.0, "hpf_freq": 250.0, "high_mid_freq": 3600.0, "high_mid_gain": 0.6, "high_shelf_freq": 10000.0, "high_shelf_gain": 1.2})
    eng_horn  = mk("15_cor_anglais_alto_flute.wav", ["Woodwinds - Performance/Cor Anglais Solo Sustain (looped).sfz"], (53, 77), bus="Woodwinds Bus", display_name="15 Cor Anglais (English Horn)", color=[86, 218, 178], fader_db=2.8, hall_send_db=-5.5, pan=0.20, desks=1, timing_ms=5.0, detune_cents=1.2, vib_rate=5.1, vib_depth=13.0, vib_delay=0.22, hall_tier="mid_winds_keys", target_db=-5.8, eq_params={"hpf_on": 1.0, "hpf_freq": 170.0, "mid_freq": 1150.0, "mid_gain": 1.8, "high_mid_freq": 2800.0, "high_mid_gain": 1.0})
    oboes     = mk("16_oboes_4p.wav",               ["Woodwinds - Performance/Oboes Sustain (looped).sfz"], (58, 91), bus="Woodwinds Bus", display_name="16 Oboes (4p)", color=[74, 204, 162], fader_db=0.6, hall_send_db=-6.5, pan=0.14, desks=2, pan_spread=0.12, timing_ms=8.0, detune_cents=3.8, vib_rate=5.2, vib_depth=11.0, vib_delay=0.24, hall_tier="mid_winds_keys", target_db=-6.0, eq_params={"hpf_on": 1.0, "hpf_freq": 220.0, "mid_freq": 1450.0, "mid_gain": 1.2, "high_mid_freq": 3600.0, "high_mid_gain": -0.8})
    clarinets = mk("17_clarinets_4p.wav",           ["Woodwinds - Performance/Clarinets Sustain (looped).sfz"], (50, 89), bus="Woodwinds Bus", display_name="17 Clarinets (4p)", color=[84, 212, 196], fader_db=-1.8, hall_send_db=-7.5, pan=-0.16, desks=2, pan_spread=0.14, timing_ms=8.0, detune_cents=3.6, hall_tier="mid_winds_keys", target_db=-6.2, eq_params={"hpf_on": 1.0, "hpf_freq": 160.0, "low_mid_freq": 320.0, "low_mid_gain": -1.4})
    b_clar    = mk("18_bass_clarinet.wav",          ["Woodwinds - Performance/Bass Clarinet Solo Sustain (looped).sfz"], (38, 74), bus="Woodwinds Bus", display_name="18 Bass Clarinet", color=[62, 184, 172], fader_db=-3.5, hall_send_db=-9.0, pan=-0.22, desks=1, timing_ms=6.0, detune_cents=1.5, hall_tier="mid_winds_keys", target_db=-6.0, eq_params={"hpf_on": 1.0, "hpf_freq": 85.0, "low_mid_freq": 260.0, "low_mid_gain": -1.8})
    bassoons  = mk("19_bassoons_contrabassoon.wav", [("Woodwinds - Performance/Bassoons Sustain (looped).sfz", 0.0), ("Woodwinds - Performance/Contrabassoon Solo Sustain (looped).sfz", -1.5)], (34, 58), bus="Woodwinds Bus", display_name="19 Bassoons & Contrabassoon", color=[48, 158, 144], fader_db=-2.0, hall_send_db=-10.0, pan=0.28, desks=2, pan_spread=0.14, timing_ms=9.0, detune_cents=3.8, hall_tier="mid_winds_keys", target_db=-5.5, eq_params={"hpf_on": 1.0, "hpf_freq": 48.0, "low_mid_freq": 240.0, "low_mid_gain": -2.0, "mid_freq": 1100.0, "mid_gain": 1.2})

    horns_hero = mk("20_french_horns_8p_heroic.wav", ["Brass - Performance/Horns Marcato.sfz"], (40, 77), bus="Grand Brass Bus", display_name="20 French Horns Heroic (8p)", color=[254, 198, 44], fader_db=3.2, hall_send_db=-6.0, pan=-0.38, desks=2, pan_spread=0.22, timing_ms=10.0, detune_cents=4.5, hall_tier="rear_brass_perc", target_db=-4.5, use_compressor=True, eq_params={"hpf_on": 1.0, "hpf_freq": 80.0, "low_mid_freq": 280.0, "low_mid_gain": -1.4, "mid_freq": 1050.0, "mid_gain": 1.8, "high_mid_freq": 2800.0, "high_mid_gain": 1.2})
    horns_sus  = mk("21_french_horns_8p_sustain.wav",["Brass - Performance/Horns Sustain.sfz"], (40, 77), bus="Grand Brass Bus", display_name="21 French Horns Sustain (8p)", color=[240, 180, 42], fader_db=-2.4, hall_send_db=-6.5, pan=-0.30, desks=2, pan_spread=0.24, timing_ms=14.0, detune_cents=5.0, hall_tier="rear_brass_perc", target_db=-5.0, eq_params={"hpf_on": 1.0, "hpf_freq": 85.0, "low_mid_freq": 290.0, "low_mid_gain": -1.8})
    trumpets   = mk("22_trumpets_6p_fanfare.wav",    ["Brass - Performance/Trumpets Marcato (looped).sfz"], (52, 88), bus="Grand Brass Bus", display_name="22 Orchestral Trumpets (6p)", color=[255, 222, 82], fader_db=2.2, hall_send_db=-6.5, pan=0.22, desks=2, pan_spread=0.20, timing_ms=9.0, detune_cents=4.2, hall_tier="rear_brass_perc", target_db=-4.8, use_compressor=True, eq_params={"hpf_on": 1.0, "hpf_freq": 175.0, "high_mid_freq": 2700.0, "high_mid_gain": 1.4, "high_shelf_freq": 9000.0, "high_shelf_gain": 1.2})
    trombones  = mk("23_trombones_6p_power.wav",     ["Brass - Performance/Trombones Marcato (looped).sfz"], (40, 77), bus="Grand Brass Bus", display_name="23 Tenor Trombones (6p)", color=[230, 152, 40], fader_db=1.4, hall_send_db=-7.5, pan=0.46, desks=2, pan_spread=0.20, timing_ms=10.0, detune_cents=4.5, hall_tier="rear_brass_perc", target_db=-4.6, eq_params={"hpf_on": 1.0, "hpf_freq": 65.0, "low_mid_freq": 260.0, "low_mid_gain": -1.8, "mid_freq": 950.0, "mid_gain": 1.4})
    bass_trb   = mk("24_bass_trombone_cimbasso.wav", ["Brass - Performance/Bass Trombone Solo Sustain (looped).sfz"], (28, 67), bus="Grand Brass Bus", display_name="24 Bass Trombones", color=[208, 134, 36], fader_db=-1.6, hall_send_db=-9.5, pan=0.56, desks=2, pan_spread=0.16, timing_ms=11.0, detune_cents=4.0, hall_tier="rear_brass_perc", target_db=-4.8, eq_params={"hpf_on": 1.0, "hpf_freq": 42.0, "low_mid_freq": 240.0, "low_mid_gain": -2.2, "mid_freq": 800.0, "mid_gain": 1.2})
    tubas      = mk("25_concert_tubas_2p.wav",       ["Brass - Performance/Tuba Sustain (looped).sfz"], (28, 62), bus="Grand Brass Bus", display_name="25 Concert Tubas (2p)", color=[186, 116, 32], fader_db=-1.8, hall_send_db=-11.5, pan=0.66, desks=2, pan_spread=0.14, timing_ms=12.0, detune_cents=3.5, hall_tier="rear_brass_perc", target_db=-4.6, eq_params={"hpf_on": 1.0, "hpf_freq": 28.0, "low_shelf_freq": 72.0, "low_shelf_gain": 3.2, "low_mid_freq": 240.0, "low_mid_gain": -2.6})

    piano = mk("26_splendid_grand_piano.wav", ["Grand Piano/Grand Piano.sfz"], (21, 108), bus="Crystal Keys Organ Bus", display_name="26 Splendid Concert Grand Piano", color=[118, 194, 255], fader_db=2.8, hall_send_db=-7.0, pan=-0.16, desks=1, timing_ms=3.5, detune_cents=0.5, hall_tier="stage_spotlight", target_db=-5.0, release_override=0.75, veltrack_override=85.0, use_compressor=True, eq_params={"hpf_on": 1.0, "hpf_freq": 55.0, "low_mid_freq": 270.0, "low_mid_gain": -1.6, "high_mid_freq": 3000.0, "high_mid_gain": 1.6, "high_shelf_freq": 9500.0, "high_shelf_gain": 1.8})
    harps = mk("27_dual_concert_harps.wav",   ["Concert Harp.sfz"], (36, 96), bus="Crystal Keys Organ Bus", display_name="27 Dual Concert Harps (Prelude)", color=[78, 226, 248], fader_db=3.6, hall_send_db=-5.5, echo_send_db=-8.5, pan=-0.52, desks=2, pan_spread=0.26, timing_ms=7.0, detune_cents=2.5, hall_tier="mid_winds_keys", target_db=-5.4, eq_params={"hpf_on": 1.0, "hpf_freq": 105.0, "high_mid_freq": 3600.0, "high_mid_gain": 2.0, "high_shelf_freq": 9000.0, "high_shelf_gain": 2.4})
    celes = mk("28_crystal_celesta.wav",      ["Percussion/Celeste.sfz"], (60, 108), bus="Crystal Keys Organ Bus", display_name="28 Crystal Celesta", color=[146, 240, 255], fader_db=2.2, hall_send_db=-5.0, echo_send_db=-7.5, pan=0.30, desks=1, timing_ms=4.0, detune_cents=1.0, hall_tier="mid_winds_keys", target_db=-6.0, release_override=1.8, eq_params={"hpf_on": 1.0, "hpf_freq": 260.0, "high_mid_freq": 4200.0, "high_mid_gain": 1.6, "high_shelf_freq": 9000.0, "high_shelf_gain": 2.5})
    organ = mk("29_cathedral_pipe_organ.wav", [("Organ/Pedal - Bourdon 16ft.sfz", -2.0), ("Organ/Great - Bourdon 16ft.sfz", -3.0), ("Organ/Great - Open Diapason 8ft.sfz", 0.0), ("Organ/Great - Principal 4ft.sfz", -2.5), ("Organ/Great - Fifteenth 2ft.sfz", -5.5)], (36, 91), bus="Crystal Keys Organ Bus", display_name="29 Cathedral Pipe Organ (5-Rank)", color=[164, 88, 246], fader_db=-4.6, hall_send_db=-5.5, pan=0.0, desks=1, timing_ms=4.0, detune_cents=1.0, hall_tier="cathedral_loft", target_db=-4.4, release_override=0.85, eq_params={"hpf_on": 1.0, "hpf_freq": 34.0, "low_shelf_freq": 68.0, "low_shelf_gain": 2.4, "low_mid_freq": 240.0, "low_mid_gain": -3.0, "high_mid_freq": 3400.0, "high_mid_gain": 1.2, "high_shelf_freq": 9500.0, "high_shelf_gain": 1.4})

    choir_m = mk("30_male_opera_choir_40v.wav",      ["Chorus - Performance/Large Chorus.sfz"], (43, 66), bus="Opera Choir Bus", display_name="30 Male Opera Choir (40 Voices)", color=[182, 108, 244], fader_db=-0.8, hall_send_db=-4.5, pan=0.24, desks=2, pan_spread=0.38, timing_ms=22.0, detune_cents=6.0, vib_rate=5.0, vib_depth=11.0, vib_delay=0.30, hall_tier="cathedral_loft", target_db=-4.8, eq_params={"hpf_on": 1.0, "hpf_freq": 110.0, "low_mid_freq": 290.0, "low_mid_gain": -1.8, "mid_freq": 1350.0, "mid_gain": 1.4, "high_mid_freq": 2900.0, "high_mid_gain": 1.6})
    choir_f = mk("31_female_opera_choir_40v.wav",    ["Chorus - Performance/Large Chorus.sfz"], (67, 84), bus="Opera Choir Bus", display_name="31 Female Opera Choir (40 Voices)", color=[218, 118, 248], fader_db=-0.6, hall_send_db=-4.5, pan=-0.24, desks=2, pan_spread=0.38, timing_ms=22.0, detune_cents=6.0, vib_rate=5.4, vib_depth=13.0, vib_delay=0.28, hall_tier="cathedral_loft", target_db=-4.8, eq_params={"hpf_on": 1.0, "hpf_freq": 180.0, "low_mid_freq": 360.0, "low_mid_gain": -1.4, "high_mid_freq": 3300.0, "high_mid_gain": 1.8, "high_shelf_freq": 9000.0, "high_shelf_gain": 2.4})
    choir_s = mk("32_staccato_latin_choir_hits.wav", ["Chorus - Performance/Mixed Chorus.sfz"], (43, 84), bus="Opera Choir Bus", display_name="32 Staccato Latin Choir (80v)", color=[238, 96, 212], fader_db=3.4, hall_send_db=-5.5, pan=0.0, desks=2, pan_spread=0.45, timing_ms=11.0, detune_cents=5.0, hall_tier="cathedral_loft", target_db=-4.6, attack_override=0.055, release_override=0.36, offset_override=55000, veltrack_override=70.0, use_compressor=True, eq_params={"hpf_on": 1.0, "hpf_freq": 140.0, "low_mid_freq": 310.0, "low_mid_gain": -1.8, "high_mid_freq": 3100.0, "high_mid_gain": 2.4})

    timp  = mk("33_concert_timpani_rolls.wav",      ["Percussion/Timpani.sfz"], (36, 96), bus="Percussion Bus", display_name="33 Concert Timpani & Rolls", color=[218, 60, 72], fader_db=1.4, hall_send_db=-9.0, pan=-0.28, desks=1, timing_ms=3.5, detune_cents=0.5, hall_tier="rear_brass_perc", target_db=-4.2, use_compressor=True, eq_params={"hpf_on": 1.0, "hpf_freq": 30.0, "low_shelf_freq": 72.0, "low_shelf_gain": 3.8, "low_mid_freq": 250.0, "low_mid_gain": -2.2, "high_mid_freq": 2400.0, "high_mid_gain": 1.5})
    drums = mk("34_gran_cassa_military_snare.wav",  ["Percussion/Bass Drum & Snare.sfz"], (48, 50), bus="Percussion Bus", display_name="34 Gran Cassa & Military Snare", color=[238, 84, 78], fader_db=1.8, hall_send_db=-9.5, pan=0.36, desks=2, pan_spread=0.22, timing_ms=5.0, detune_cents=0.0, hall_tier="rear_brass_perc", target_db=-4.0, use_compressor=True, eq_params={"hpf_on": 1.0, "hpf_freq": 28.0, "low_shelf_freq": 66.0, "low_shelf_gain": 3.6, "low_mid_freq": 260.0, "low_mid_gain": -1.8, "high_mid_freq": 3800.0, "high_mid_gain": 1.8})
    cymb  = mk("35_piatti_cymbals_tamtam_gong.wav", ["Percussion/Cymbals & Tamtam.sfz"], (48, 60), bus="Percussion Bus", display_name="35 Piatti Cymbals & Tam-Tam Gong", color=[248, 138, 96], fader_db=2.4, hall_send_db=-5.5, pan=-0.06, desks=1, timing_ms=4.0, detune_cents=0.0, hall_tier="rear_brass_perc", target_db=-4.4, eq_params={"hpf_on": 1.0, "hpf_freq": 120.0, "high_mid_freq": 4500.0, "high_mid_gain": 1.5, "high_shelf_freq": 9500.0, "high_shelf_gain": 2.6})
    chime = mk("36_cathedral_chimes.wav",           ["Percussion/Chimes.sfz"], (48, 84), bus="Percussion Bus", display_name="36 Cathedral Chimes", color=[246, 170, 124], fader_db=2.2, hall_send_db=-4.5, echo_send_db=-9.0, pan=0.54, desks=1, timing_ms=4.0, detune_cents=0.5, hall_tier="cathedral_loft", target_db=-5.0, eq_params={"hpf_on": 1.0, "hpf_freq": 185.0, "high_mid_freq": 3600.0, "high_mid_gain": 1.6})

    all_tracks = [
        vln1_leg, vln1_stac, vln2_leg, vln2_stac, vla_leg, vla_stac,
        cel_leg, cel_stac, bas_leg, bas_stac, str_trem, solo_vln, solo_cel,
        picc_fl, eng_horn, oboes, clarinets, b_clar, bassoons,
        horns_hero, horns_sus, trumpets, trombones, bass_trb, tubas,
        piano, harps, celes, organ,
        choir_m, choir_f, choir_s,
        timp, drums, cymb, chime,
    ]

    for t in all_tracks:
        for beat, c1, c11 in [
            (0.0, 58, 76), (32.0, 82, 92), (58.0, 118, 120), (64.0, 114, 118),
            (172.0, 62, 82), (176.0, 56, 78), (208.0, 74, 88), (214.0, 124, 125),
            (216.0, 120, 122), (280.0, 127, 127), (360.0, 118, 122), (408.0, 124, 125),
            (424.0, 88, 94), (431.5, 42, 48),
        ]:
            t.dyn(beat, c1, c11)

    for bar in range(cm.total_bars):
        ck, tr = chart[bar]
        r0, v0, p0, a0 = FF_CHORDS[ck]
        root, voic, p4, a6 = r0 + tr, [m + tr for m in v0], [m + tr for m in p0], [m + tr for m in a0]
        b0 = bar * 4.0

        t_hit = root
        while t_hit < 36: t_hit += 12
        while t_hit > 48: t_hit -= 12
        t_roll, t_cresc = t_hit + 24, t_hit + 48

        if bar < 8:  # I. Prelude of the Crystal
            up = [p4[0], p4[1], p4[2], p4[3], p4[0]+12, p4[1]+12, p4[2]+12, p4[3]+12,
                  p4[0]+24, p4[1]+24, p4[2]+24, p4[1]+24, p4[0]+24, p4[3]+12, p4[2]+12, p4[1]+12]
            for s in range(16):
                vh = 74 + int(16 * math.sin(s * math.pi / 15.0))
                harps.note(up[s], b0 + s * 0.25, 1.4, vh, jitter_ms=4.0)
                if s % 2 == 0:
                    celes.note(up[s] + 12, b0 + s * 0.25, 1.8, vh - 14, jitter_ms=5.0)
            piano.note(root, b0, 3.9, 70, jitter_ms=4.0)
            piano.note(root + 12, b0, 3.9, 66, jitter_ms=5.0)
            piano.note(voic[2] + 12, b0 + 2.0, 2.0, 60, jitter_ms=6.0)
            if bar >= 2:
                for st, lo_v, pk_v, hi_v in [(vln1_leg, 48, 72, 54), (vln2_leg, 44, 68, 50), (vla_leg, 44, 66, 48), (cel_leg, 46, 70, 52), (bas_leg, 44, 64, 48)]:
                    st.swell(b0, 4.0, lo_v, pk_v, hi_v, steps=6)
                vln1_leg.note(voic[4] + 12, b0, 4.08, 66)
                vln2_leg.note(voic[3], b0, 4.08, 62)
                vla_leg.note(voic[2], b0, 4.08, 60)
                cel_leg.note(voic[0], b0, 4.08, 64)
                bas_leg.note(root, b0, 4.08, 62)
            if bar >= 4:
                choir_f.swell(b0, 4.0, 42, 68, 48, steps=6)
                choir_f.note(voic[4] + 12, b0, 4.1, 66)
                choir_f.note(voic[3] + 12, b0, 4.1, 60)

        elif bar < 16:  # II. Omen: Requiem of the Fallen Star
            prog = (bar - 8) / 8.0
            dv = int(76 + 46 * prog)
            if bar in (8, 12):
                cymb.note(57 if bar == 8 else 59, b0, 6.0, 108, exact_pitch=True)
                chime.note(root + 24, b0, 4.0, 104)
                drums.note(48, b0, 2.0, 106, exact_pitch=True)
            str_trem.swell(b0, 4.0, dv - 16, min(127, dv + 8), dv - 8, steps=6)
            str_trem.note(voic[4] + 12, b0, 4.05, dv)
            bas_leg.swell(b0, 4.0, dv - 10, min(127, dv + 6), dv - 6, steps=6)
            bas_leg.note(root, b0, 4.05, dv)
            cel_leg.note(root + 12, b0, 4.05, dv)
            bassoons.note(root, b0, 3.95, dv - 6)
            b_clar.note(voic[1], b0, 3.95, dv - 10)
            organ.note(root, b0, 3.9, dv - 8)
            for m in voic[1:4]:
                organ.note(m, b0, 3.9, dv - 14)
            horns_sus.swell(b0, 4.0, dv - 18, min(127, dv + 8), dv - 10, steps=6)
            horns_sus.note(voic[1], b0, 3.95, dv)
            horns_sus.note(voic[2], b0, 3.95, dv - 4)
            bass_trb.note(root, b0, 3.8, dv - 4)
            tubas.note(root, b0, 3.8, dv - 2)
            choir_m.swell(b0, 4.0, dv - 12, min(127, dv + 10), dv - 8, steps=8)
            choir_m.note(root + 12, b0, 4.05, dv)
            choir_m.note(voic[2], b0, 4.05, dv - 4)
            if bar >= 12:
                choir_f.swell(b0, 4.0, dv - 10, min(127, dv + 12), dv, steps=8)
                choir_f.note(voic[4] + 12, b0, 4.05, dv)
                choir_f.note(voic[3] + 12, b0, 4.05, dv - 6)
            if bar < 14:
                timp.note(t_hit, b0, 1.8, 92 + int(20 * prog), exact_pitch=True)
                timp.note(t_hit, b0 + 2.0, 1.5, 84 + int(20 * prog), exact_pitch=True)
            elif bar == 14:
                timp.note(t_roll, b0, 4.0, 102, exact_pitch=True)
                drums.note(50, b0, 3.9, 96, exact_pitch=True)
            elif bar == 15:
                timp.note(t_cresc, b0, 3.95, 124, exact_pitch=True)
                cymb.note(48, b0, 3.95, 122, exact_pitch=True)
                drums.note(50, b0, 3.95, 118, exact_pitch=True)
                add_harp_glissando(harps, [48, 50, 51, 53, 55, 56, 59, 60, 62, 63, 65, 67, 68, 71, 72, 74, 77, 81, 86], b0 + 1.8, 2.1, 86)

        elif bar < 44:  # III. Wings of the Apocalypse
            is_bridge, is_owa = (bar >= 40), (32 <= bar < 40)
            if bar in (16, 24, 32, 40):
                cymb.note(55, b0, 3.5, 124 if bar in (16, 32) else 110, exact_pitch=True)
                if bar in (16, 32):
                    cymb.note(57, b0 + 0.02, 5.0, 114, exact_pitch=True)
                drums.note(48, b0, 1.8, 122, exact_pitch=True)
            if not is_bridge:
                pat = [118, 82, 92, 114, 80, 92, 116, 88] if is_owa else [114, 78, 96, 80, 110, 78, 96, 84]
                for s in range(8):
                    v = pat[s]
                    bas_stac.note(root, b0 + s * 0.5, 0.32, v, jitter_ms=3.0)
                    cel_stac.note(a6[s % 4], b0 + s * 0.5, 0.32, v, jitter_ms=3.0)
                    vla_stac.note(voic[1 + (s % 3)], b0 + s * 0.5, 0.30, v - 6, jitter_ms=3.5)
                    vln2_stac.note(voic[2 + (s % 2)], b0 + s * 0.5, 0.28, v - 8, jitter_ms=3.5)
                    if is_owa or (24 <= bar < 32):
                        vln1_stac.note(voic[4] + 12, b0 + s * 0.5, 0.25, v - 4, jitter_ms=3.0)
                        if s in (3, 7):
                            vln1_stac.note(voic[3] + 12, b0 + s * 0.5 + 0.25, 0.20, v - 14, jitter_ms=2.5)
                bas_leg.note(root, b0, 3.9, 106)
                cel_leg.note(voic[0], b0, 3.9, 104)
                vla_leg.note(voic[1], b0, 3.9, 98)
                vln2_leg.note(voic[2], b0, 3.9, 102)
                if bar >= 24:
                    str_trem.note(voic[4] + 12, b0, 3.98, 108)
                bassoons.note(root, b0, 1.8, 104)
                bassoons.note(root, b0 + 2.0, 1.8, 100)
                b_clar.note(voic[1], b0, 3.8, 94)
                for s in range(4):
                    clarinets.note(a6[s % 6], b0 + s, 0.85, 92 if s % 2 == 0 else 76, jitter_ms=4.0)
                tubas.note(root, b0, 1.85, 114)
                bass_trb.note(root, b0, 1.75, 114)
                trombones.note(voic[1], b0, 1.6, 112)
                trombones.note(voic[2], b0, 1.6, 108)
                if is_owa:
                    for off, dur, v in [(1.5, 0.45, 122), (3.0, 0.85, 124)]:
                        trombones.note(voic[1], b0 + off, dur, v)
                        trombones.note(voic[2], b0 + off, dur, v)
                    bass_trb.note(root, b0 + 3.0, 0.85, 122)
                    tubas.note(root, b0 + 3.0, 0.85, 120)
                    for bo, dur, v in [(0.0, 0.45, 124), (1.0, 0.45, 118), (1.5, 0.45, 126), (3.0, 0.80, 127)]:
                        choir_s.note(root + 12, b0 + bo, dur, v)
                        choir_s.note(voic[2], b0 + bo, dur, v - 4)
                        choir_s.note(voic[4] + 12, b0 + bo, dur, v - 2)
                    organ.note(root, b0, 3.85, 116)
                    for m in voic[1:4]:
                        organ.note(m, b0, 3.85, 110)
                else:
                    trombones.note(voic[1], b0 + 2.0, 0.9, 106)
                    trombones.note(voic[2], b0 + 2.0, 0.9, 102)
                    if bar >= 24:
                        choir_m.swell(b0, 4.0, 86, 118, 94, steps=6)
                        choir_f.swell(b0, 4.0, 88, 120, 96, steps=6)
                        choir_m.note(root + 12, b0, 4.05, 112)
                        choir_m.note(voic[2], b0, 4.05, 106)
                        choir_f.note(voic[4] + 12, b0, 4.05, 114)
                        choir_f.note(voic[3] + 12, b0, 4.05, 108)
                piano.note(root, b0, 0.55, 108)
                piano.note(root + 12, b0, 0.55, 110)
                piano.note(root + 12, b0 + 2.0, 0.55, 102)
                for off, dur, v in [(0.0, 0.7, 118), (1.5, 0.5, 102), (2.0, 0.7, 110), (3.0, 0.5, 106), (3.5, 0.4, 114)]:
                    timp.note(t_hit, b0 + off, dur, v, exact_pitch=True)
                drums.note(48, b0, 0.8, 114, exact_pitch=True)
                drums.note(48, b0 + 2.0, 0.8, 106, exact_pitch=True)
                for off, sv in [(0.0, 86), (1.0, 110), (1.5, 82), (2.0, 94), (3.0, 116), (3.5, 92)]:
                    drums.note(49, b0 + off, 0.25, sv, exact_pitch=True)
                if bar in (23, 31, 39):
                    timp.note(t_roll, b0 + 2.0, 1.95, 122, exact_pitch=True)
                    drums.note(50, b0 + 2.0, 1.95, 118, exact_pitch=True)
                    cymb.note(50, b0 + 2.0, 1.95, 114, exact_pitch=True)
            else:
                dec = (bar - 40) * 10
                vln1_leg.note(voic[4] + 12, b0, 4.05, 102 - dec)
                vln2_leg.note(voic[3], b0, 4.05, 96 - dec)
                cel_leg.note(voic[0], b0, 4.05, 98 - dec)
                bas_leg.note(root, b0, 4.05, 94 - dec)
                horns_sus.note(voic[2], b0, 3.9, 98 - (bar - 40) * 12)
                choir_f.note(voic[4] + 12, b0, 4.05, 96 - (bar - 40) * 12)
                if bar == 43:
                    add_harp_glissando(harps, [81, 79, 77, 74, 72, 69, 67, 65, 62, 60, 57, 53], b0 + 0.5, 3.1, 80)

        elif bar < 54:  # IV. Promise of the Lifestream
            if bar < 52:
                pat = [root, root + 12, voic[1], voic[2], voic[3], voic[2], voic[1], voic[2]]
                for s in range(8):
                    piano.note(pat[s], b0 + s * 0.5, 1.25 if s == 0 else 0.85, 76 if s == 0 else 62, jitter_ms=6.0)
                for s in range(4):
                    harps.note(p4[s] + 12, b0 + s, 1.8, 72, jitter_ms=5.0)
                if bar % 2 == 0:
                    celes.note(voic[4] + 12, b0, 2.2, 62, jitter_ms=6.0)
                vln2_leg.swell(b0, 4.0, 46, 72, 52, steps=6)
                vla_leg.swell(b0, 4.0, 46, 70, 50, steps=6)
                cel_leg.swell(b0, 4.0, 48, 74, 54, steps=6)
                bas_leg.note(root, b0, 4.08, 62)
                cel_leg.note(voic[0], b0, 4.08, 68)
                vla_leg.note(voic[1], b0, 4.08, 64)
                vln2_leg.note(voic[2], b0, 4.08, 66)
                clarinets.note(voic[2], b0, 3.9, 64)
                if bar >= 48:
                    vln1_leg.swell(b0, 4.0, 52, 82, 60, steps=6)
                    vln1_leg.note(voic[4] + 12, b0, 4.08, 76)
                    choir_f.swell(b0, 4.0, 48, 78, 56, steps=6)
                    choir_f.note(voic[4] + 12, b0, 4.1, 74)
                    choir_f.note(voic[3] + 12, b0, 4.1, 68)
                    horns_sus.note(voic[1], b0, 3.9, 68)
            else:
                cymb.note(59 if bar == 52 else 48, b0, 3.95, 118, exact_pitch=True)
                if bar == 52:
                    chime.note(62, b0, 4.5, 116)
                    timp.note(t_roll, b0, 4.0, 114, exact_pitch=True)
                    drums.note(50, b0, 3.95, 108, exact_pitch=True)
                else:
                    timp.note(t_cresc, b0, 3.95, 127, exact_pitch=True)
                    drums.note(50, b0, 3.95, 124, exact_pitch=True)
                    add_harp_glissando(harps, [52, 54, 55, 57, 59, 60, 63, 64, 66, 67, 69, 71, 72, 75, 76, 79, 83, 88], b0 + 1.8, 2.1, 92)
                organ.note(root, b0, 3.95, 120)
                for m in voic[1:5]:
                    organ.note(m, b0, 3.95, 114)
                str_trem.note(voic[4] + 12, b0, 3.98, 118)
                trombones.note(voic[1], b0, 3.9, 116)
                bass_trb.note(root, b0, 3.9, 118)
                tubas.note(root, b0, 3.9, 118)
                choir_m.note(root + 12, b0, 4.0, 120)
                choir_f.note(voic[4] + 12, b0, 4.0, 120)

        elif bar < 90:  # V. Apotheosis (Em -> F#m)
            is_fs = bar >= 70
            vp = 124 if is_fs else 116
            if bar in (54, 62, 70, 78, 86):
                cymb.note(55, b0, 3.8, 126, exact_pitch=True)
                if bar in (54, 70, 86):
                    cymb.note(60 if bar == 70 else 57, b0 + 0.02, 5.5, 122, exact_pitch=True)
                    chime.note(root + 24, b0, 4.5, 118)
                drums.note(48, b0, 2.0, 126, exact_pitch=True)
            for s in range(8):
                acc = [124, 86, 102, 118, 86, 100, 120, 96][s]
                bas_stac.note(root, b0 + s * 0.5, 0.30, acc, jitter_ms=2.8)
                cel_stac.note(a6[s % 4], b0 + s * 0.5, 0.30, acc, jitter_ms=2.8)
                vla_stac.note(voic[1 + (s % 3)], b0 + s * 0.5, 0.28, acc - 4, jitter_ms=3.0)
                vln2_stac.note(voic[2 + (s % 2)], b0 + s * 0.5, 0.26, acc - 6, jitter_ms=3.0)
                if is_fs or bar % 2 == 1:
                    vln1_stac.note(voic[4] + 12, b0 + s * 0.5, 0.24, acc - 4, jitter_ms=2.8)
                clarinets.note(a6[s % 6] + 12, b0 + s * 0.5, 0.40, 104 if s % 2 == 0 else 82, jitter_ms=3.5)
            bas_leg.note(root, b0, 3.95, vp)
            cel_leg.note(voic[0], b0, 3.95, vp)
            vla_leg.note(voic[1], b0, 3.95, vp - 4)
            vln2_leg.note(voic[2], b0, 3.95, vp - 2)
            str_trem.note(voic[4] + 12, b0, 3.98, vp)
            bassoons.note(root, b0, 3.9, vp - 4)
            b_clar.note(voic[1], b0, 3.9, vp - 8)
            tubas.note(root, b0, 1.85, vp)
            tubas.note(root, b0 + 2.0, 1.85, vp - 4)
            bass_trb.note(root, b0, 1.8, vp)
            bass_trb.note(root, b0 + 2.0, 1.8, vp - 4)
            trombones.note(voic[1], b0, 1.4, vp)
            trombones.note(voic[2], b0, 1.4, vp - 2)
            trombones.note(voic[1], b0 + 2.0, 0.9, vp)
            trombones.note(voic[2], b0 + 2.0, 0.9, vp - 2)
            trombones.note(voic[2], b0 + 3.0, 0.8, vp)
            horns_sus.note(voic[1], b0, 3.9, vp - 6)
            organ.note(root, b0, 3.9, vp)
            for m in voic[1:4]:
                organ.note(m, b0, 3.9, vp - 6)
            if is_fs:
                organ.note(voic[4] + 12, b0, 3.9, vp - 10)
            piano.note(root, b0, 0.5, 114)
            piano.note(root + 12, b0, 0.5, 116)
            piano.note(root + 12, b0 + 2.0, 0.5, 110)
            choir_m.swell(b0, 4.0, vp - 20, min(127, vp + 3), vp - 12, steps=6)
            choir_f.swell(b0, 4.0, vp - 18, min(127, vp + 3), vp - 10, steps=6)
            choir_m.note(root + 12, b0, 4.05, vp)
            choir_m.note(voic[2], b0, 4.05, vp - 4)
            choir_f.note(voic[4] + 12, b0, 4.05, vp)
            choir_f.note(voic[3] + 12, b0, 4.05, vp - 4)
            if bar % 2 == 0 or bar >= 78:
                for bo, dur in [(0.0, 0.45), (1.5, 0.45), (3.0, 0.80)]:
                    choir_s.note(root + 12, b0 + bo, dur, vp)
                    choir_s.note(voic[4] + 12, b0 + bo, dur, vp - 2)
            if bar in (69, 89):
                timp.note(t_cresc, b0, 3.95, 127, exact_pitch=True)
                drums.note(50, b0, 3.95, 126, exact_pitch=True)
                cymb.note(48, b0, 3.95, 124, exact_pitch=True)
                sc = [50, 52, 54, 57, 59, 62, 64, 66, 69, 71, 74, 76, 78, 81, 83, 86, 90] if bar == 89 else [54, 56, 57, 59, 61, 62, 65, 66, 68, 69, 71, 73, 74, 77, 78, 81, 85]
                add_harp_glissando(harps, sc, b0 + 1.5, 2.4, 94)
            else:
                for off, dur, v in [(0.0, 0.65, 122), (1.5, 0.45, 108), (2.0, 0.65, 116), (3.0, 0.45, 112), (3.5, 0.40, 120)]:
                    timp.note(t_hit, b0 + off, dur, v, exact_pitch=True)
                drums.note(48, b0, 0.8, 120, exact_pitch=True)
                drums.note(48, b0 + 2.0, 0.8, 114, exact_pitch=True)
                for off, sv in [(0.0, 94), (0.5, 76), (1.0, 116), (1.5, 88), (2.0, 100), (2.5, 84), (3.0, 122), (3.5, 98)]:
                    drums.note(49, b0 + off, 0.25, sv, exact_pitch=True)

        else:  # VI. Crystal Fanfare & Eternal Dawn (D Major)
            if bar < 105:
                up = [p4[0], p4[1], p4[2], p4[3], p4[0]+12, p4[1]+12, p4[2]+12, p4[3]+12,
                      p4[0]+24, p4[1]+24, p4[2]+24, p4[1]+24, p4[0]+24, p4[3]+12, p4[2]+12, p4[1]+12]
                for s in range(16):
                    harps.note(up[s], b0 + s * 0.25, 1.4, 92 + int(16 * math.sin(s * math.pi / 15.0)), jitter_ms=3.0)
                    if s % 2 == 0:
                        celes.note(up[s] + 12, b0 + s * 0.25, 1.8, 84, jitter_ms=4.0)
                piano.note(root, b0, 3.9, 102)
                for m in voic[1:4]:
                    piano.note(m, b0, 3.9, 94)
            if bar in (90, 98, 102, 105):
                cymb.note(55, b0, 4.5, 124, exact_pitch=True)
                chime.note(62 if bar != 98 else 67, b0, 5.5, 118)
                drums.note(48, b0, 2.5, 120, exact_pitch=True)
                timp.note(t_hit, b0, 2.5, 122, exact_pitch=True)
                if bar == 105:
                    cymb.note(57, b0 + 0.03, 7.0, 120, exact_pitch=True)
            if bar < 105:
                vf = 122 if bar >= 102 else 116
                bas_leg.note(root, b0, 4.05, vf)
                cel_leg.note(voic[0], b0, 4.05, vf)
                vla_leg.note(voic[1], b0, 4.05, vf - 4)
                vln2_leg.note(voic[2], b0, 4.05, vf - 2)
                str_trem.note(voic[4] + 12, b0, 4.05, vf - 6)
                bassoons.note(root, b0, 4.0, vf - 6)
                clarinets.note(voic[2], b0, 4.0, vf - 8)
                oboes.note(voic[3], b0, 4.0, vf - 6)
                tubas.note(root, b0, 3.95, vf)
                bass_trb.note(root, b0, 3.95, vf - 2)
                trombones.note(voic[1], b0, 3.95, vf - 2)
                trombones.note(voic[2], b0, 3.95, vf - 4)
                horns_sus.note(voic[1], b0, 4.0, vf - 4)
                organ.note(root, b0, 4.0, vf - 2)
                for m in voic[1:5]:
                    organ.note(m, b0, 4.0, vf - 8)
                choir_m.swell(b0, 4.0, vf - 16, min(127, vf + 3), vf - 8, steps=6)
                choir_f.swell(b0, 4.0, vf - 14, min(127, vf + 3), vf - 6, steps=6)
                choir_m.note(root + 12, b0, 4.08, vf)
                choir_m.note(voic[2], b0, 4.08, vf - 4)
                choir_f.note(voic[4] + 12, b0, 4.08, vf)
                choir_f.note(voic[3] + 12, b0, 4.08, vf - 4)
                if bar < 102:
                    timp.note(t_hit, b0, 1.5, 114, exact_pitch=True)
                    timp.note(t_hit, b0 + 2.0, 1.5, 108, exact_pitch=True)
                    drums.note(48, b0, 1.5, 110, exact_pitch=True)
                    drums.note(49, b0 + 1.0, 0.3, 98, exact_pitch=True)
                    drums.note(49, b0 + 3.0, 0.3, 104, exact_pitch=True)
                elif bar == 104:
                    timp.note(t_cresc, b0, 3.95, 126, exact_pitch=True)
                    cymb.note(48, b0, 3.95, 120, exact_pitch=True)
                    drums.note(50, b0, 3.95, 118, exact_pitch=True)
            elif bar == 105:
                hb = 10.5
                for tr_o, p, v in [
                    (bas_leg, 38, 124), (cel_leg, 50, 124), (vla_leg, 57, 120), (vln2_leg, 62, 120),
                    (vln1_leg, 74, 126), (vln1_leg, 86, 122), (solo_vln, 86, 118), (str_trem, 78, 116),
                    (picc_fl, 86, 116), (oboes, 78, 114), (clarinets, 74, 114), (bassoons, 50, 116),
                    (horns_hero, 62, 126), (horns_sus, 57, 122), (trumpets, 74, 126), (trumpets, 78, 120),
                    (trombones, 57, 124), (trombones, 62, 122), (bass_trb, 50, 122), (tubas, 38, 124),
                    (organ, 38, 124), (choir_m, 50, 126), (choir_m, 57, 122), (choir_f, 74, 126), (choir_f, 78, 122),
                ]:
                    tr_o.note(p, b0, hb, v)
                for m in [50, 54, 57, 62, 66, 74]:
                    organ.note(m, b0, hb, 118)
                for i, m in enumerate([50, 52, 54, 57, 62, 64, 66, 69, 74, 76, 78, 81, 86]):
                    harps.note(m, b0 + 0.5 + i * 0.42, 4.5, 96 - i * 2)
                    if m >= 62:
                        celes.note(m + 12, b0 + 0.5 + i * 0.42, 4.5, 86 - i * 2)
                for p, v in [(38, 118), (50, 114), (66, 110), (74, 112)]:
                    piano.note(p, b0, 10.0, v)
                timp.note(38, b0, 3.0, 126, exact_pitch=True)
                timp.note(62, b0 + 1.0, 5.5, 112, exact_pitch=True)

    # Lead Melodies & Fanfares
    place_melody(solo_cel, 0, PRELUDE_CELLO_8BAR, -2, 94)
    place_melody(eng_horn, 4, PRELUDE_CELLO_8BAR[6:], -2, 84)

    place_melody(vln1_leg,   16, FF_BATTLE_A_8BAR, 0, 118)
    place_melody(horns_hero, 16, FF_BATTLE_A_8BAR, 0, 118, oct_shift=-12)
    place_melody(trumpets,   16, FF_BATTLE_A_8BAR, 0, 112)
    place_melody(vln1_leg,   24, FF_BATTLE_B_8BAR, 0, 118)
    place_melody(solo_vln,   24, FF_BATTLE_B_8BAR, 0, 112)
    place_melody(oboes,      24, FF_BATTLE_B_8BAR, 0, 108)
    place_melody(horns_hero, 24, FF_BATTLE_B_8BAR, 0, 114, oct_shift=-12)
    place_melody(vln1_leg,   32, FF_BATTLE_A_8BAR, 0, 124)
    place_melody(horns_hero, 32, FF_BATTLE_A_8BAR, 0, 122, oct_shift=-12)
    place_melody(trumpets,   32, FF_BATTLE_A_8BAR, 0, 120)
    place_melody(picc_fl,    32, FF_BATTLE_A_8BAR, 0, 112)

    place_melody(solo_vln, 44, FF_LIFESTREAM_8BAR, 0, 96)
    place_melody(solo_cel, 44, FF_LIFESTREAM_8BAR, 0, 92, oct_shift=-12)
    place_melody(eng_horn, 48, FF_LIFESTREAM_8BAR[14:], 0, 88, oct_shift=-12)

    place_melody(vln1_leg,   54, FF_BATTLE_A_8BAR, 2, 124)
    place_melody(horns_hero, 54, FF_BATTLE_A_8BAR, 2, 124, oct_shift=-12)
    place_melody(trumpets,   54, FF_BATTLE_A_8BAR, 2, 122)
    place_melody(picc_fl,    54, FF_BATTLE_A_8BAR, 2, 116)
    place_melody(vln1_leg,   62, FF_BATTLE_B_8BAR, 2, 124)
    place_melody(horns_hero, 62, FF_BATTLE_B_8BAR, 2, 122, oct_shift=-12)
    place_melody(oboes,      62, FF_BATTLE_B_8BAR, 2, 116)
    place_melody(vln1_leg,   70, FF_BATTLE_A_8BAR, 4, 127)
    place_melody(solo_vln,   70, FF_BATTLE_A_8BAR, 4, 122)
    place_melody(horns_hero, 70, FF_BATTLE_A_8BAR, 4, 127, oct_shift=-12)
    place_melody(trumpets,   70, FF_BATTLE_A_8BAR, 4, 126)
    place_melody(picc_fl,    70, FF_BATTLE_A_8BAR, 4, 122)
    place_melody(vln1_leg,   78, FF_BATTLE_B_8BAR, 4, 127)
    place_melody(horns_hero, 78, FF_BATTLE_B_8BAR, 4, 126, oct_shift=-12)
    place_melody(trumpets,   78, FF_BATTLE_B_8BAR, 4, 124)

    fanfare_lift = [(0.0, 74, 2.0), (2.0, 78, 2.0), (4.0, 80, 2.0), (6.0, 81, 2.0),
                    (8.0, 82, 2.0), (10.0, 86, 2.0), (12.0, 85, 2.0), (14.0, 88, 2.0)]
    place_melody(vln1_leg,   86, fanfare_lift, 0, 127)
    place_melody(trumpets,   86, fanfare_lift, 0, 126, oct_shift=-12)
    place_melody(horns_hero, 86, fanfare_lift, 0, 126, oct_shift=-24)

    place_melody(vln1_leg,   90, FF_MAIN_HYMN_12BAR, 0, 126)
    place_melody(solo_vln,   90, FF_MAIN_HYMN_12BAR, 0, 118)
    place_melody(horns_hero, 90, FF_MAIN_HYMN_12BAR, 0, 126, oct_shift=-12)
    place_melody(trumpets,   90, FF_MAIN_HYMN_12BAR, 0, 124, oct_shift=-12)
    place_melody(picc_fl,    90, FF_MAIN_HYMN_12BAR, 0, 118)

    coda_mel = [(0.0, 86, 2.0), (2.0, 81, 2.0), (4.0, 82, 2.0), (6.0, 86, 2.0), (8.0, 84, 2.0), (10.0, 88, 2.0)]
    place_melody(vln1_leg,   102, coda_mel, 0, 127)
    place_melody(horns_hero, 102, coda_mel, 0, 126, oct_shift=-12)
    place_melody(trumpets,   102, coda_mel, 0, 126, oct_shift=-12)
    place_melody(picc_fl,    102, coda_mel, 0, 120)

    for pbar, base_m in [(15, 69), (53, 71), (69, 73), (89, 76)]:
        add_brass_fanfare_pickup(trumpets, horns_hero, pbar, base_m, vel=126)

    key_changes = [
        {"sec": 0.0, "key": "C minor"}, {"sec": 48.0, "key": "D minor"},
        {"sec": 96.0, "key": "F major"}, {"sec": 126.0, "key": "E minor"},
        {"sec": 152.667, "key": "F# minor"}, {"sec": 186.0, "key": "D major"},
    ]
    markers = [
        {"sec": 0.0,     "name": "I. Prelude of the Crystal (80 BPM · Cm)"},
        {"sec": 24.0,    "name": "II. Omen: Requiem of the Fallen Star"},
        {"sec": 48.0,    "name": "III. Wings of the Apocalypse (140 BPM · Dm)"},
        {"sec": 96.0,    "name": "IV. Promise of the Lifestream (80 BPM · F Maj)"},
        {"sec": 126.0,   "name": "Va. Apotheosis: Descent of the Fallen God (144 BPM · Em)"},
        {"sec": 152.667, "name": "Vb. Ultimate Key Lift: Edge of Eternity (F#m)"},
        {"sec": 186.0,   "name": "VIa. Crystal Fanfare: FF Main Hymn (96 BPM · D Maj)"},
        {"sec": 216.0,   "name": "VIb. Eternal Dawn: Grand Coda (60 BPM · D Maj)"},
        {"sec": 240.0,   "name": "End (4:00.000)"},
    ]

    return write_score_project(
        out_json,
        title="Aeterna Fantasia - 200-Piece Final Fantasy Symphony",
        conductor=cm,
        tracks=all_tracks,
        key_changes=key_changes,
        markers=markers,
        bus_configs=FF200_BUS_CONFIGS,
        metadata={
            "title": "Aeterna Fantasia — Requiem of the Fallen Star (200-Piece Final Fantasy Symphony)",
            "artist": "Angelic Concerto — 200-Person Grand Symphony & 80-Voice Opera Choir",
            "album": "Angelic Concerto Symphonic Suite",
            "genre": "Final Fantasy Symphonic Soundtrack",
        },
    )


if __name__ == "__main__":
    import sys
    compose(sys.argv[1] if len(sys.argv) > 1 else "output/aeterna_fantasia_ff200_score.json")
