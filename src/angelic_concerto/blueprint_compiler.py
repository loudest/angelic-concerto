"""Safe declarative Symphonic Blueprint -> N-Size (16..200) Symphonic Score Compiler."""

import json
import math
import random
from typing import Optional, Union

from .composer import (
    SYMPHONIC_CHORDS,
    ConductorMap,
    OrchTrack,
    add_brass_fanfare_pickup,
    add_harp_glissando,
    place_melody,
    write_score_project,
)
from .symphony_size import build_symphony_profile, scale_score_for_symphony_size
from .validator import validate_blueprint

# Extended chord aliases so blueprints can use either Chrono/Mana or Final Fantasy symbols
BLUEPRINT_CHORDS = dict(SYMPHONIC_CHORDS)
BLUEPRINT_CHORDS["IVMaj"] = SYMPHONIC_CHORDS["IV_dor"]
BLUEPRINT_CHORDS["trit"] = (32, [44, 50, 56, 62, 65], [44, 50, 56, 62, 65, 62, 56, 50])

DEFAULT_MELODIES = {
    "pastoral": [
        (0.0, 69, 1.0), (1.0, 74, 1.5), (2.5, 76, 0.5), (3.0, 77, 1.0),
        (4.0, 79, 1.5), (5.5, 77, 0.5), (6.0, 76, 1.0), (7.0, 71, 1.0),
        (8.0, 74, 1.0), (9.0, 77, 1.0), (10.0, 81, 1.5), (11.5, 79, 0.5),
        (12.0, 79, 2.0), (14.0, 76, 1.0), (15.0, 72, 1.0),
    ],
    "forest": [
        (0.0, 74, 0.75), (0.75, 77, 0.75), (1.5, 81, 0.5), (2.0, 79, 1.0), (3.0, 76, 1.0),
        (4.0, 79, 0.75), (4.75, 83, 0.75), (5.5, 81, 0.5), (6.0, 79, 1.0), (7.0, 74, 1.0),
        (8.0, 77, 0.75), (8.75, 81, 0.75), (9.5, 86, 0.5), (10.0, 84, 1.0), (11.0, 81, 1.0),
        (12.0, 79, 1.5), (13.5, 83, 0.5), (14.0, 81, 1.0), (15.0, 79, 1.0),
    ],
    "adventure": [
        (0.0, 74, 0.5), (0.5, 77, 0.5), (1.0, 81, 1.0), (2.0, 79, 0.5), (2.5, 77, 0.5), (3.0, 76, 1.0),
        (4.0, 76, 0.75),(4.75, 79, 0.75),(5.5, 84, 0.5), (6.0, 81, 1.0), (7.0, 79, 1.0),
        (8.0, 82, 1.0), (9.0, 81, 0.5), (9.5, 79, 0.5), (10.0, 77, 1.0), (11.0, 74, 1.0),
        (12.0, 76, 0.75),(12.75, 79, 0.75),(13.5, 81, 0.5), (14.0, 84, 1.0), (15.0, 86, 1.0),
    ],
    "battle": [
        (0.0, 74, 1.5), (1.5, 81, 1.5), (3.0, 79, 0.5), (3.5, 77, 0.5),
        (4.0, 82, 1.5), (5.5, 81, 0.5), (6.0, 79, 1.0), (7.0, 77, 1.0),
        (8.0, 79, 1.0), (9.0, 84, 1.5), (10.5, 82, 0.5), (11.0, 81, 0.5), (11.5, 79, 0.5),
        (12.0, 81, 2.5), (14.5, 77, 0.75), (15.25, 74, 0.75),
    ],
    "nocturne": [
        (0.0, 71, 1.5), (1.5, 74, 0.5), (2.0, 79, 1.5), (3.5, 78, 0.5),
        (4.0, 76, 2.0), (6.0, 71, 1.0), (7.0, 74, 1.0),
        (8.0, 72, 1.5), (9.5, 74, 0.5), (10.0, 76, 1.0), (11.0, 79, 1.0),
        (12.0, 78, 2.5), (14.5, 74, 1.5),
    ],
    "triumph": [
        (0.0, 74, 1.0), (1.0, 76, 1.0), (2.0, 78, 1.0), (3.0, 81, 1.0),
        (4.0, 83, 1.5), (5.5, 81, 0.5), (6.0, 78, 1.0), (7.0, 74, 1.0),
        (8.0, 79, 1.0), (9.0, 83, 1.0), (10.0, 86, 1.5), (11.5, 83, 0.5),
        (12.0, 81, 2.5), (14.5, 79, 0.5), (15.0, 78, 0.5), (15.5, 76, 0.5),
    ],
    "omen": [
        (0.0, 62, 2.0), (2.0, 65, 2.0), (4.0, 63, 2.0), (6.0, 62, 2.0),
        (8.0, 65, 2.0), (10.0, 69, 2.0), (12.0, 68, 2.0), (14.0, 61, 2.0),
    ],
    "epilogue": [
        (0.0, 74, 2.0), (2.0, 76, 2.0), (4.0, 78, 2.0), (6.0, 81, 2.0),
        (8.0, 79, 2.0), (10.0, 78, 2.0), (12.0, 74, 4.0),
    ],
}


def compile_blueprint_to_score(
    blueprint: dict,
    out_json: str,
    seed: int = 2026,
    symphony_size: Optional[Union[int, str]] = None,
) -> dict:
    """
    Safely compile a declarative AI-authored Symphonic Blueprint JSON into a scaled
    N-musician (16..200) Sonatina Symphonic Orchestra score.json (zero arbitrary code exec).
    """
    bp_errs = validate_blueprint(blueprint)
    if bp_errs:
        raise ValueError(f"Invalid symphonic blueprint: {bp_errs}")
    rng = random.Random(seed)
    resolved_size_arg = symphony_size if symphony_size is not None else blueprint.get("symphony_size")
    size_profile = build_symphony_profile(resolved_size_arg)
    movements = blueprint["movements"]

    seg_tuples = []
    cur_bar = 0
    for mv in movements:
        nb = int(mv["bars"])
        seg_tuples.append((
            mv["name"], cur_bar, nb, float(mv["bpm"]),
            float(mv.get("rubato_ms", 12.0)), mv.get("key", "D minor"),
        ))
        cur_bar += nb

    cm = ConductorMap(seg_tuples, sample_rate=48000)

    def mk(*args, **kwargs):
        kwargs.setdefault("rng", rng)
        return OrchTrack(cm, *args, **kwargs)

    # Full 200-Person Real SSO Symphonic Palette (27 core tracks covering every orchestral family!)
    piano     = mk("01_concert_grand_piano.wav",    ["Grand Piano/Grand Piano.sfz"], (21, 108), bus="Solo Piano Bus", display_name="01 Concert Grand Piano", color=[118, 198, 255], fader_db=3.2, hall_send_db=-7.0, pan=-0.14, desks=1, timing_ms=3.0, detune_cents=0.4, hall_tier="stage_spotlight", target_db=-4.4, release_override=0.90, veltrack_override=85.0, use_compressor=True, eq_params={"hpf_on": 1.0, "hpf_freq": 48.0, "low_mid_freq": 265.0, "low_mid_gain": -1.6, "high_mid_freq": 3100.0, "high_mid_gain": 1.8, "high_shelf_freq": 9500.0, "high_shelf_gain": 2.0})
    harps     = mk("02_dual_concert_harps.wav",     ["Concert Harp.sfz"], (36, 96), bus="Mana Magic Bus", display_name="02 Dual Concert Harps", color=[82, 228, 248], fader_db=3.8, hall_send_db=-5.5, echo_send_db=-8.5, pan=-0.50, desks=2, pan_spread=0.24, timing_ms=6.5, detune_cents=2.2, hall_tier="mid_winds_keys", target_db=-5.0, eq_params={"hpf_on": 1.0, "hpf_freq": 105.0, "high_mid_freq": 3600.0, "high_mid_gain": 2.0, "high_shelf_freq": 9000.0, "high_shelf_gain": 2.4})
    marimba   = mk("03_mana_marimba.wav",           ["Percussion/Marimba Hits.sfz"], (36, 96), bus="Mana Magic Bus", display_name="03 Concert Marimba", color=[96, 232, 152], fader_db=0.6, hall_send_db=-8.5, pan=-0.34, desks=1, timing_ms=3.5, detune_cents=1.0, hall_tier="mid_winds_keys", target_db=-4.8, eq_params={"hpf_on": 1.0, "hpf_freq": 90.0, "low_mid_freq": 280.0, "low_mid_gain": -1.4, "high_mid_freq": 2600.0, "high_mid_gain": 1.6})
    celes     = mk("04_crystal_celesta.wav",        ["Percussion/Celeste.sfz"], (60, 108), bus="Mana Magic Bus", display_name="04 Crystal Celesta", color=[152, 242, 255], fader_db=2.2, hall_send_db=-5.0, echo_send_db=-7.5, pan=0.28, desks=1, timing_ms=4.0, detune_cents=1.0, hall_tier="mid_winds_keys", target_db=-5.6, release_override=1.8, eq_params={"hpf_on": 1.0, "hpf_freq": 260.0, "high_mid_freq": 4200.0, "high_mid_gain": 1.6, "high_shelf_freq": 9000.0, "high_shelf_gain": 2.5})

    vln1_leg  = mk("05_violins1_legato_32p.wav",    ["Strings - Performance/1st Violins Sustain.sfz"],  (55, 96), bus="High Strings Bus", display_name="05 Violins I Legato (32p)", color=[248, 200, 74], fader_db=2.2, hall_send_db=-7.5, pan=-0.64, desks=3, pan_spread=0.18, timing_ms=13.0, detune_cents=5.0, vib_rate=5.3, vib_depth=14.0, vib_delay=0.22, hall_tier="front_strings", target_db=-4.8, auto_sustain_loop=True, use_compressor=True, eq_params={"hpf_on": 1.0, "hpf_freq": 175.0, "low_mid_freq": 350.0, "low_mid_gain": -1.5, "high_mid_freq": 3600.0, "high_mid_gain": 1.5, "high_shelf_freq": 9500.0, "high_shelf_gain": 2.4})
    vln1_stac = mk("06_violins1_staccato_32p.wav",  ["Strings - Performance/1st Violins Staccato.sfz"], (55, 96), bus="High Strings Bus", display_name="06 Violins I Staccato (32p)", color=[240, 182, 62], fader_db=2.0, hall_send_db=-9.5, pan=-0.60, desks=3, pan_spread=0.16, timing_ms=5.5, detune_cents=4.0, hall_tier="front_strings", target_db=-5.2, eq_params={"hpf_on": 1.0, "hpf_freq": 190.0, "high_mid_freq": 3200.0, "high_mid_gain": 1.8})
    vln2_leg  = mk("07_violins2_legato_28p.wav",    ["Strings - Performance/2nd Violins Sustain.sfz"],  (55, 96), bus="High Strings Bus", display_name="07 Violins II Legato (28p)", color=[234, 174, 58], fader_db=-1.8, hall_send_db=-7.5, pan=-0.34, desks=3, pan_spread=0.18, timing_ms=14.0, detune_cents=5.2, vib_rate=5.1, vib_depth=12.0, vib_delay=0.24, hall_tier="front_strings", target_db=-5.2, auto_sustain_loop=True, eq_params={"hpf_on": 1.0, "hpf_freq": 155.0, "low_mid_freq": 340.0, "low_mid_gain": -1.8})
    vla_leg   = mk("08_violas_legato_24p.wav",      ["Strings - Performance/Violas Sustain.sfz"],       (48, 84), bus="Low Strings Bus", display_name="08 Violas Legato (24p)", color=[214, 144, 48], fader_db=-1.6, hall_send_db=-8.5, pan=0.04, desks=3, pan_spread=0.20, timing_ms=14.0, detune_cents=5.0, vib_rate=4.9, vib_depth=11.0, vib_delay=0.25, hall_tier="front_strings", target_db=-5.2, auto_sustain_loop=True, eq_params={"hpf_on": 1.0, "hpf_freq": 120.0, "low_mid_freq": 290.0, "low_mid_gain": -1.6})
    cel_leg   = mk("09_cellos_legato_20p.wav",      ["Strings - Performance/Celli Sustain.sfz"],        (36, 73), bus="Low Strings Bus", display_name="09 Cellos Legato (20p)", color=[194, 120, 40], fader_db=-0.6, hall_send_db=-9.0, pan=0.42, desks=3, pan_spread=0.18, timing_ms=14.0, detune_cents=4.8, vib_rate=4.7, vib_depth=12.0, vib_delay=0.24, hall_tier="front_strings", target_db=-4.8, auto_sustain_loop=True, eq_params={"hpf_on": 1.0, "hpf_freq": 58.0, "low_mid_freq": 260.0, "low_mid_gain": -1.8})
    cel_stac  = mk("10_cellos_staccato_20p.wav",    ["Strings - Performance/Celli Staccato.sfz"],       (36, 73), bus="Low Strings Bus", display_name="10 Cellos Staccato (20p)", color=[184, 110, 38], fader_db=1.8, hall_send_db=-11.0, pan=0.44, desks=3, pan_spread=0.16, timing_ms=5.5, detune_cents=3.8, hall_tier="front_strings", target_db=-5.0, eq_params={"hpf_on": 1.0, "hpf_freq": 68.0, "high_mid_freq": 2400.0, "high_mid_gain": 1.6})
    bas_leg   = mk("11_basses_legato_16p.wav",      ["Strings - Performance/Basses Sustain.sfz"],       (24, 60), bus="Low Strings Bus", display_name="11 Contrabasses Legato (16p)", color=[170, 96, 34], fader_db=-0.6, hall_send_db=-12.5, pan=0.68, desks=2, pan_spread=0.16, timing_ms=13.0, detune_cents=4.2, hall_tier="front_strings", target_db=-4.8, auto_sustain_loop=True, eq_params={"hpf_on": 1.0, "hpf_freq": 28.0, "low_shelf_freq": 72.0, "low_shelf_gain": 3.5, "low_mid_freq": 230.0, "low_mid_gain": -2.4})
    str_pizz  = mk("12_strings_pizzicato.wav",      [("Strings - Performance/1st Violins Pizzicato.sfz", 0.0), ("Strings - Performance/Celli Pizzicato.sfz", 0.0)], (36, 92), bus="High Strings Bus", display_name="12 Strings Pizzicato", color=[236, 168, 92], fader_db=1.6, hall_send_db=-9.0, pan=-0.10, desks=2, pan_spread=0.36, timing_ms=6.0, detune_cents=3.5, hall_tier="front_strings", target_db=-5.2, eq_params={"hpf_on": 1.0, "hpf_freq": 80.0, "high_mid_freq": 2600.0, "high_mid_gain": 1.8})
    str_trem  = mk("13_strings_tremolo.wav",        ["Strings - Performance/1st Violins Tremolo.sfz"],  (55, 96), bus="High Strings Bus", display_name="13 Strings Tremolo", color=[242, 154, 68], fader_db=-1.4, hall_send_db=-6.5, pan=-0.12, desks=2, pan_spread=0.35, timing_ms=12.0, detune_cents=5.0, hall_tier="front_strings", target_db=-5.5, eq_params={"hpf_on": 1.0, "hpf_freq": 220.0, "high_mid_freq": 4500.0, "high_mid_gain": 1.4})
    solo_vln  = mk("14_concertmaster_violin.wav",   ["Strings - Performance/Violin Solo 1 Sustain.sfz"],(55, 96), bus="High Strings Bus", display_name="14 Concertmaster Solo Violin", color=[255, 226, 118], fader_db=2.6, hall_send_db=-5.5, pan=-0.44, desks=1, timing_ms=4.0, detune_cents=1.5, vib_rate=5.6, vib_depth=18.0, vib_delay=0.18, hall_tier="front_strings", target_db=-4.8, auto_sustain_loop=True, use_compressor=True, eq_params={"hpf_on": 1.0, "hpf_freq": 190.0, "high_mid_freq": 3100.0, "high_mid_gain": 2.0})
    solo_cel  = mk("15_principal_solo_cello.wav",   ["Strings - Performance/Cello Solo Sustain.sfz"],   (36, 84), bus="High Strings Bus", display_name="15 Principal Solo Cello", color=[252, 194, 96], fader_db=2.8, hall_send_db=-6.0, pan=0.34, desks=1, timing_ms=4.5, detune_cents=1.5, vib_rate=5.0, vib_depth=16.0, vib_delay=0.20, hall_tier="front_strings", target_db=-4.8, auto_sustain_loop=True, use_compressor=True, eq_params={"hpf_on": 1.0, "hpf_freq": 65.0, "mid_freq": 1200.0, "mid_gain": 1.4, "high_mid_freq": 2800.0, "high_mid_gain": 1.5})

    s_flute   = mk("16_solo_flute.wav",             ["Woodwinds - Performance/Flute Solo 1 Sustain (looped).sfz"], (60, 96), bus="Woodwinds Bus", display_name="16 Solo Concert Flute", color=[136, 248, 206], fader_db=2.6, hall_send_db=-5.5, echo_send_db=-11.0, pan=-0.20, desks=1, timing_ms=4.5, detune_cents=1.2, vib_rate=5.4, vib_depth=13.0, vib_delay=0.20, hall_tier="mid_winds_keys", target_db=-5.4, use_compressor=True, eq_params={"hpf_on": 1.0, "hpf_freq": 230.0, "high_mid_freq": 3100.0, "high_mid_gain": 1.4})
    eng_horn  = mk("17_cor_anglais.wav",            ["Woodwinds - Performance/Cor Anglais Solo Sustain (looped).sfz"], (53, 77), bus="Woodwinds Bus", display_name="17 Cor Anglais", color=[82, 212, 172], fader_db=2.8, hall_send_db=-5.5, pan=0.22, desks=1, timing_ms=5.0, detune_cents=1.2, vib_rate=5.1, vib_depth=13.0, vib_delay=0.22, hall_tier="mid_winds_keys", target_db=-5.4, eq_params={"hpf_on": 1.0, "hpf_freq": 170.0, "mid_freq": 1150.0, "mid_gain": 1.8})
    winds_ens = mk("18_clarinets_bassoons.wav",     [("Woodwinds - Performance/Clarinets Sustain (looped).sfz", 0.0), ("Woodwinds - Performance/Bassoons Sustain (looped).sfz", -1.5)], (36, 86), bus="Woodwinds Bus", display_name="18 Clarinets & Bassoons", color=[72, 198, 178], fader_db=-2.0, hall_send_db=-8.0, pan=0.05, desks=2, pan_spread=0.26, timing_ms=8.5, detune_cents=3.6, hall_tier="mid_winds_keys", target_db=-5.8, eq_params={"hpf_on": 1.0, "hpf_freq": 55.0, "low_mid_freq": 260.0, "low_mid_gain": -1.8})

    horns_h   = mk("19_french_horns_8p.wav",        ["Brass - Performance/Horns Marcato.sfz"], (40, 77), bus="Grand Brass Bus", display_name="19 French Horns (8p)", color=[254, 198, 44], fader_db=2.6, hall_send_db=-6.0, pan=-0.36, desks=2, pan_spread=0.22, timing_ms=10.0, detune_cents=4.5, hall_tier="rear_brass_perc", target_db=-4.5, use_compressor=True, eq_params={"hpf_on": 1.0, "hpf_freq": 80.0, "low_mid_freq": 280.0, "low_mid_gain": -1.4, "mid_freq": 1050.0, "mid_gain": 1.8})
    trumpets  = mk("20_trumpets_6p.wav",            ["Brass - Performance/Trumpets Marcato (looped).sfz"], (52, 88), bus="Grand Brass Bus", display_name="20 Orchestral Trumpets (6p)", color=[255, 222, 82], fader_db=1.8, hall_send_db=-6.5, pan=0.22, desks=2, pan_spread=0.20, timing_ms=9.0, detune_cents=4.2, hall_tier="rear_brass_perc", target_db=-4.8, use_compressor=True, eq_params={"hpf_on": 1.0, "hpf_freq": 175.0, "high_mid_freq": 2700.0, "high_mid_gain": 1.4})
    low_brass = mk("21_trombones_tubas.wav",        [("Brass - Performance/Trombones Marcato (looped).sfz", 0.0), ("Brass - Performance/Tuba Sustain (looped).sfz", -2.0)], (28, 72), bus="Grand Brass Bus", display_name="21 Trombones & Tubas", color=[212, 138, 38], fader_db=-0.6, hall_send_db=-8.5, pan=0.52, desks=2, pan_spread=0.18, timing_ms=11.0, detune_cents=4.2, hall_tier="rear_brass_perc", target_db=-4.6, eq_params={"hpf_on": 1.0, "hpf_freq": 28.0, "low_shelf_freq": 72.0, "low_shelf_gain": 3.0, "low_mid_freq": 245.0, "low_mid_gain": -2.2})

    organ     = mk("22_cathedral_pipe_organ.wav",   [("Organ/Pedal - Bourdon 16ft.sfz", -2.0), ("Organ/Great - Open Diapason 8ft.sfz", 0.0), ("Organ/Great - Principal 4ft.sfz", -2.5)], (36, 91), bus="Organ Choir Bus", display_name="22 Cathedral Pipe Organ", color=[164, 88, 246], fader_db=-4.4, hall_send_db=-5.5, pan=0.0, desks=1, timing_ms=4.0, detune_cents=1.0, hall_tier="cathedral_loft", target_db=-4.6, release_override=0.85, eq_params={"hpf_on": 1.0, "hpf_freq": 36.0, "low_mid_freq": 240.0, "low_mid_gain": -3.0})
    choir_m   = mk("23_male_opera_choir_40v.wav",   ["Chorus - Performance/Large Chorus.sfz"], (43, 66), bus="Organ Choir Bus", display_name="23 Male Opera Choir (40v)", color=[182, 108, 244], fader_db=-0.8, hall_send_db=-4.5, pan=0.24, desks=2, pan_spread=0.38, timing_ms=22.0, detune_cents=6.0, vib_rate=5.0, vib_depth=11.0, vib_delay=0.30, hall_tier="cathedral_loft", target_db=-4.8, eq_params={"hpf_on": 1.0, "hpf_freq": 110.0, "low_mid_freq": 290.0, "low_mid_gain": -1.8, "high_mid_freq": 2900.0, "high_mid_gain": 1.6})
    choir_f   = mk("24_female_opera_choir_40v.wav", ["Chorus - Performance/Large Chorus.sfz"], (67, 84), bus="Organ Choir Bus", display_name="24 Female Opera Choir (40v)", color=[218, 118, 248], fader_db=-0.6, hall_send_db=-4.5, pan=-0.24, desks=2, pan_spread=0.38, timing_ms=22.0, detune_cents=6.0, vib_rate=5.4, vib_depth=13.0, vib_delay=0.28, hall_tier="cathedral_loft", target_db=-4.8, eq_params={"hpf_on": 1.0, "hpf_freq": 180.0, "high_mid_freq": 3300.0, "high_mid_gain": 1.8, "high_shelf_freq": 9000.0, "high_shelf_gain": 2.4})

    timp      = mk("25_concert_timpani_rolls.wav",  ["Percussion/Timpani.sfz"], (36, 96), bus="Percussion Bus", display_name="25 Concert Timpani & Rolls", color=[218, 60, 72], fader_db=1.4, hall_send_db=-9.0, pan=-0.28, desks=1, timing_ms=3.5, detune_cents=0.5, hall_tier="rear_brass_perc", target_db=-4.2, use_compressor=True, eq_params={"hpf_on": 1.0, "hpf_freq": 30.0, "low_shelf_freq": 72.0, "low_shelf_gain": 3.6, "low_mid_freq": 250.0, "low_mid_gain": -2.2})
    drums     = mk("26_gran_cassa_snare_cymb.wav",  ["Percussion/Bass Drum & Snare.sfz"], (48, 50), bus="Percussion Bus", display_name="26 Gran Cassa & Military Snare", color=[238, 84, 78], fader_db=1.8, hall_send_db=-9.5, pan=0.36, desks=2, pan_spread=0.22, timing_ms=5.0, detune_cents=0.0, hall_tier="rear_brass_perc", target_db=-4.0, use_compressor=True, eq_params={"hpf_on": 1.0, "hpf_freq": 28.0, "low_shelf_freq": 66.0, "low_shelf_gain": 3.4, "high_mid_freq": 3800.0, "high_mid_gain": 1.8})
    cymb      = mk("27_piatti_cymbals_tamtam.wav",  ["Percussion/Cymbals & Tamtam.sfz"], (48, 60), bus="Percussion Bus", display_name="27 Piatti Cymbals & Tam-Tam", color=[248, 138, 96], fader_db=2.2, hall_send_db=-5.5, pan=-0.06, desks=1, timing_ms=4.0, detune_cents=0.0, hall_tier="rear_brass_perc", target_db=-4.4, eq_params={"hpf_on": 1.0, "hpf_freq": 120.0, "high_mid_freq": 4500.0, "high_mid_gain": 1.5, "high_shelf_freq": 9500.0, "high_shelf_gain": 2.4})

    all_tracks = [
        piano, harps, marimba, celes,
        vln1_leg, vln1_stac, vln2_leg, vla_leg, cel_leg, cel_stac, bas_leg, str_pizz, str_trem, solo_vln, solo_cel,
        s_flute, eng_horn, winds_ens,
        horns_h, trumpets, low_brass,
        organ, choir_m, choir_f,
        timp, drums, cymb,
    ]

    key_changes = []
    markers = []

    for m_idx, mv in enumerate(movements):
        seg_info = cm.segments[m_idx]
        sb, nb = seg_info["start_bar"], seg_info["num_bars"]
        style = mv.get("style", "pastoral")
        tr = int(mv.get("transpose", 0))
        dyn_lvl = int(mv.get("dynamics", {"pastoral": 68, "nocturne": 60, "epilogue": 66, "forest": 92, "omen": 96, "adventure": 114, "battle": 124, "triumph": 120}.get(style, 90)))
        chords = mv.get("chords") or ["i", "bVI", "bVII", "i"]
        melody = mv.get("melody") or DEFAULT_MELODIES.get(style, DEFAULT_MELODIES["pastoral"])
        mel_len_bars = max(4, int(math.ceil(max((n[0] + n[2] for n in melody), default=16.0) / 4.0)))

        key_changes.append({"sec": seg_info["start_sec"], "key": mv.get("key", "D minor")})
        markers.append({"sec": seg_info["start_sec"], "name": f"{mv['name']} ({int(mv['bpm'])} BPM · {mv.get('key', '')})"})

        for t in all_tracks:
            t.dyn(sb * 4.0, dyn_lvl, min(127, int(dyn_lvl * 1.05)))

        # Place melody phrases across the movement with expressive lead handoffs!
        is_final_mv = (m_idx == len(movements) - 1)
        playable_bars = (nb - 1) if (is_final_mv and nb >= 4) else nb
        for off_b in range(0, playable_bars, mel_len_bars):
            if off_b + 2 > playable_bars:
                break
            b_start = sb + off_b
            phrase_mel = [n for n in melody if n[0] < (playable_bars - off_b) * 4.0]
            if style in ("pastoral", "nocturne"):
                if (off_b // mel_len_bars) % 2 == 0:
                    place_melody(piano, b_start, phrase_mel, tr, max(76, dyn_lvl + 10))
                    place_melody(solo_cel, b_start, phrase_mel, tr, max(74, dyn_lvl + 6), oct_shift=-12)
                else:
                    place_melody(s_flute, b_start, phrase_mel, tr, max(82, dyn_lvl + 12))
                    place_melody(solo_vln, b_start, phrase_mel, tr, max(78, dyn_lvl + 8))
                    place_melody(eng_horn, b_start, phrase_mel, tr, max(74, dyn_lvl + 4), oct_shift=-12)
            elif style == "forest":
                place_melody(piano if (off_b // mel_len_bars) % 2 == 0 else s_flute, b_start, phrase_mel, tr, dyn_lvl + 6)
                place_melody(vln1_leg, b_start, phrase_mel, tr, dyn_lvl)
            elif style == "omen":
                place_melody(solo_cel, b_start, phrase_mel, tr, dyn_lvl, oct_shift=-12)
                place_melody(horns_h, b_start, phrase_mel, tr, dyn_lvl, oct_shift=-12)
            elif style in ("adventure", "battle", "triumph"):
                place_melody(vln1_leg, b_start, phrase_mel, tr, min(127, dyn_lvl + 4))
                place_melody(horns_h, b_start, phrase_mel, tr, min(127, dyn_lvl + 4), oct_shift=-12)
                if style in ("battle", "triumph") or off_b > 0:
                    place_melody(trumpets, b_start, phrase_mel, tr, min(127, dyn_lvl), oct_shift=-12 if style == "triumph" else 0)
                if style == "adventure":
                    place_melody(solo_vln, b_start, phrase_mel, tr, min(127, dyn_lvl))
            elif style == "epilogue":
                place_melody(s_flute, b_start, phrase_mel, tr, 80)
                place_melody(vln1_leg, b_start, phrase_mel, tr, 78)

        # Bar-by-bar 200-person accompaniment matching movement style
        for i in range(nb):
            bar = sb + i
            b0 = bar * 4.0
            # Reserve final bar of the last movement for natural concert-hall decay to silence
            if is_final_mv and nb >= 4 and i == nb - 1:
                for t in all_tracks:
                    t.dyn(b0, 12, 8)
                    t.dyn(b0 + 3.0, 2, 1)
                continue
            ck = chords[i % len(chords)]
            r0, v0, a0 = BLUEPRINT_CHORDS.get(ck, BLUEPRINT_CHORDS["i"])
            root, voic, a8 = r0 + tr, [m + tr for m in v0], [m + tr for m in a0]
            t_hit = 36 + ((root - 36) % 12)
            if root >= 48 and t_hit == 36:
                t_hit = 48
            t_cresc = t_hit + 48

            is_last_bar_before_lift = (i == nb - 1 and m_idx + 1 < len(movements) and movements[m_idx + 1].get("style") in ("adventure", "battle", "triumph"))

            # Piano & Harp Foundation
            if style in ("pastoral", "nocturne", "epilogue"):
                piano.note(root, b0, 3.9, dyn_lvl)
                for s, idx in [(0.5, 0), (1.0, 1), (1.5, 2), (2.0, 3), (2.5, 4), (3.0, 3), (3.5, 2)]:
                    piano.note(voic[idx], b0 + s, 1.5, max(52, dyn_lvl - 6))
                for s in range(4):
                    harps.note(a8[s * 2], b0 + s, 2.0, max(58, dyn_lvl))
                if i % 2 == 0:
                    celes.note(a8[5] + 12, b0, 2.4, max(54, dyn_lvl - 6))
            elif style == "forest":
                piano.note(root, b0, 1.8, 90)
                piano.note(root + 12, b0 + 2.0, 1.8, 86)
                for s in range(8):
                    marimba.note(a8[s], b0 + s * 0.5, 0.38, 94 if s % 2 == 0 else 72)
                    harps.note(a8[s], b0 + s * 0.5, 1.0, 86 if s % 2 == 0 else 70)
                    str_pizz.note(root + 12 if s % 2 == 0 else a8[s % 6], b0 + s * 0.5, 0.35, 88 if s % 2 == 0 else 72)
            else:
                piano.note(root, b0, 0.7, min(122, dyn_lvl))
                piano.note(root + 12, b0, 0.7, min(124, dyn_lvl))
                piano.note(root + 12, b0 + 2.0, 0.7, min(116, dyn_lvl - 6))
                if style == "triumph":
                    for s in range(8):
                        harps.note(a8[s], b0 + s * 0.5, 1.4, 92 if s % 2 == 0 else 78)
                        marimba.note(a8[s], b0 + s * 0.5, 0.42, 86 if s % 2 == 0 else 70)
                        if s % 2 == 0:
                            celes.note(a8[s] + 12, b0 + s * 0.5, 1.6, 82)

            # Strings & Woodwinds
            bas_leg.note(root, b0, 4.02, max(58, dyn_lvl - 6))
            cel_leg.note(voic[0], b0, 4.02, max(60, dyn_lvl - 4))
            vla_leg.note(voic[1], b0, 4.02, max(56, dyn_lvl - 8))
            vln2_leg.note(voic[2], b0, 4.02, max(58, dyn_lvl - 6))
            winds_ens.note(voic[2], b0, 3.9, max(58, dyn_lvl - 10))
            winds_ens.note(root + 12, b0, 3.9, max(58, dyn_lvl - 10))

            if style in ("adventure", "battle"):
                for s in range(8):
                    acc = [120, 82, 100, 114, 84, 98, 118, 92][s]
                    cel_stac.note(a8[s % 6], b0 + s * 0.5, 0.28, acc)
                    if style == "battle":
                        vln1_stac.note(voic[4] + 12, b0 + s * 0.5, 0.24, acc - 6)
                str_trem.note(voic[4] + 12, b0, 3.98, dyn_lvl - 4)

            # Brass, Pipe Organ & 80-Voice Choir
            if style in ("omen", "adventure", "battle", "triumph"):
                low_brass.note(root, b0, 1.85, dyn_lvl)
                low_brass.note(voic[1], b0, 1.65, dyn_lvl - 4)
                if style in ("battle", "triumph"):
                    low_brass.note(voic[2], b0 + 2.0, 1.2, dyn_lvl - 2)
                if style in ("omen", "battle", "triumph"):
                    organ.note(root, b0, 3.9, dyn_lvl - 4)
                    for m in voic[1:4]:
                        organ.note(m, b0, 3.9, dyn_lvl - 10)
                choir_m.swell(b0, 4.0, max(50, dyn_lvl - 22), min(127, dyn_lvl + 2), max(55, dyn_lvl - 12), steps=6)
                choir_f.swell(b0, 4.0, max(52, dyn_lvl - 20), min(127, dyn_lvl + 2), max(55, dyn_lvl - 10), steps=6)
                choir_m.note(root + 12, b0, 4.05, dyn_lvl)
                choir_f.note(voic[4] + 12, b0, 4.05, dyn_lvl)
            elif style in ("pastoral", "nocturne", "epilogue") and i >= nb // 2:
                choir_f.note(voic[4] + 12, b0, 4.08, max(54, dyn_lvl - 8))

            # Percussion & Dramatic Transitions
            if i == 0 and style in ("omen", "adventure", "battle", "triumph"):
                cymb.note(55 if style != "omen" else 57, b0, 4.5, min(126, dyn_lvl + 4), exact_pitch=True)
                drums.note(48, b0, 2.0, min(124, dyn_lvl + 2), exact_pitch=True)
                timp.note(t_hit, b0, 1.8, min(124, dyn_lvl + 2), exact_pitch=True)
            if is_last_bar_before_lift:
                timp.note(t_cresc, b0, 3.95, 125, exact_pitch=True)
                drums.note(50, b0, 3.95, 122, exact_pitch=True)
                cymb.note(48, b0, 3.95, 120, exact_pitch=True)
                add_harp_glissando(harps, [50 + tr, 53 + tr, 57 + tr, 62 + tr, 65 + tr, 69 + tr, 74 + tr, 77 + tr, 81 + tr, 86 + tr], b0 + 1.5, 2.4, 90)
                add_brass_fanfare_pickup(trumpets, horns_h, bar, 69 + tr)
            elif style in ("adventure", "battle"):
                for off, dur, v in [(0.0, 0.65, 118), (1.5, 0.45, 102), (2.0, 0.65, 112), (3.5, 0.40, 114)]:
                    timp.note(t_hit, b0 + off, dur, v, exact_pitch=True)
                drums.note(48, b0, 0.8, 116, exact_pitch=True)
                drums.note(48, b0 + 2.0, 0.8, 108, exact_pitch=True)
                for off, sv in [(0.0, 88), (1.0, 112), (2.0, 96), (3.0, 118), (3.5, 92)]:
                    drums.note(49, b0 + off, 0.25, sv, exact_pitch=True)
            elif style == "triumph":
                timp.note(t_hit, b0, 1.5, 114, exact_pitch=True)
                timp.note(t_hit, b0 + 2.0, 1.5, 108, exact_pitch=True)
                drums.note(48, b0, 1.5, 110, exact_pitch=True)

    markers.append({"sec": cm.total_seconds, "name": f"End ({int(cm.total_seconds//60)}:{cm.total_seconds%60:06.3f})"})

    payload = write_score_project(
        out_json,
        title=blueprint["title"],
        conductor=cm,
        tracks=all_tracks,
        key_changes=key_changes,
        markers=markers,
        metadata={
            "title": blueprint["title"],
            "artist": "Angelic Concerto - Autonomous AI Maestro",
            "album": blueprint.get("album", "Angelic Concerto AI Symphonies"),
            "genre": blueprint.get("genre", "Orchestral Concert Grand"),
            "symphony_size": f"{size_profile['musicians']} ({size_profile['tier']})",
        },
    )
    payload = scale_score_for_symphony_size(payload, resolved_size_arg)
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(payload, f)
    return payload
