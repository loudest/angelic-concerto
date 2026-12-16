#!/usr/bin/env python3
"""
Flagship Reference Preset: Chronicles of the Mana Tree — Echoes Across Time (7:00.000)
Reference Audio Sample: https://soundcloud.com/wonaldo/chronicles-of-the-mana-tree

Inspired by Yasunori Mitsuda (Chrono Trigger / Chrono Cross) and Hiroki Kikuta
(Secret of Mana / Legend of Mana). Scored for Concert Grand Piano, Mana Tree Ensemble
(Marimba, Vibraphone, Dual Harps, Celesta, Hand Congas), 200-Person Grand Symphony Orchestra,
5-Rank Cathedral Pipe Organ, and 80-Voice Double Opera Choir (38 Real Stems -> 49-Track Console).
"""

import random
from angelic_concerto.composer import (
    SYMPHONIC_CHORDS,
    ConductorMap,
    OrchTrack,
    add_brass_fanfare_pickup,
    add_harp_glissando,
    place_melody,
    write_score_project,
)

SEGMENTS = [
    ("I. Dawn Beneath the Mana Tree",       0,  16,  80.0, 22.0, "D minor"),
    ("II. Wind Scene: 600 AD Ballad",      16,  24,  96.0, 14.0, "A minor"),
    ("III. Corridors of the Mana Forest",  40,  24, 120.0,  6.0, "E minor"),
    ("IV. Scars of Time: Across Eras",     64,  32, 128.0,  5.0, "D minor"),
    ("V. Dance of the Eclipse",            96,  36, 144.0,  4.0, "E minor"),
    ("VI. Nocturne: To Far Away Times",   132,  16,  80.0, 26.0, "G major"),
    ("VII. Legend of the Mana Tree",      148,  24,  96.0, 12.0, "D major"),
    ("VIII. Epilogue: Seed of the World", 172,   9,  60.0, 24.0, "D major"),
]

MANA_DAWN_8BAR = [
    (0.0, 69, 1.0), (1.0, 74, 1.5), (2.5, 76, 0.5), (3.0, 77, 1.0),
    (4.0, 79, 1.5), (5.5, 77, 0.5), (6.0, 76, 1.0), (7.0, 71, 1.0),
    (8.0, 74, 1.0), (9.0, 77, 1.0), (10.0, 81, 1.5), (11.5, 79, 0.5),
    (12.0, 79, 2.0), (14.0, 76, 1.0), (15.0, 72, 1.0),
    (16.0, 74, 1.5), (17.5, 81, 1.5), (19.0, 79, 0.5), (19.5, 77, 0.5),
    (20.0, 79, 1.5), (21.5, 77, 0.5), (22.0, 76, 1.0), (23.0, 72, 1.0),
    (24.0, 74, 1.5), (25.5, 77, 0.5), (26.0, 79, 1.0), (27.0, 74, 1.0),
    (28.0, 76, 2.5), (30.5, 73, 1.3),
]

WIND_SCENE_8BAR = [
    (0.0, 74, 1.5), (1.5, 76, 0.5), (2.0, 77, 1.0), (3.0, 81, 1.0),
    (4.0, 79, 2.0), (6.0, 76, 1.0), (7.0, 72, 1.0),
    (8.0, 74, 1.5), (9.5, 72, 0.5), (10.0, 70, 1.0), (11.0, 74, 1.0),
    (12.0, 76, 2.0), (14.0, 79, 1.0), (15.0, 76, 1.0),
    (16.0, 77, 1.5), (17.5, 81, 0.5), (18.0, 86, 1.5), (19.5, 84, 0.5),
    (20.0, 81, 1.5), (21.5, 79, 0.5), (22.0, 76, 1.5), (23.5, 74, 0.5),
    (24.0, 77, 1.5), (25.5, 76, 0.5), (26.0, 74, 1.0), (27.0, 70, 1.0),
    (28.0, 73, 1.5), (29.5, 76, 0.5), (30.0, 81, 1.8),
]

CORRIDORS_MANA_8BAR = [
    (0.0, 74, 0.75), (0.75, 77, 0.75), (1.5, 81, 0.5), (2.0, 79, 1.0), (3.0, 76, 1.0),
    (4.0, 79, 0.75), (4.75, 83, 0.75), (5.5, 81, 0.5), (6.0, 79, 1.0), (7.0, 74, 1.0),
    (8.0, 77, 0.75), (8.75, 81, 0.75), (9.5, 86, 0.5), (10.0, 84, 1.0), (11.0, 81, 1.0),
    (12.0, 79, 1.5), (13.5, 83, 0.5), (14.0, 81, 1.0), (15.0, 79, 1.0),
    (16.0, 82, 1.0), (17.0, 81, 0.5), (17.5, 77, 0.5), (18.0, 74, 1.0), (19.0, 77, 1.0),
    (20.0, 79, 1.0), (21.0, 81, 0.5), (21.5, 84, 0.5), (22.0, 79, 1.0), (23.0, 76, 1.0),
    (24.0, 77, 0.75), (24.75, 79, 0.75), (25.5, 81, 0.5), (26.0, 86, 1.0), (27.0, 84, 1.0),
    (28.0, 81, 2.0), (30.0, 76, 1.8),
]

SCARS_ADVENTURE_8BAR = [
    (0.0, 74, 0.5), (0.5, 77, 0.5), (1.0, 81, 1.0), (2.0, 79, 0.5), (2.5, 77, 0.5), (3.0, 76, 0.5), (3.5, 74, 0.5),
    (4.0, 76, 0.75),(4.75, 79, 0.75),(5.5, 84, 0.5), (6.0, 81, 1.0), (7.0, 79, 1.0),
    (8.0, 82, 1.0), (9.0, 81, 0.5), (9.5, 79, 0.5), (10.0, 77, 1.0), (11.0, 74, 1.0),
    (12.0, 76, 0.75),(12.75, 79, 0.75),(13.5, 81, 0.5), (14.0, 84, 1.0), (15.0, 86, 1.0),
    (16.0, 86, 1.5), (17.5, 84, 0.5), (18.0, 81, 1.0), (19.0, 77, 1.0),
    (20.0, 82, 1.0), (21.0, 81, 0.5), (21.5, 79, 0.5), (22.0, 77, 1.0), (23.0, 74, 1.0),
    (24.0, 76, 0.5), (24.5, 79, 0.5), (25.0, 84, 1.0), (26.0, 81, 0.5), (26.5, 79, 0.5), (27.0, 76, 1.0),
    (28.0, 81, 1.5), (29.5, 85, 0.5), (30.0, 86, 1.8),
]

ECLIPSE_DANCE_8BAR = [
    (0.0, 74, 0.75), (0.75, 77, 0.25), (1.0, 81, 1.0), (2.0, 82, 0.5), (2.5, 81, 0.5), (3.0, 77, 0.5), (3.5, 76, 0.5),
    (4.0, 79, 1.0), (5.0, 77, 0.5), (5.5, 76, 0.5), (6.0, 72, 1.0), (7.0, 76, 0.5), (7.5, 79, 0.5),
    (8.0, 82, 1.0), (9.0, 81, 0.5), (9.5, 79, 0.5), (10.0, 77, 1.0), (11.0, 76, 0.5), (11.5, 74, 0.5),
    (12.0, 73, 0.5), (12.5, 76, 0.5), (13.0, 77, 0.5), (13.5, 81, 0.5), (14.0, 82, 0.5), (14.5, 81, 0.5), (15.0, 77, 0.5), (15.5, 73, 0.5),
    (16.0, 74, 0.75), (16.75, 77, 0.25), (17.0, 81, 1.0), (18.0, 86, 1.5), (19.5, 84, 0.5),
    (20.0, 84, 1.0), (21.0, 82, 0.5), (21.5, 81, 0.5), (22.0, 79, 1.0), (23.0, 76, 1.0),
    (24.0, 77, 1.0), (25.0, 81, 0.5), (25.5, 82, 0.5), (26.0, 86, 1.0), (27.0, 82, 1.0),
    (28.0, 81, 1.0), (29.0, 82, 0.5), (29.5, 81, 0.5), (30.0, 77, 0.5), (30.5, 76, 0.5), (31.0, 73, 0.9),
]

NOCTURNE_8BAR = [
    (0.0, 71, 1.5), (1.5, 74, 0.5), (2.0, 79, 1.5), (3.5, 78, 0.5),
    (4.0, 76, 2.0), (6.0, 71, 1.0), (7.0, 74, 1.0),
    (8.0, 72, 1.5), (9.5, 74, 0.5), (10.0, 76, 1.0), (11.0, 79, 1.0),
    (12.0, 78, 2.5), (14.5, 74, 1.5),
    (16.0, 83, 1.5), (17.5, 81, 0.5), (18.0, 79, 1.0), (19.0, 76, 1.0),
    (20.0, 79, 1.5), (21.5, 78, 0.5), (22.0, 74, 1.0), (23.0, 71, 1.0),
    (24.0, 72, 1.5), (25.5, 76, 0.5), (26.0, 79, 1.0), (27.0, 81, 1.0),
    (28.0, 81, 2.0), (30.0, 78, 1.8),
]

MANA_TRIUMPH_12BAR = [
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


def _build_chart():
    c = []
    c += [(k, 0) for k in ["i", "IV_dor", "bVI", "bVII", "i", "bVII", "bVI", "V7"]]
    c += [(k, 0) for k in ["i", "IV_dor", "bIII", "bVII", "bVI", "bVII", "i", "v"]]
    c += [(k, -5) for k in ["i", "bVII", "bVI", "bVII", "i", "v", "bVI", "V7"]]
    c += [(k, -5) for k in ["bIII", "bVII", "i", "bVI", "iv", "bVII", "bIII", "V7"]]
    c += [(k, -5) for k in ["i", "bVII", "bVI", "bVII", "bVI", "bVII", "i", "i"]]
    c += [(k, 2) for k in ["i", "IV_dor", "i", "IV_dor", "bVI", "bVII", "i", "v"]]
    c += [(k, 2) for k in ["bIII", "bVII", "IV_dor", "i", "bVI", "bVII", "II7", "V7"]]
    c += [(k, 2) for k in ["i", "IV_dor", "bVI", "bVII", "iv", "bVI", "bVII", "V7"]]
    c += [(k, 0) for k in ["i", "bVII", "bVI", "bVII", "i", "bVI", "bVII", "i"]]
    c += [(k, 0) for k in ["bIII", "bVII", "iv", "i", "bVI", "bVII", "bIII", "V7"]]
    c += [(k, 0) for k in ["i", "bVI", "bVII", "i", "iv", "bVII", "bIII", "bVI"]]
    c += [(k, 0) for k in ["bVI", "bVII", "i", "bVI", "bVII", "bVII", "II7", "II7"]]
    c += [(k, 2) for k in ["i", "bVII", "bVI", "V7", "i", "bVII", "bVI", "V7"]]
    c += [(k, 2) for k in ["iv", "bVII", "bIII", "bVI", "bII", "bVI", "bII", "V7"]]
    c += [(k, 4) for k in ["i", "bVII", "bVI", "V7", "i", "bVI", "bVII", "i"]]
    c += [(k, 4) for k in ["iv", "bVII", "bIII", "bVI", "bII", "bVI", "II7", "V7"]]
    c += [(k, 4) for k in ["bVI", "bVII", "i", "bVII"]]
    c += [(k, 5) for k in ["IMaj", "vi", "IV_dor", "VMaj", "iii", "vi", "IV_dor", "VMaj"]]
    c += [(k, 5) for k in ["IMaj", "vi", "IV_dor", "iii", "vi", "IV_dor", "IMaj", "IMaj"]]
    c += [(k, 0) for k in ["IMaj", "vi", "IV_dor", "VMaj", "IMaj", "bVI", "bVII", "IMaj"]]
    c += [(k, 0) for k in ["IV_dor", "VMaj", "iii", "vi", "bVI", "bVII", "IMaj", "VMaj"]]
    c += [(k, 0) for k in ["IMaj", "vi", "bVI", "bVII", "IV_dor", "VMaj", "bVI", "bVII"]]
    c += [(k, 0) for k in ["IMaj", "bVI", "bVII", "IMaj", "IV_dor", "IMaj", "bVII", "IMaj", "IMaj"]]
    return c


def compose(out_json: str):
    """Generate the complete 7:00.000 Chronicles of the Mana Tree score JSON."""
    rng = random.Random(19930806)
    cm = ConductorMap(SEGMENTS, sample_rate=48000)
    chart = _build_chart()
    assert len(chart) == cm.total_bars
    assert abs(cm.total_seconds - 420.0) < 1e-6

    def mk(*args, **kwargs):
        kwargs.setdefault("rng", rng)
        return OrchTrack(cm, *args, **kwargs)

    # 38 Real Studio-Sampled Tracks (Concert Grand Piano + Mana Ensemble + 200-Piece Symphony + 80-Voice Choir)
    piano    = mk("01_concert_grand_piano.wav",    ["Grand Piano/Grand Piano.sfz"], (21, 108), bus="Solo Piano Bus", display_name="01 Concert Grand Piano (Soloist)", color=[118, 198, 255], fader_db=3.8, hall_send_db=-7.0, pan=-0.12, desks=1, timing_ms=3.0, detune_cents=0.4, hall_tier="stage_spotlight", target_db=-4.2, release_override=0.95, veltrack_override=85.0, use_compressor=True, eq_params={"hpf_on": 1.0, "hpf_freq": 48.0, "low_mid_freq": 265.0, "low_mid_gain": -1.6, "high_mid_freq": 3100.0, "high_mid_gain": 1.8, "high_shelf_freq": 9500.0, "high_shelf_gain": 2.0})
    harps    = mk("04_dual_concert_harps.wav",     ["Concert Harp.sfz"], (36, 96), bus="Mana Magic Bus", display_name="02 Dual Concert Harps", color=[82, 228, 248], fader_db=4.0, hall_send_db=-5.5, echo_send_db=-8.5, pan=-0.50, desks=2, pan_spread=0.24, timing_ms=6.5, detune_cents=2.2, hall_tier="mid_winds_keys", target_db=-5.0, eq_params={"hpf_on": 1.0, "hpf_freq": 105.0, "high_mid_freq": 3600.0, "high_mid_gain": 2.0, "high_shelf_freq": 9000.0, "high_shelf_gain": 2.4})
    marimba  = mk("05_mana_marimba.wav",           ["Percussion/Marimba Hits.sfz"], (36, 96), bus="Mana Magic Bus", display_name="03 Mana Forest Marimba", color=[96, 232, 152], fader_db=0.8, hall_send_db=-8.5, pan=-0.34, desks=1, timing_ms=3.5, detune_cents=1.0, hall_tier="mid_winds_keys", target_db=-4.8, eq_params={"hpf_on": 1.0, "hpf_freq": 90.0, "low_mid_freq": 280.0, "low_mid_gain": -1.4, "high_mid_freq": 2600.0, "high_mid_gain": 1.6})
    vibe     = mk("06_corridors_vibraphone.wav",   ["Percussion/Vibraphone.sfz"], (48, 89), bus="Mana Magic Bus", display_name="04 Corridors Vibraphone", color=[116, 238, 220], fader_db=1.6, hall_send_db=-6.0, echo_send_db=-9.5, pan=0.34, desks=1, timing_ms=4.0, detune_cents=1.0, hall_tier="mid_winds_keys", target_db=-5.4, eq_params={"hpf_on": 1.0, "hpf_freq": 180.0, "high_mid_freq": 3200.0, "high_mid_gain": 1.4, "high_shelf_freq": 9000.0, "high_shelf_gain": 1.8})
    celes    = mk("07_crystal_celesta.wav",        ["Percussion/Celeste.sfz"], (60, 108), bus="Mana Magic Bus", display_name="05 Crystal Celesta", color=[152, 242, 255], fader_db=2.4, hall_send_db=-5.0, echo_send_db=-7.5, pan=0.28, desks=1, timing_ms=4.0, detune_cents=1.0, hall_tier="mid_winds_keys", target_db=-5.6, release_override=1.8, eq_params={"hpf_on": 1.0, "hpf_freq": 260.0, "high_mid_freq": 4200.0, "high_mid_gain": 1.6, "high_shelf_freq": 9000.0, "high_shelf_gain": 2.5})
    conga    = mk("08_mana_hand_congas.wav",       ["Percussion/Conga.sfz"], (48, 52), bus="Mana Magic Bus", display_name="06 Mana Hand Congas", color=[218, 156, 86], fader_db=1.8, hall_send_db=-10.0, pan=0.46, desks=1, timing_ms=4.0, detune_cents=0.5, hall_tier="mid_winds_keys", target_db=-5.2, eq_params={"hpf_on": 1.0, "hpf_freq": 85.0, "mid_freq": 800.0, "mid_gain": 1.4, "high_mid_freq": 2800.0, "high_mid_gain": 1.6})

    vln1_leg  = mk("09_violins1_legato_32p.wav",   ["Strings - Performance/1st Violins Sustain.sfz"],  (55, 96), bus="High Strings Bus", display_name="07 Violins I Legato (32p)", color=[248, 200, 74], fader_db=2.2, hall_send_db=-7.5, pan=-0.64, desks=3, pan_spread=0.18, timing_ms=13.0, detune_cents=5.0, vib_rate=5.3, vib_depth=14.0, vib_delay=0.22, hall_tier="front_strings", target_db=-4.8, auto_sustain_loop=True, use_compressor=True, eq_params={"hpf_on": 1.0, "hpf_freq": 175.0, "low_mid_freq": 350.0, "low_mid_gain": -1.5, "high_mid_freq": 3600.0, "high_mid_gain": 1.5, "high_shelf_freq": 9500.0, "high_shelf_gain": 2.4})
    vln1_stac = mk("10_violins1_staccato_32p.wav", ["Strings - Performance/1st Violins Staccato.sfz"], (55, 96), bus="High Strings Bus", display_name="08 Violins I Staccato (32p)", color=[240, 182, 62], fader_db=2.2, hall_send_db=-9.5, pan=-0.60, desks=3, pan_spread=0.16, timing_ms=5.5, detune_cents=4.0, hall_tier="front_strings", target_db=-5.2, eq_params={"hpf_on": 1.0, "hpf_freq": 190.0, "high_mid_freq": 3200.0, "high_mid_gain": 1.8, "high_shelf_freq": 9500.0, "high_shelf_gain": 1.6})
    vln2_leg  = mk("11_violins2_legato_28p.wav",   ["Strings - Performance/2nd Violins Sustain.sfz"],  (55, 96), bus="High Strings Bus", display_name="09 Violins II Legato (28p)", color=[234, 174, 58], fader_db=-1.8, hall_send_db=-7.5, pan=-0.34, desks=3, pan_spread=0.18, timing_ms=14.0, detune_cents=5.2, vib_rate=5.1, vib_depth=12.0, vib_delay=0.24, hall_tier="front_strings", target_db=-5.2, auto_sustain_loop=True, eq_params={"hpf_on": 1.0, "hpf_freq": 155.0, "low_mid_freq": 340.0, "low_mid_gain": -1.8, "high_mid_freq": 2800.0, "high_mid_gain": -0.6})
    vln2_stac = mk("12_violins2_staccato_28p.wav", ["Strings - Performance/2nd Violins Staccato.sfz"], (55, 96), bus="High Strings Bus", display_name="10 Violins II Staccato (28p)", color=[224, 158, 52], fader_db=1.2, hall_send_db=-9.5, pan=-0.32, desks=3, pan_spread=0.16, timing_ms=6.0, detune_cents=4.2, hall_tier="front_strings", target_db=-5.5, eq_params={"hpf_on": 1.0, "hpf_freq": 170.0, "high_mid_freq": 2900.0, "high_mid_gain": 1.4})
    vla_leg   = mk("13_violas_legato_24p.wav",     ["Strings - Performance/Violas Sustain.sfz"],       (48, 84), bus="Low Strings Bus", display_name="11 Violas Legato (24p)", color=[214, 144, 48], fader_db=-1.8, hall_send_db=-8.5, pan=0.04, desks=3, pan_spread=0.20, timing_ms=14.0, detune_cents=5.0, vib_rate=4.9, vib_depth=11.0, vib_delay=0.25, hall_tier="front_strings", target_db=-5.2, auto_sustain_loop=True, eq_params={"hpf_on": 1.0, "hpf_freq": 120.0, "low_mid_freq": 290.0, "low_mid_gain": -1.6, "mid_freq": 1100.0, "mid_gain": 0.9})
    vla_stac  = mk("14_violas_staccato_24p.wav",   ["Strings - Performance/Violas Staccato.sfz"],      (48, 84), bus="Low Strings Bus", display_name="12 Violas Staccato (24p)", color=[204, 134, 44], fader_db=1.2, hall_send_db=-10.5, pan=0.08, desks=3, pan_spread=0.18, timing_ms=6.0, detune_cents=4.2, hall_tier="front_strings", target_db=-5.5, eq_params={"hpf_on": 1.0, "hpf_freq": 135.0, "high_mid_freq": 2500.0, "high_mid_gain": 1.4})
    cel_leg   = mk("15_cellos_legato_20p.wav",     ["Strings - Performance/Celli Sustain.sfz"],        (36, 73), bus="Low Strings Bus", display_name="13 Cellos Legato (20p)", color=[194, 120, 40], fader_db=-0.6, hall_send_db=-9.0, pan=0.42, desks=3, pan_spread=0.18, timing_ms=14.0, detune_cents=4.8, vib_rate=4.7, vib_depth=12.0, vib_delay=0.24, hall_tier="front_strings", target_db=-4.8, auto_sustain_loop=True, eq_params={"hpf_on": 1.0, "hpf_freq": 58.0, "low_mid_freq": 260.0, "low_mid_gain": -1.8, "high_mid_freq": 2200.0, "high_mid_gain": 1.2})
    cel_stac  = mk("16_cellos_staccato_20p.wav",   ["Strings - Performance/Celli Staccato.sfz"],       (36, 73), bus="Low Strings Bus", display_name="14 Cellos Staccato (20p)", color=[184, 110, 38], fader_db=1.8, hall_send_db=-11.0, pan=0.44, desks=3, pan_spread=0.16, timing_ms=5.5, detune_cents=3.8, hall_tier="front_strings", target_db=-5.0, eq_params={"hpf_on": 1.0, "hpf_freq": 68.0, "low_mid_freq": 250.0, "low_mid_gain": -1.5, "high_mid_freq": 2400.0, "high_mid_gain": 1.6})
    bas_leg   = mk("17_basses_legato_16p.wav",     ["Strings - Performance/Basses Sustain.sfz"],       (24, 60), bus="Low Strings Bus", display_name="15 Contrabasses Legato (16p)", color=[170, 96, 34], fader_db=-0.6, hall_send_db=-12.5, pan=0.68, desks=2, pan_spread=0.16, timing_ms=13.0, detune_cents=4.2, hall_tier="front_strings", target_db=-4.8, auto_sustain_loop=True, eq_params={"hpf_on": 1.0, "hpf_freq": 28.0, "low_shelf_freq": 72.0, "low_shelf_gain": 3.5, "low_mid_freq": 230.0, "low_mid_gain": -2.4})
    bas_stac  = mk("18_basses_staccato_16p.wav",   ["Strings - Performance/Basses Staccato.sfz"],      (24, 60), bus="Low Strings Bus", display_name="16 Contrabasses Staccato (16p)", color=[160, 88, 32], fader_db=1.0, hall_send_db=-13.5, pan=0.66, desks=2, pan_spread=0.14, timing_ms=5.5, detune_cents=3.5, hall_tier="front_strings", target_db=-5.0, eq_params={"hpf_on": 1.0, "hpf_freq": 32.0, "low_shelf_freq": 75.0, "low_shelf_gain": 3.0, "low_mid_freq": 230.0, "low_mid_gain": -1.8, "high_mid_freq": 1800.0, "high_mid_gain": 1.5})
    str_pizz  = mk("19_strings_pizzicato.wav",     [("Strings - Performance/1st Violins Pizzicato.sfz", 0.0), ("Strings - Performance/Celli Pizzicato.sfz", 0.0)], (36, 92), bus="High Strings Bus", display_name="17 Strings Pizzicato", color=[236, 168, 92], fader_db=1.8, hall_send_db=-9.0, pan=-0.10, desks=2, pan_spread=0.36, timing_ms=6.0, detune_cents=3.5, hall_tier="front_strings", target_db=-5.2, eq_params={"hpf_on": 1.0, "hpf_freq": 80.0, "high_mid_freq": 2600.0, "high_mid_gain": 1.8})
    str_trem  = mk("20_strings_tremolo.wav",       ["Strings - Performance/1st Violins Tremolo.sfz"],  (55, 96), bus="High Strings Bus", display_name="18 Strings Tremolo", color=[242, 154, 68], fader_db=-1.6, hall_send_db=-6.5, pan=-0.12, desks=2, pan_spread=0.35, timing_ms=12.0, detune_cents=5.0, hall_tier="front_strings", target_db=-5.5, eq_params={"hpf_on": 1.0, "hpf_freq": 220.0, "high_mid_freq": 4500.0, "high_mid_gain": 1.4, "high_shelf_freq": 10000.0, "high_shelf_gain": 1.4})
    solo_vln  = mk("21_concertmaster_violin.wav",  ["Strings - Performance/Violin Solo 1 Sustain.sfz"],(55, 96), bus="High Strings Bus", display_name="19 Concertmaster Solo Violin", color=[255, 226, 118], fader_db=2.6, hall_send_db=-5.5, pan=-0.44, desks=1, timing_ms=4.0, detune_cents=1.5, vib_rate=5.6, vib_depth=18.0, vib_delay=0.18, hall_tier="front_strings", target_db=-4.8, auto_sustain_loop=True, use_compressor=True, eq_params={"hpf_on": 1.0, "hpf_freq": 190.0, "high_mid_freq": 3100.0, "high_mid_gain": 2.0, "high_shelf_freq": 9500.0, "high_shelf_gain": 1.6})
    solo_cel  = mk("22_principal_solo_cello.wav",  ["Strings - Performance/Cello Solo Sustain.sfz"],   (36, 84), bus="High Strings Bus", display_name="20 Principal Solo Cello", color=[252, 194, 96], fader_db=3.0, hall_send_db=-6.0, pan=0.34, desks=1, timing_ms=4.5, detune_cents=1.5, vib_rate=5.0, vib_depth=16.0, vib_delay=0.20, hall_tier="front_strings", target_db=-4.8, auto_sustain_loop=True, use_compressor=True, eq_params={"hpf_on": 1.0, "hpf_freq": 65.0, "low_mid_freq": 270.0, "low_mid_gain": -1.0, "mid_freq": 1200.0, "mid_gain": 1.4, "high_mid_freq": 2800.0, "high_mid_gain": 1.5})

    s_flute   = mk("23_solo_flute_alto_flute.wav", ["Woodwinds - Performance/Flute Solo 1 Sustain (looped).sfz"], (60, 96), bus="Woodwinds Bus", display_name="21 Solo Concert Flute", color=[136, 248, 206], fader_db=2.8, hall_send_db=-5.5, echo_send_db=-11.0, pan=-0.20, desks=1, timing_ms=4.5, detune_cents=1.2, vib_rate=5.4, vib_depth=13.0, vib_delay=0.20, hall_tier="mid_winds_keys", target_db=-5.4, use_compressor=True, eq_params={"hpf_on": 1.0, "hpf_freq": 230.0, "high_mid_freq": 3100.0, "high_mid_gain": 1.4, "high_shelf_freq": 9500.0, "high_shelf_gain": 1.8})
    picc_fl   = mk("24_piccolo_4flutes.wav",       [("Woodwinds - Performance/Flutes Sustain (looped).sfz", 0.0), ("Woodwinds - Performance/Piccolo Solo Sustain (looped).sfz", -5.5)], (60, 96), bus="Woodwinds Bus", display_name="22 Piccolo & 4 Flutes", color=[106, 232, 186], fader_db=0.2, hall_send_db=-6.5, pan=-0.30, desks=2, pan_spread=0.14, timing_ms=9.0, detune_cents=4.0, vib_rate=5.4, vib_depth=10.0, vib_delay=0.22, hall_tier="mid_winds_keys", target_db=-6.0, eq_params={"hpf_on": 1.0, "hpf_freq": 260.0, "high_mid_freq": 3600.0, "high_mid_gain": 0.6, "high_shelf_freq": 10000.0, "high_shelf_gain": 1.2})
    eng_horn  = mk("25_cor_anglais.wav",           ["Woodwinds - Performance/Cor Anglais Solo Sustain (looped).sfz"], (53, 77), bus="Woodwinds Bus", display_name="23 Cor Anglais (English Horn)", color=[82, 212, 172], fader_db=3.2, hall_send_db=-5.5, pan=0.22, desks=1, timing_ms=5.0, detune_cents=1.2, vib_rate=5.1, vib_depth=13.0, vib_delay=0.22, hall_tier="mid_winds_keys", target_db=-5.4, eq_params={"hpf_on": 1.0, "hpf_freq": 170.0, "mid_freq": 1150.0, "mid_gain": 1.8, "high_mid_freq": 2800.0, "high_mid_gain": 1.0})
    oboes     = mk("26_oboes_4p.wav",              ["Woodwinds - Performance/Oboes Sustain (looped).sfz"], (58, 91), bus="Woodwinds Bus", display_name="24 Oboes (4p)", color=[72, 198, 158], fader_db=0.6, hall_send_db=-6.5, pan=0.14, desks=2, pan_spread=0.12, timing_ms=8.0, detune_cents=3.8, vib_rate=5.2, vib_depth=11.0, vib_delay=0.24, hall_tier="mid_winds_keys", target_db=-5.8, eq_params={"hpf_on": 1.0, "hpf_freq": 220.0, "mid_freq": 1450.0, "mid_gain": 1.2, "high_mid_freq": 3600.0, "high_mid_gain": -0.8})
    clarinets = mk("27_clarinets_4p.wav",          ["Woodwinds - Performance/Clarinets Sustain (looped).sfz"], (50, 89), bus="Woodwinds Bus", display_name="25 Clarinets (4p)", color=[84, 208, 194], fader_db=-2.0, hall_send_db=-7.5, pan=-0.16, desks=2, pan_spread=0.14, timing_ms=8.0, detune_cents=3.6, hall_tier="mid_winds_keys", target_db=-6.0, eq_params={"hpf_on": 1.0, "hpf_freq": 160.0, "low_mid_freq": 320.0, "low_mid_gain": -1.4})
    bassoons  = mk("28_bassoons_contrabassoon.wav",[("Woodwinds - Performance/Bassoons Sustain (looped).sfz", 0.0), ("Woodwinds - Performance/Contrabassoon Solo Sustain (looped).sfz", -1.5)], (34, 58), bus="Woodwinds Bus", display_name="26 Bassoons & Contrabassoon", color=[48, 158, 144], fader_db=-2.2, hall_send_db=-10.0, pan=0.28, desks=2, pan_spread=0.14, timing_ms=9.0, detune_cents=3.8, hall_tier="mid_winds_keys", target_db=-5.5, eq_params={"hpf_on": 1.0, "hpf_freq": 48.0, "low_mid_freq": 240.0, "low_mid_gain": -2.0, "mid_freq": 1100.0, "mid_gain": 1.2})

    horns_hero = mk("29_french_horns_8p_heroic.wav", ["Brass - Performance/Horns Marcato.sfz"], (40, 77), bus="Grand Brass Bus", display_name="27 French Horns Heroic (8p)", color=[254, 198, 44], fader_db=2.6, hall_send_db=-6.0, pan=-0.38, desks=2, pan_spread=0.22, timing_ms=10.0, detune_cents=4.5, hall_tier="rear_brass_perc", target_db=-4.5, use_compressor=True, eq_params={"hpf_on": 1.0, "hpf_freq": 80.0, "low_mid_freq": 280.0, "low_mid_gain": -1.4, "mid_freq": 1050.0, "mid_gain": 1.8, "high_mid_freq": 2800.0, "high_mid_gain": 1.2})
    horns_sus  = mk("30_french_horns_8p_sustain.wav",["Brass - Performance/Horns Sustain.sfz"], (40, 77), bus="Grand Brass Bus", display_name="28 French Horns Sustain (8p)", color=[240, 180, 42], fader_db=-2.2, hall_send_db=-6.5, pan=-0.30, desks=2, pan_spread=0.24, timing_ms=14.0, detune_cents=5.0, hall_tier="rear_brass_perc", target_db=-5.0, eq_params={"hpf_on": 1.0, "hpf_freq": 85.0, "low_mid_freq": 290.0, "low_mid_gain": -1.8})
    trumpets   = mk("31_trumpets_6p_fanfare.wav",    ["Brass - Performance/Trumpets Marcato (looped).sfz"], (52, 88), bus="Grand Brass Bus", display_name="29 Orchestral Trumpets (6p)", color=[255, 222, 82], fader_db=1.8, hall_send_db=-6.5, pan=0.22, desks=2, pan_spread=0.20, timing_ms=9.0, detune_cents=4.2, hall_tier="rear_brass_perc", target_db=-4.8, use_compressor=True, eq_params={"hpf_on": 1.0, "hpf_freq": 175.0, "high_mid_freq": 2700.0, "high_mid_gain": 1.4, "high_shelf_freq": 9000.0, "high_shelf_gain": 1.2})
    trombones  = mk("32_trombones_6p_power.wav",     [("Brass - Performance/Trombones Marcato (looped).sfz", 0.0), ("Brass - Performance/Bass Trombone Solo Sustain (looped).sfz", -2.5)], (40, 74), bus="Grand Brass Bus", display_name="30 Tenor & Bass Trombones (6p)", color=[226, 148, 40], fader_db=0.8, hall_send_db=-7.5, pan=0.48, desks=2, pan_spread=0.20, timing_ms=10.0, detune_cents=4.5, hall_tier="rear_brass_perc", target_db=-4.6, eq_params={"hpf_on": 1.0, "hpf_freq": 56.0, "low_mid_freq": 250.0, "low_mid_gain": -2.0, "mid_freq": 900.0, "mid_gain": 1.4})
    tubas      = mk("33_concert_tubas_2p.wav",       ["Brass - Performance/Tuba Sustain (looped).sfz"], (28, 62), bus="Grand Brass Bus", display_name="31 Concert Tubas (2p)", color=[186, 116, 32], fader_db=-2.0, hall_send_db=-11.5, pan=0.66, desks=2, pan_spread=0.14, timing_ms=12.0, detune_cents=3.5, hall_tier="rear_brass_perc", target_db=-4.6, eq_params={"hpf_on": 1.0, "hpf_freq": 28.0, "low_shelf_freq": 72.0, "low_shelf_gain": 3.2, "low_mid_freq": 240.0, "low_mid_gain": -2.6})

    organ   = mk("34_cathedral_pipe_organ.wav", [("Organ/Pedal - Bourdon 16ft.sfz", -2.0), ("Organ/Great - Bourdon 16ft.sfz", -3.0), ("Organ/Great - Open Diapason 8ft.sfz", 0.0), ("Organ/Great - Principal 4ft.sfz", -2.5), ("Organ/Great - Fifteenth 2ft.sfz", -5.5)], (36, 91), bus="Organ Choir Bus", display_name="32 Cathedral Pipe Organ (5-Rank)", color=[164, 88, 246], fader_db=-4.4, hall_send_db=-5.5, pan=0.0, desks=1, timing_ms=4.0, detune_cents=1.0, hall_tier="cathedral_loft", target_db=-4.6, release_override=0.85, eq_params={"hpf_on": 1.0, "hpf_freq": 36.0, "low_shelf_freq": 68.0, "low_shelf_gain": 2.0, "low_mid_freq": 240.0, "low_mid_gain": -3.2, "high_mid_freq": 3400.0, "high_mid_gain": 1.2})
    choir_m = mk("35_male_opera_choir_40v.wav",   ["Chorus - Performance/Large Chorus.sfz"], (43, 66), bus="Organ Choir Bus", display_name="33 Male Opera Choir (40v)", color=[182, 108, 244], fader_db=-1.0, hall_send_db=-4.5, pan=0.24, desks=2, pan_spread=0.38, timing_ms=22.0, detune_cents=6.0, vib_rate=5.0, vib_depth=11.0, vib_delay=0.30, hall_tier="cathedral_loft", target_db=-4.8, eq_params={"hpf_on": 1.0, "hpf_freq": 110.0, "low_mid_freq": 290.0, "low_mid_gain": -1.8, "mid_freq": 1350.0, "mid_gain": 1.4, "high_mid_freq": 2900.0, "high_mid_gain": 1.6})
    choir_f = mk("36_female_opera_choir_40v.wav", ["Chorus - Performance/Large Chorus.sfz"], (67, 84), bus="Organ Choir Bus", display_name="34 Female Opera Choir (40v)", color=[218, 118, 248], fader_db=-0.8, hall_send_db=-4.5, pan=-0.24, desks=2, pan_spread=0.38, timing_ms=22.0, detune_cents=6.0, vib_rate=5.4, vib_depth=13.0, vib_delay=0.28, hall_tier="cathedral_loft", target_db=-4.8, eq_params={"hpf_on": 1.0, "hpf_freq": 180.0, "low_mid_freq": 360.0, "low_mid_gain": -1.4, "high_mid_freq": 3300.0, "high_mid_gain": 1.8, "high_shelf_freq": 9000.0, "high_shelf_gain": 2.4})
    choir_s = mk("37_staccato_choir_accents.wav", ["Chorus - Performance/Mixed Chorus.sfz"], (43, 84), bus="Organ Choir Bus", display_name="35 Staccato Choir Accents (80v)", color=[238, 96, 212], fader_db=2.6, hall_send_db=-5.5, pan=0.0, desks=2, pan_spread=0.45, timing_ms=11.0, detune_cents=5.0, hall_tier="cathedral_loft", target_db=-4.8, attack_override=0.055, release_override=0.36, offset_override=55000, veltrack_override=70.0, eq_params={"hpf_on": 1.0, "hpf_freq": 140.0, "low_mid_freq": 310.0, "low_mid_gain": -1.8, "high_mid_freq": 3100.0, "high_mid_gain": 2.4})

    timp  = mk("38_concert_timpani_rolls.wav",     ["Percussion/Timpani.sfz"], (36, 96), bus="Percussion Bus", display_name="36 Concert Timpani & Rolls", color=[218, 60, 72], fader_db=1.4, hall_send_db=-9.0, pan=-0.28, desks=1, timing_ms=3.5, detune_cents=0.5, hall_tier="rear_brass_perc", target_db=-4.2, use_compressor=True, eq_params={"hpf_on": 1.0, "hpf_freq": 30.0, "low_shelf_freq": 72.0, "low_shelf_gain": 3.8, "low_mid_freq": 250.0, "low_mid_gain": -2.2, "high_mid_freq": 2400.0, "high_mid_gain": 1.5})
    drums = mk("39_gran_cassa_military_snare.wav", ["Percussion/Bass Drum & Snare.sfz"], (48, 50), bus="Percussion Bus", display_name="37 Gran Cassa & Military Snare", color=[238, 84, 78], fader_db=2.0, hall_send_db=-9.5, pan=0.36, desks=2, pan_spread=0.22, timing_ms=5.0, detune_cents=0.0, hall_tier="rear_brass_perc", target_db=-4.0, use_compressor=True, eq_params={"hpf_on": 1.0, "hpf_freq": 28.0, "low_shelf_freq": 66.0, "low_shelf_gain": 3.6, "low_mid_freq": 260.0, "low_mid_gain": -1.8, "high_mid_freq": 3800.0, "high_mid_gain": 1.8})
    cymb  = mk("40_piatti_cymbals_tamtam.wav",     ["Percussion/Cymbals & Tamtam.sfz"], (48, 60), bus="Percussion Bus", display_name="38 Piatti Cymbals & Tam-Tam Gong", color=[248, 138, 96], fader_db=2.4, hall_send_db=-5.5, pan=-0.06, desks=1, timing_ms=4.0, detune_cents=0.0, hall_tier="rear_brass_perc", target_db=-4.4, eq_params={"hpf_on": 1.0, "hpf_freq": 120.0, "high_mid_freq": 4500.0, "high_mid_gain": 1.5, "high_shelf_freq": 9500.0, "high_shelf_gain": 2.6})

    all_tracks = [
        piano, harps, marimba, vibe, celes, conga,
        vln1_leg, vln1_stac, vln2_leg, vln2_stac, vla_leg, vla_stac,
        cel_leg, cel_stac, bas_leg, bas_stac, str_pizz, str_trem, solo_vln, solo_cel,
        s_flute, picc_fl, eng_horn, oboes, clarinets, bassoons,
        horns_hero, horns_sus, trumpets, trombones, tubas,
        organ, choir_m, choir_f, choir_s,
        timp, drums, cymb,
    ]

    for t in all_tracks:
        for beat, c1, c11 in [
            (0.0, 58, 78), (64.0, 76, 92), (160.0, 92, 104), (256.0, 114, 118),
            (384.0, 122, 124), (448.0, 127, 127), (526.0, 56, 76), (528.0, 52, 74),
            (590.0, 108, 114), (592.0, 122, 125), (688.0, 114, 118), (704.0, 68, 82), (723.0, 42, 48),
        ]:
            t.dyn(beat, c1, c11)

    for bar in range(cm.total_bars):
        ck, tr = chart[bar]
        r0, v0, a0 = SYMPHONIC_CHORDS[ck]
        root, voic, a8 = r0 + tr, [m + tr for m in v0], [m + tr for m in a0]
        b0 = bar * 4.0

        t_hit = root
        while t_hit < 36: t_hit += 12
        while t_hit > 48: t_hit -= 12
        t_cresc = t_hit + 48

        if bar < 16:  # I. Dawn Beneath the Mana Tree
            piano.note(root, b0, 3.9, 76, jitter_ms=4.0)
            piano.note(root + 12, b0 + 0.5, 3.4, 70, jitter_ms=5.0)
            for s, idx in [(1.0, 1), (1.5, 2), (2.0, 3), (2.5, 4), (3.0, 3), (3.5, 2)]:
                piano.note(voic[idx], b0 + s, 1.5, 66 if s in (1.0, 2.0) else 56, jitter_ms=6.0)
            if bar >= 8:
                piano.note(a8[4] + 12, b0 + 2.0, 1.8, 72, jitter_ms=5.0)
            if bar >= 4:
                for s in range(8):
                    harps.note(a8[s], b0 + s * 0.5, 1.6, 68 + (8 if s % 2 == 0 else 0), jitter_ms=5.0)
                if bar % 2 == 0:
                    celes.note(a8[4] + 12, b0, 2.2, 62, jitter_ms=5.0)
            if bar >= 6:
                vln1_leg.swell(b0, 4.0, 46, 74, 52, steps=6)
                vln2_leg.swell(b0, 4.0, 44, 70, 50, steps=6)
                cel_leg.swell(b0, 4.0, 46, 72, 52, steps=6)
                bas_leg.note(root, b0, 4.08, 62)
                cel_leg.note(voic[0], b0, 4.08, 66)
                vla_leg.note(voic[1], b0, 4.08, 62)
                vln2_leg.note(voic[2], b0, 4.08, 64)
                vln1_leg.note(voic[4] + 12, b0, 4.08, 68)
            if bar >= 10:
                choir_f.swell(b0, 4.0, 42, 70, 48, steps=6)
                choir_f.note(voic[4] + 12, b0, 4.1, 66)

        elif bar < 40:  # II. Wind Scene: 600 AD Ballad
            piano.note(root, b0, 2.0, 84, jitter_ms=4.0)
            piano.note(root + 12, b0 + 2.0, 1.9, 78, jitter_ms=4.0)
            for s in range(8):
                piano.note(a8[s], b0 + s * 0.5, 0.95, 76 if s % 2 == 0 else 64, jitter_ms=5.0)
            for s in range(4):
                str_pizz.note(root + 12 if s % 2 == 0 else voic[1 + (s % 3)], b0 + s, 0.5, 86 if s % 2 == 0 else 72, jitter_ms=4.0)
            if bar >= 24:
                for s in range(8):
                    marimba.note(a8[s], b0 + s * 0.5, 0.45, 76 if s % 2 == 0 else 60, jitter_ms=4.0)
                for off, p, v in [(0.0, 48, 82), (1.5, 50, 70), (2.0, 51, 78), (3.0, 52, 74), (3.5, 50, 66)]:
                    conga.note(p, b0 + off, 0.35, v, exact_pitch=True)
            bas_leg.note(root, b0, 4.0, 78)
            cel_leg.note(voic[0], b0, 4.0, 80)
            vla_leg.note(voic[1], b0, 4.0, 74)
            vln2_leg.note(voic[2], b0, 4.0, 76)
            clarinets.note(voic[2], b0, 3.8, 76)
            if bar >= 24:
                horns_sus.note(voic[1], b0, 3.9, 78)
                for s, idx in [(0.0, 0), (1.0, 2), (2.0, 4), (3.0, 6)]:
                    harps.note(a8[idx], b0 + s, 1.8, 76)

        elif bar < 64:  # III. Corridors of the Mana Forest
            for s in range(8):
                acc = [98, 72, 86, 94, 72, 88, 96, 78][s]
                marimba.note(a8[s], b0 + s * 0.5, 0.38, acc, jitter_ms=3.5)
                if s % 2 == 0:
                    vibe.note(a8[s] + 12, b0 + s * 0.5, 1.2, acc - 10, jitter_ms=4.0)
                harps.note(a8[s], b0 + s * 0.5, 1.0, acc - 8, jitter_ms=4.0)
            if bar % 2 == 0:
                celes.note(a8[5] + 12, b0 + 1.5, 1.5, 82)
                celes.note(a8[7] + 12, b0 + 3.5, 1.5, 78)
            piano.note(root, b0, 1.8, 92)
            piano.note(root + 12, b0 + 2.0, 1.8, 88)
            for s in range(8):
                piano.note(a8[(s + 2) % 8] + 12, b0 + s * 0.5, 0.65, 88 if s % 4 == 0 else 74, jitter_ms=3.5)
            for off, p, cv in [(0.0, 48, 96), (0.75, 51, 82), (1.5, 50, 92), (2.0, 48, 88), (2.5, 52, 84), (3.0, 51, 94), (3.5, 50, 80)]:
                conga.note(p, b0 + off, 0.30, cv, exact_pitch=True)
            for s in range(8):
                str_pizz.note(root + 12 if s % 2 == 0 else a8[s % 6], b0 + s * 0.5, 0.35, 92 if s % 2 == 0 else 74)
            bas_leg.note(root, b0, 3.95, 90)
            cel_leg.note(voic[0], b0, 3.95, 92)
            vla_leg.note(voic[1], b0, 3.95, 86)
            vln2_leg.note(voic[2], b0, 3.95, 88)
            clarinets.note(voic[2], b0, 3.8, 84)
            bassoons.note(root, b0, 3.8, 84)
            if bar >= 48:
                choir_f.swell(b0, 4.0, 66, 98, 74, steps=6)
                choir_f.note(voic[4] + 12, b0, 4.05, 92)
                choir_f.note(voic[3] + 12, b0, 4.05, 84)
                timp.note(t_hit, b0, 1.0, 92, exact_pitch=True)
                timp.note(t_hit, b0 + 2.5, 0.8, 86, exact_pitch=True)
            if bar == 63:
                timp.note(t_cresc, b0, 3.95, 120, exact_pitch=True)
                cymb.note(48, b0, 3.95, 116, exact_pitch=True)
                drums.note(50, b0, 3.95, 114, exact_pitch=True)

        elif bar < 96:  # IV. Scars of Time: Adventure Across Eras
            if bar in (64, 72, 80, 88):
                cymb.note(55, b0, 3.5, 120, exact_pitch=True)
                drums.note(48, b0, 1.8, 118, exact_pitch=True)
            piano.note(root, b0, 0.9, 108)
            piano.note(root + 12, b0, 0.9, 110)
            piano.note(root, b0 + 2.0, 0.9, 104)
            piano.note(root + 12, b0 + 2.0, 0.9, 106)
            for s in range(8):
                piano.note(a8[s], b0 + s * 0.5, 0.45, 96 if s % 2 == 0 else 80, jitter_ms=3.0)
                acc = [114, 80, 96, 84, 110, 80, 98, 88][s]
                bas_stac.note(root, b0 + s * 0.5, 0.30, acc, jitter_ms=3.0)
                cel_stac.note(a8[s % 6], b0 + s * 0.5, 0.30, acc, jitter_ms=3.0)
                vla_stac.note(voic[1 + (s % 3)], b0 + s * 0.5, 0.28, acc - 6, jitter_ms=3.2)
                vln2_stac.note(voic[2 + (s % 2)], b0 + s * 0.5, 0.26, acc - 8, jitter_ms=3.2)
                marimba.note(a8[s] + 12, b0 + s * 0.5, 0.32, 92 if s % 2 == 0 else 74)
            bas_leg.note(root, b0, 3.95, 106)
            cel_leg.note(voic[0], b0, 3.95, 104)
            vla_leg.note(voic[1], b0, 3.95, 98)
            vln2_leg.note(voic[2], b0, 3.95, 102)
            if bar >= 80:
                str_trem.note(voic[4] + 12, b0, 3.98, 108)
            bassoons.note(root, b0, 3.8, 102)
            clarinets.note(voic[2], b0, 3.8, 94)
            tubas.note(root, b0, 1.85, 110)
            trombones.note(voic[1], b0, 1.6, 108)
            trombones.note(voic[2], b0 + 2.0, 1.4, 106)
            horns_sus.note(voic[1], b0, 3.9, 100)
            if bar >= 72:
                choir_m.swell(b0, 4.0, 84, 114, 92, steps=6)
                choir_f.swell(b0, 4.0, 86, 116, 94, steps=6)
                choir_m.note(root + 12, b0, 4.05, 110)
                choir_f.note(voic[4] + 12, b0, 4.05, 112)
            if bar == 95:
                timp.note(t_cresc, b0, 3.95, 126, exact_pitch=True)
                drums.note(50, b0, 3.95, 124, exact_pitch=True)
                cymb.note(48, b0, 3.95, 122, exact_pitch=True)
                add_harp_glissando(harps, [52, 54, 55, 57, 59, 60, 63, 64, 66, 67, 69, 71, 72, 75, 76, 79, 83, 88], b0 + 1.5, 2.4, 92)
            else:
                for off, dur, v in [(0.0, 0.7, 114), (1.5, 0.5, 98), (2.0, 0.7, 106), (3.5, 0.4, 110)]:
                    timp.note(t_hit, b0 + off, dur, v, exact_pitch=True)
                drums.note(48, b0, 0.8, 112, exact_pitch=True)
                drums.note(48, b0 + 2.0, 0.8, 104, exact_pitch=True)
                for off, sv in [(0.0, 84), (1.0, 108), (1.5, 82), (2.0, 92), (3.0, 112), (3.5, 90)]:
                    drums.note(49, b0 + off, 0.25, sv, exact_pitch=True)
                conga.note(48, b0 + 0.5, 0.25, 92, exact_pitch=True)
                conga.note(51, b0 + 2.5, 0.25, 96, exact_pitch=True)

        elif bar < 132:  # V. Dance of the Eclipse (Em -> F#m)
            is_lift = bar >= 112
            v_pow = 124 if is_lift else 118
            if bar in (96, 104, 112, 120, 128):
                cymb.note(55, b0, 3.8, 126, exact_pitch=True)
                if bar in (96, 112):
                    cymb.note(57 if bar == 96 else 60, b0 + 0.02, 5.5, 122, exact_pitch=True)
                drums.note(48, b0, 2.0, 126, exact_pitch=True)
            for off, p, v in [(0.0, root, 120), (0.0, root + 12, 122), (1.5, root + 12, 116), (2.0, root, 118), (3.0, root + 12, 120)]:
                piano.note(p, b0 + off, 0.55, v)
            for s in range(8):
                piano.note(a8[s] + 12, b0 + s * 0.5, 0.35, 114 if s % 2 == 0 else 96, jitter_ms=2.5)
                acc = [124, 86, 104, 118, 88, 102, 122, 96][s]
                bas_stac.note(root, b0 + s * 0.5, 0.28, acc, jitter_ms=2.8)
                cel_stac.note(a8[s % 6], b0 + s * 0.5, 0.28, acc, jitter_ms=2.8)
                vla_stac.note(voic[1 + (s % 3)], b0 + s * 0.5, 0.26, acc - 4, jitter_ms=3.0)
                vln2_stac.note(voic[2 + (s % 2)], b0 + s * 0.5, 0.24, acc - 6, jitter_ms=3.0)
                if is_lift or bar % 2 == 1:
                    vln1_stac.note(voic[4] + 12, b0 + s * 0.5, 0.22, acc - 4, jitter_ms=2.8)
                clarinets.note(a8[s] + 12, b0 + s * 0.5, 0.38, 104 if s % 2 == 0 else 82)
            bas_leg.note(root, b0, 3.95, v_pow)
            cel_leg.note(voic[0], b0, 3.95, v_pow)
            vla_leg.note(voic[1], b0, 3.95, v_pow - 4)
            vln2_leg.note(voic[2], b0, 3.95, v_pow - 2)
            str_trem.note(voic[4] + 12, b0, 3.98, v_pow)
            bassoons.note(root, b0, 3.9, v_pow - 4)
            tubas.note(root, b0, 1.8, v_pow)
            tubas.note(root, b0 + 2.0, 1.8, v_pow - 4)
            trombones.note(voic[1], b0, 1.4, v_pow)
            trombones.note(voic[2], b0, 1.4, v_pow - 2)
            trombones.note(voic[1], b0 + 2.0, 0.9, v_pow)
            trombones.note(voic[2], b0 + 3.0, 0.8, v_pow)
            horns_sus.note(voic[1], b0, 3.9, v_pow - 6)
            organ.note(root, b0, 3.9, v_pow)
            for m in voic[1:4]:
                organ.note(m, b0, 3.9, v_pow - 6)
            choir_m.swell(b0, 4.0, v_pow - 20, min(127, v_pow + 3), v_pow - 12, steps=6)
            choir_f.swell(b0, 4.0, v_pow - 18, min(127, v_pow + 3), v_pow - 10, steps=6)
            choir_m.note(root + 12, b0, 4.05, v_pow)
            choir_f.note(voic[4] + 12, b0, 4.05, v_pow)
            if bar % 2 == 0 or is_lift:
                for bo, dur in [(0.0, 0.45), (1.5, 0.45), (3.0, 0.80)]:
                    choir_s.note(root + 12, b0 + bo, dur, v_pow)
                    choir_s.note(voic[4] + 12, b0 + bo, dur, v_pow - 2)
            if bar == 111:
                timp.note(t_cresc, b0, 3.95, 127, exact_pitch=True)
                drums.note(50, b0, 3.95, 126, exact_pitch=True)
                cymb.note(48, b0, 3.95, 124, exact_pitch=True)
            elif bar < 130:
                for off, dur, v in [(0.0, 0.65, 122), (1.5, 0.45, 108), (2.0, 0.65, 116), (3.0, 0.45, 112), (3.5, 0.40, 120)]:
                    timp.note(t_hit, b0 + off, dur, v, exact_pitch=True)
                drums.note(48, b0, 0.8, 120, exact_pitch=True)
                drums.note(48, b0 + 2.0, 0.8, 114, exact_pitch=True)
                for off, sv in [(0.0, 94), (0.5, 76), (1.0, 116), (1.5, 88), (2.0, 100), (2.5, 84), (3.0, 122), (3.5, 98)]:
                    drums.note(49, b0 + off, 0.25, sv, exact_pitch=True)
            elif bar == 131:
                add_harp_glissando(harps, [83, 81, 79, 76, 74, 71, 69, 67, 64, 62, 59, 55], b0 + 0.4, 3.2, 82)

        elif bar < 148:  # VI. Nocturne: To Far Away Times
            piano.note(root, b0, 3.9, 76, jitter_ms=5.0)
            for s, idx in [(0.5, 0), (1.0, 1), (1.5, 2), (2.0, 3), (2.5, 4), (3.0, 3), (3.5, 2)]:
                piano.note(voic[idx], b0 + s, 1.6, 68 if s in (1.0, 2.0) else 58, jitter_ms=6.5)
            if bar >= 136:
                for s in range(4):
                    harps.note(a8[s * 2], b0 + s, 2.0, 70, jitter_ms=5.0)
                celes.note(a8[5] + 12, b0 + 2.0, 2.0, 62)
            if bar >= 140:
                vln2_leg.swell(b0, 4.0, 46, 78, 56, steps=6)
                vla_leg.swell(b0, 4.0, 46, 76, 54, steps=6)
                cel_leg.swell(b0, 4.0, 48, 80, 58, steps=6)
                bas_leg.note(root, b0, 4.08, 66)
                cel_leg.note(voic[0], b0, 4.08, 72)
                vla_leg.note(voic[1], b0, 4.08, 68)
                vln2_leg.note(voic[2], b0, 4.08, 70)
                choir_f.swell(b0, 4.0, 48, 82, 60, steps=6)
                choir_f.note(voic[4] + 12, b0, 4.1, 76)
                horns_sus.note(voic[1], b0, 3.9, 72)
            if bar == 147:
                timp.note(t_cresc, b0, 3.95, 120, exact_pitch=True)
                cymb.note(48, b0, 3.95, 116, exact_pitch=True)
                add_harp_glissando(harps, [50, 52, 54, 57, 59, 62, 64, 66, 69, 71, 74, 76, 78, 81, 83, 86], b0 + 1.5, 2.4, 88)

        elif bar < 172:  # VII. Legend of the Mana Tree (D Major Sunrise Triumph)
            v_fi = 122 if bar >= 164 else 116
            if bar in (148, 156, 164):
                cymb.note(55, b0, 4.2, 124, exact_pitch=True)
                drums.note(48, b0, 2.2, 122, exact_pitch=True)
                timp.note(t_hit, b0, 2.2, 122, exact_pitch=True)
            piano.note(root, b0, 3.9, 112)
            piano.note(root + 12, b0, 3.9, 110)
            for s in range(8):
                piano.note(a8[s] + 12, b0 + s * 0.5, 0.85, 104 if s % 2 == 0 else 88, jitter_ms=3.5)
                harps.note(a8[s], b0 + s * 0.5, 1.4, 96 if s % 2 == 0 else 82)
                marimba.note(a8[s], b0 + s * 0.5, 0.45, 92 if s % 2 == 0 else 76)
                if s % 2 == 0:
                    vibe.note(a8[s] + 12, b0 + s * 0.5, 1.4, 86)
                    celes.note(a8[s] + 12, b0 + s * 0.5, 1.8, 84)
            bas_leg.note(root, b0, 4.05, v_fi)
            cel_leg.note(voic[0], b0, 4.05, v_fi)
            vla_leg.note(voic[1], b0, 4.05, v_fi - 4)
            vln2_leg.note(voic[2], b0, 4.05, v_fi - 2)
            str_trem.note(voic[4] + 12, b0, 4.05, v_fi - 6)
            bassoons.note(root, b0, 4.0, v_fi - 6)
            clarinets.note(voic[2], b0, 4.0, v_fi - 6)
            oboes.note(voic[3], b0, 4.0, v_fi - 6)
            tubas.note(root, b0, 3.95, v_fi)
            trombones.note(voic[1], b0, 3.95, v_fi - 2)
            trombones.note(voic[2], b0, 3.95, v_fi - 4)
            horns_sus.note(voic[1], b0, 4.0, v_fi - 4)
            organ.note(root, b0, 4.0, v_fi - 4)
            for m in voic[1:4]:
                organ.note(m, b0, 4.0, v_fi - 10)
            choir_m.swell(b0, 4.0, v_fi - 16, min(127, v_fi + 3), v_fi - 8, steps=6)
            choir_f.swell(b0, 4.0, v_fi - 14, min(127, v_fi + 3), v_fi - 6, steps=6)
            choir_m.note(root + 12, b0, 4.08, v_fi)
            choir_m.note(voic[2], b0, 4.08, v_fi - 4)
            choir_f.note(voic[4] + 12, b0, 4.08, v_fi)
            choir_f.note(voic[3] + 12, b0, 4.08, v_fi - 4)
            if bar == 171:
                timp.note(t_cresc, b0, 3.95, 126, exact_pitch=True)
                cymb.note(48, b0, 3.95, 122, exact_pitch=True)
                drums.note(50, b0, 3.95, 120, exact_pitch=True)
            else:
                timp.note(t_hit, b0, 1.5, 114, exact_pitch=True)
                timp.note(t_hit, b0 + 2.0, 1.5, 108, exact_pitch=True)
                drums.note(48, b0, 1.5, 110, exact_pitch=True)
                drums.note(49, b0 + 1.0, 0.3, 98, exact_pitch=True)
                drums.note(49, b0 + 3.0, 0.3, 104, exact_pitch=True)

        else:  # VIII. Epilogue: Seed of the World Tree
            if bar == 172:
                cymb.note(55, b0, 5.0, 124, exact_pitch=True)
                cymb.note(57, b0 + 0.04, 7.0, 118, exact_pitch=True)
                timp.note(38, b0, 4.0, 124, exact_pitch=True)
                drums.note(48, b0, 3.0, 120, exact_pitch=True)
            if bar < 176:
                v_ep = 120 - (bar - 172) * 14
                bas_leg.note(root, b0, 4.05, v_ep)
                cel_leg.note(voic[0], b0, 4.05, v_ep)
                vla_leg.note(voic[1], b0, 4.05, v_ep - 4)
                vln2_leg.note(voic[2], b0, 4.05, v_ep - 2)
                vln1_leg.note(voic[4] + 12, b0, 4.05, v_ep)
                horns_sus.note(voic[1], b0, 4.0, v_ep - 6)
                trombones.note(voic[1], b0, 3.9, v_ep - 8)
                tubas.note(root, b0, 3.9, v_ep - 8)
                choir_m.note(root + 12, b0, 4.08, v_ep - 4)
                choir_f.note(voic[4] + 12, b0, 4.08, v_ep - 2)
                piano.note(root, b0, 3.9, v_ep - 6)
                for s in range(8):
                    piano.note(a8[s], b0 + s * 0.5, 1.4, max(54, v_ep - 22))
                    harps.note(a8[s], b0 + s * 0.5, 1.8, max(56, v_ep - 20))
            elif bar < 179:
                v_sun = 82 - (bar - 176) * 8
                piano.note(root, b0, 3.9, v_sun)
                for s, idx in [(0.5, 0), (1.0, 1), (1.5, 2), (2.0, 3), (2.5, 4), (3.0, 3)]:
                    piano.note(voic[idx], b0 + s, 2.0, v_sun - 10, jitter_ms=6.0)
                for s in range(4):
                    harps.note(a8[s * 2], b0 + s, 2.4, v_sun - 8)
                celes.note(a8[5] + 12, b0 + 2.0, 2.5, v_sun - 14)
                vln1_leg.note(voic[4] + 12, b0, 4.1, v_sun - 14)
                cel_leg.note(voic[0], b0, 4.1, v_sun - 14)
                choir_f.note(voic[4] + 12, b0, 4.1, v_sun - 16)
            elif bar == 179:
                for off, p, v in [(0.0, 38, 88), (0.12, 50, 82), (0.24, 57, 78), (0.36, 64, 76), (0.48, 66, 78), (0.70, 74, 80)]:
                    piano.note(p, b0 + off, 7.0 - off, v)
                for i, m in enumerate([50, 54, 57, 62, 64, 66, 69, 74, 78, 86]):
                    harps.note(m, b0 + 0.3 + i * 0.26, 4.8, 80 - i * 3)
                    if m >= 62:
                        celes.note(m + 12, b0 + 0.5 + i * 0.26, 4.8, 72 - i * 3)
                vln1_leg.note(74, b0, 6.8, 74)
                vln2_leg.note(66, b0, 6.8, 68)
                cel_leg.note(50, b0, 6.8, 72)
                bas_leg.note(38, b0, 6.8, 68)
                s_flute.note(78, b0 + 0.4, 6.0, 72)
                choir_f.note(74, b0, 6.8, 72)
                choir_f.note(78, b0, 6.8, 66)

    # Lead Melodies & Thematic Handoffs
    place_melody(piano,    0, MANA_DAWN_8BAR, 0, 86)
    place_melody(solo_cel, 4, MANA_DAWN_8BAR[14:], 0, 88, oct_shift=-12)
    place_melody(s_flute,  8, MANA_DAWN_8BAR, 0, 92)
    place_melody(solo_cel, 8, MANA_DAWN_8BAR, 0, 86, oct_shift=-12)

    place_melody(piano,    16, WIND_SCENE_8BAR, -5, 96)
    place_melody(solo_cel, 16, WIND_SCENE_8BAR, -5, 90, oct_shift=-12)
    place_melody(s_flute,  24, WIND_SCENE_8BAR, -5, 96)
    place_melody(oboes,    24, WIND_SCENE_8BAR, -5, 88)
    place_melody(piano,    32, WIND_SCENE_8BAR, -5, 98)
    place_melody(vln1_leg, 32, WIND_SCENE_8BAR, -5, 98)
    place_melody(s_flute,  32, WIND_SCENE_8BAR, -5, 92)

    place_melody(piano,     40, CORRIDORS_MANA_8BAR, 2, 102)
    place_melody(s_flute,   48, CORRIDORS_MANA_8BAR, 2, 100)
    place_melody(piano,     48, CORRIDORS_MANA_8BAR, 2, 92)
    place_melody(vln1_leg,  56, CORRIDORS_MANA_8BAR, 2, 108)
    place_melody(horns_hero,56, CORRIDORS_MANA_8BAR, 2, 102, oct_shift=-12)
    place_melody(picc_fl,   56, CORRIDORS_MANA_8BAR, 2, 96)

    place_melody(solo_vln,   64, SCARS_ADVENTURE_8BAR, 0, 114)
    place_melody(vln1_leg,   72, SCARS_ADVENTURE_8BAR, 0, 116)
    place_melody(horns_hero, 72, SCARS_ADVENTURE_8BAR, 0, 116, oct_shift=-12)
    place_melody(trumpets,   72, SCARS_ADVENTURE_8BAR, 0, 110)
    place_melody(vln1_leg,   80, SCARS_ADVENTURE_8BAR, 0, 120)
    place_melody(solo_vln,   80, SCARS_ADVENTURE_8BAR, 0, 116)
    place_melody(horns_hero, 80, SCARS_ADVENTURE_8BAR, 0, 120, oct_shift=-12)
    place_melody(trumpets,   80, SCARS_ADVENTURE_8BAR, 0, 116)
    place_melody(picc_fl,    80, SCARS_ADVENTURE_8BAR, 0, 112)
    place_melody(vln1_leg,   88, SCARS_ADVENTURE_8BAR, 0, 122)
    place_melody(horns_hero, 88, SCARS_ADVENTURE_8BAR, 0, 122, oct_shift=-12)

    place_melody(vln1_leg,   96,  ECLIPSE_DANCE_8BAR, 2, 122)
    place_melody(horns_hero, 96,  ECLIPSE_DANCE_8BAR, 2, 120, oct_shift=-12)
    place_melody(trumpets,   96,  ECLIPSE_DANCE_8BAR, 2, 118)
    place_melody(solo_vln,   104, ECLIPSE_DANCE_8BAR, 2, 122)
    place_melody(piano,      104, ECLIPSE_DANCE_8BAR, 2, 120)
    place_melody(oboes,      104, ECLIPSE_DANCE_8BAR, 2, 114)
    place_melody(vln1_leg,   112, ECLIPSE_DANCE_8BAR, 4, 126)
    place_melody(solo_vln,   112, ECLIPSE_DANCE_8BAR, 4, 124)
    place_melody(horns_hero, 112, ECLIPSE_DANCE_8BAR, 4, 126, oct_shift=-12)
    place_melody(trumpets,   112, ECLIPSE_DANCE_8BAR, 4, 124)
    place_melody(picc_fl,    112, ECLIPSE_DANCE_8BAR, 4, 120)
    place_melody(vln1_leg,   120, SCARS_ADVENTURE_8BAR, 4, 126)
    place_melody(horns_hero, 120, SCARS_ADVENTURE_8BAR, 4, 126, oct_shift=-12)
    place_melody(trumpets,   120, SCARS_ADVENTURE_8BAR, 4, 124)

    place_melody(piano,    132, NOCTURNE_8BAR, 0, 94)
    place_melody(solo_cel, 132, NOCTURNE_8BAR, 0, 88, oct_shift=-12)
    place_melody(s_flute,  136, NOCTURNE_8BAR[14:], 0, 86)
    place_melody(piano,    140, NOCTURNE_8BAR, 0, 96)
    place_melody(solo_vln, 140, NOCTURNE_8BAR, 0, 94)
    place_melody(solo_cel, 140, NOCTURNE_8BAR, 0, 90, oct_shift=-12)
    place_melody(eng_horn, 140, NOCTURNE_8BAR, 0, 86, oct_shift=-12)

    place_melody(vln1_leg,   148, MANA_TRIUMPH_12BAR, 0, 124)
    place_melody(horns_hero, 148, MANA_TRIUMPH_12BAR, 0, 124, oct_shift=-12)
    place_melody(trumpets,   148, MANA_TRIUMPH_12BAR, 0, 120, oct_shift=-12)
    place_melody(vln1_leg,   160, MANA_TRIUMPH_12BAR, 0, 127)
    place_melody(solo_vln,   160, MANA_TRIUMPH_12BAR, 0, 122)
    place_melody(horns_hero, 160, MANA_TRIUMPH_12BAR, 0, 127, oct_shift=-12)
    place_melody(trumpets,   160, MANA_TRIUMPH_12BAR, 0, 126, oct_shift=-12)
    place_melody(picc_fl,    160, MANA_TRIUMPH_12BAR, 0, 120)
    place_melody(piano,      160, MANA_TRIUMPH_12BAR, 0, 116)

    farewell = [(0.0, 86, 2.0), (2.0, 81, 2.0), (4.0, 82, 2.0), (6.0, 86, 2.0), (8.0, 84, 2.0), (10.0, 79, 2.0), (12.0, 78, 4.0)]
    place_melody(vln1_leg,   172, farewell, 0, 112)
    place_melody(horns_hero, 172, farewell, 0, 110, oct_shift=-12)
    place_melody(s_flute,    176, [(0.0, 74, 1.5), (1.5, 76, 0.5), (2.0, 78, 2.0), (4.0, 79, 2.0), (6.0, 78, 2.0), (8.0, 76, 2.0), (10.0, 74, 2.0)], 0, 82)

    for pbar, base_m in [(63, 69), (95, 71), (111, 73), (147, 74)]:
        add_brass_fanfare_pickup(trumpets, horns_hero, pbar, base_m)

    key_changes = [
        {"sec": 0.0, "key": "D minor"}, {"sec": 48.0, "key": "A minor"},
        {"sec": 108.0, "key": "E minor"}, {"sec": 156.0, "key": "D minor"},
        {"sec": 216.0, "key": "E minor"}, {"sec": 242.667, "key": "F# minor"},
        {"sec": 276.0, "key": "G major"}, {"sec": 324.0, "key": "D major"},
    ]
    markers = [
        {"sec": seg["start_sec"], "name": f"{seg['name']} ({int(seg['bpm'])} BPM · {seg['key']})"}
        for seg in cm.segments
    ] + [{"sec": 420.0, "name": "End (7:00.000)"}]

    return write_score_project(
        out_json,
        title="Chronicles of the Mana Tree — Echoes Across Time (7-Min Symphony)",
        conductor=cm,
        tracks=all_tracks,
        key_changes=key_changes,
        markers=markers,
        metadata={
            "title": "Chronicles of the Mana Tree — Echoes Across Time (7-Min Symphony)",
            "artist": "Angelic Concerto — 200-Person Symphony & Concert Grand Piano",
            "album": "Angelic Concerto Reference Suite",
            "genre": "Orchestral JRPG Soundtrack",
            "comment": "Reference sample: https://soundcloud.com/wonaldo/chronicles-of-the-mana-tree",
        },
    )


if __name__ == "__main__":
    import sys
    compose(sys.argv[1] if len(sys.argv) > 1 else "output/chronicles_score.json")
