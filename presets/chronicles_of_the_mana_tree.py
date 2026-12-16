#!/usr/bin/env python3
"""
Flagship Reference Preset: Chronicles of the Mana Tree — Echoes Across Time (7:00.000)
Reference Audio Sample: https://soundcloud.com/wonaldo/chronicles-of-the-mana-tree

Inspired by Yasunori Mitsuda (Chrono Trigger / Chrono Cross) and Hiroki Kikuta
(Secret of Mana / Legend of Mana). Through-composed for Concert Grand Piano,
Mana Tree Ensemble (Marimba, Vibraphone, Dual Harps, Celesta, Hand Congas),
200-Person Grand Symphony Orchestra, 5-Rank Cathedral Pipe Organ, and 80-Voice
Double Opera Choir (38 Real Stems -> 49-Track SoundCraft Console).
"""

import random
from typing import List, Optional, Sequence, Tuple

from angelic_concerto.composer import (
    SYMPHONIC_CHORDS,
    ConductorMap,
    OrchTrack,
    add_brass_fanfare_pickup,
    add_harp_glissando,
    place_expressive_melody,
    voice_lead_chord,
    write_score_project,
)

# Exact 7:00.000 (420.000 s, 181 bars) multi-tempo symphonic architecture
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

# ==============================================================================
# THROUGH-COMPOSED THEMATIC LIBRARY (A -> A' -> B -> Developed Coda)
# Every theme includes natural breathing rests, phrase pickups, and unique
# 4-bar phrase contours (zero verbatim copy-paste loops).
# ==============================================================================

# --- Movement I: Dawn Beneath the Mana Tree (D minor Dorian, 80 BPM) ---
# Bars 0-7: i, IV_dor, bVI, bVII | i, bVII, bVI, V7 (Solo Piano RH)
MANA_DAWN_A: List[Tuple[float, int, float]] = [
    (0.0, 69, 1.0), (1.0, 74, 1.5), (2.5, 76, 0.5), (3.0, 77, 0.9),
    (4.0, 79, 1.5), (5.5, 77, 0.5), (6.0, 76, 1.0), (7.0, 71, 0.75),
    (8.0, 74, 1.0), (9.0, 77, 1.0), (10.0, 81, 1.5), (11.5, 79, 0.5),
    (12.0, 79, 1.75), (14.0, 76, 0.9),
    # 1.1-beat breath (14.9..16.5) as Solo Cello enters warmly below
    (16.5, 74, 1.0), (17.5, 81, 1.5), (19.0, 79, 0.5), (19.5, 77, 0.45),
    (20.0, 79, 1.25), (21.5, 76, 0.5), (22.0, 74, 1.0),
    # 1.0-beat breath (23.0..24.0) for Solo Cello echo
    (24.0, 74, 1.0), (25.0, 77, 1.0), (26.0, 79, 1.0), (27.0, 74, 0.75),
    (28.0, 76, 1.9), (30.0, 73, 0.9),
    # 1.1-beat breath before Flute awakening at bar 8
]

# Bars 3-7 (rebased to beat 0 at start_bar=3 — zero slice-offset bug!): Solo Cello dialogue
MANA_DAWN_CELLO_DIALOGUE: List[Tuple[float, int, float]] = [
    # Bar 3 pickup in Piano's breathing rest
    (2.5, 52, 0.5), (3.0, 55, 0.5), (3.5, 57, 0.45),
    # Bar 4-5 warm tenor answer filling Piano's bar-5 breath
    (4.0, 50, 2.0), (6.0, 53, 1.0), (7.0, 57, 0.9),
    (8.0, 55, 1.5), (9.5, 57, 0.5), (10.0, 60, 1.0), (11.0, 62, 0.85),
    # Bar 6-7 lyrical descent to cadence
    (12.0, 58, 1.5), (13.5, 57, 0.5), (14.0, 53, 1.5),
    (16.0, 52, 2.2), (18.25, 49, 0.75),
]

# Bars 8-15: i, IV_dor, bIII, bVII | bVI, bVII, i, v (Solo Flute ornamented A')
MANA_DAWN_A_PRIME: List[Tuple[float, int, float]] = [
    (0.0, 74, 1.25), (1.25, 76, 0.25), (1.5, 77, 0.5), (2.0, 81, 1.5), (3.5, 79, 0.45),
    (4.0, 83, 1.5), (5.5, 81, 0.5), (6.0, 79, 1.0), (7.0, 76, 0.75),
    (8.0, 81, 1.0), (9.0, 84, 1.5), (10.5, 81, 0.5), (11.0, 79, 0.9),
    (12.0, 79, 1.5), (13.5, 76, 1.25),
    # 1.25-beat breath at bar 11 beat 3-4
    (16.0, 77, 1.0), (17.0, 81, 1.0), (18.0, 86, 1.5), (19.5, 84, 0.45),
    (20.0, 84, 1.0), (21.0, 83, 0.5), (21.5, 81, 0.5), (22.0, 79, 1.25),
    # 0.75-beat breath before tender sunset close
    (24.0, 81, 1.5), (25.5, 79, 0.5), (26.0, 77, 1.0), (27.0, 74, 0.9),
    (28.0, 76, 1.5), (29.5, 72, 1.0),
    # 1.5-beat ritardando silence into Movement II
]

# Bars 10-15: Solo Cello independent lyrical counter-line under Solo Flute
MANA_DAWN_CELLO_COUNTER: List[Tuple[float, int, float]] = [
    (0.0, 53, 1.5), (1.5, 57, 0.5), (2.0, 60, 1.5),
    (4.0, 55, 1.5), (5.5, 57, 0.5), (6.0, 60, 1.25),
    (8.0, 58, 1.5), (9.5, 62, 0.5), (10.0, 65, 1.5), (11.5, 62, 0.45),
    (12.0, 60, 1.5), (13.5, 55, 0.5), (14.0, 57, 1.5),
    (16.0, 53, 1.5), (17.5, 57, 0.5), (18.0, 62, 1.5),
    (20.0, 60, 1.5), (21.5, 57, 1.0),
]

# --- Movement II: Wind Scene: 600 AD Ballad (A minor, 96 BPM) ---
# Bars 16-23 (A): Am, G, F, G | Am, Em, F, E7 (Principal Solo Cello lead)
WIND_A_CELLO: List[Tuple[float, int, float]] = [
    (0.0, 57, 1.5), (1.5, 59, 0.5), (2.0, 60, 1.0), (3.0, 64, 0.9),
    (4.0, 62, 1.75), (6.0, 59, 1.0), (7.0, 55, 0.75),
    (8.0, 57, 1.5), (9.5, 55, 0.5), (10.0, 53, 1.0), (11.0, 57, 0.9),
    (12.0, 59, 1.75), (14.0, 62, 0.9),
    # 1.1-beat breath (Piano chimes in the silence!)
    (16.0, 60, 1.5), (17.5, 64, 0.5), (18.0, 69, 1.5), (19.5, 67, 0.45),
    (20.0, 64, 1.5), (21.5, 62, 0.5), (22.0, 59, 1.25),
    (24.0, 60, 1.5), (25.5, 59, 0.5), (26.0, 57, 1.0), (27.0, 53, 0.9),
    (28.0, 56, 1.5), (29.5, 59, 0.5), (30.0, 64, 1.0),
    # 1.0-beat breath before Oboe B-section
]

# Bars 24-31 (B): C, G, Am, F | Dm, G, C, E7 (Oboes contrasting wistful B theme)
WIND_B_OBOE: List[Tuple[float, int, float]] = [
    (0.0, 67, 1.5), (1.5, 72, 0.5), (2.0, 76, 1.5), (3.5, 74, 0.45),
    (4.0, 74, 1.5), (5.5, 71, 0.5), (6.0, 67, 1.0),
    # 1.0-beat gap for Flute sparkle
    (8.0, 69, 1.0), (9.0, 72, 1.0), (10.0, 76, 1.5), (11.5, 72, 0.45),
    (12.0, 69, 1.9),
    # 2.1-beat open breathing space answered by Solo Flute!
    (16.0, 65, 1.0), (17.0, 69, 1.0), (18.0, 74, 1.5), (19.5, 72, 0.45),
    (20.0, 71, 1.5), (21.5, 69, 0.5), (22.0, 67, 1.0),
    (24.0, 72, 1.5), (25.5, 74, 0.5), (26.0, 76, 1.5), (27.5, 74, 0.45),
    (28.0, 71, 1.75), (30.0, 68, 0.9),
]

# Bars 24-31: Solo Flute airy echoes ONLY in Oboe's rests
WIND_B_FLUTE_ECHO: List[Tuple[float, int, float]] = [
    (7.0, 79, 0.5), (7.5, 81, 0.45),
    (14.0, 81, 0.75), (14.75, 79, 0.5), (15.25, 77, 0.65),
    (23.0, 79, 0.5), (23.5, 83, 0.45),
    (31.0, 76, 0.5), (31.5, 79, 0.45),
]

# Bars 32-39 (A'): Am, G, F, G | F, G, Am, Am (Solo Flute ornamented luminous A')
WIND_A_PRIME_FLUTE: List[Tuple[float, int, float]] = [
    (0.0, 72, 1.0), (1.0, 76, 1.0), (2.0, 81, 1.5), (3.5, 79, 0.45),
    (4.0, 79, 1.25), (5.25, 76, 0.25), (5.5, 74, 0.5), (6.0, 71, 1.5),
    (8.0, 72, 1.0), (9.0, 76, 0.5), (9.5, 77, 0.5), (10.0, 81, 1.5), (11.5, 79, 0.45),
    (12.0, 79, 1.5), (13.5, 74, 1.25),
    # 1.25-beat breath at bar 35
    (16.0, 77, 1.0), (17.0, 81, 1.0), (18.0, 84, 1.5), (19.5, 83, 0.45),
    (20.0, 86, 1.5), (21.5, 83, 0.5), (22.0, 79, 1.5),
    (24.0, 81, 1.5), (25.5, 79, 0.5), (26.0, 76, 1.5), (27.5, 74, 0.45),
    (28.0, 76, 1.0), (29.0, 74, 0.5), (29.5, 72, 1.25),
    # 1.25-beat serene breath before Forest groove
]

# Bars 32-39: Violins I warm singing 3rd/6th counter-melody (NOT unison with Flute!)
WIND_A_PRIME_VLN1_COUNTER: List[Tuple[float, int, float]] = [
    (0.0, 69, 2.0), (2.0, 72, 1.5),
    (4.0, 71, 1.5), (5.5, 67, 1.5), (7.0, 64, 0.9),
    (8.0, 65, 1.5), (9.5, 69, 0.5), (10.0, 72, 1.5),
    (12.0, 74, 1.5), (13.5, 71, 1.25),
    (16.0, 69, 1.5), (17.5, 72, 0.5), (18.0, 77, 1.5),
    (20.0, 79, 1.5), (21.5, 74, 1.5),
    (24.0, 76, 1.5), (25.5, 72, 0.5), (26.0, 69, 1.75),
    (28.0, 69, 2.5),
]

# --- Movement III: Corridors of the Mana Forest (E minor Dorian, 120 BPM) ---
# Bars 40-47 (A): Em, A, Em, A | C, D, Em, Bm (Solo Piano RH, crisp Kikuta syncopation)
CORRIDORS_A_PIANO: List[Tuple[float, int, float]] = [
    (0.0, 76, 0.75), (0.75, 79, 0.75), (1.5, 83, 0.5), (2.0, 81, 1.0), (3.0, 78, 0.8),
    (4.0, 81, 0.75), (4.75, 85, 0.75), (5.5, 83, 0.5), (6.0, 81, 1.0), (7.0, 76, 0.8),
    (8.0, 79, 0.75), (8.75, 83, 0.75), (9.5, 88, 0.5), (10.0, 86, 1.0), (11.0, 83, 0.8),
    (12.0, 81, 1.5), (13.5, 85, 0.5), (14.0, 81, 0.9),
    # 1.1-beat breath at bar 43
    (16.0, 84, 1.0), (17.0, 83, 0.5), (17.5, 79, 0.5), (18.0, 76, 1.0), (19.0, 79, 0.8),
    (20.0, 81, 1.0), (21.0, 83, 0.5), (21.5, 86, 0.5), (22.0, 81, 1.0), (23.0, 78, 0.8),
    (24.0, 79, 0.75), (24.75, 81, 0.75), (25.5, 83, 0.5), (26.0, 88, 1.0), (27.0, 86, 0.8),
    (28.0, 83, 1.75), (30.0, 78, 0.9),
    # 1.1-beat crisp break before Flute B-section
]

# Bars 48-55 (B): G, D, A, Em | C, D, F#7, B7 (Solo Flute enchanting B melody)
CORRIDORS_B_FLUTE: List[Tuple[float, int, float]] = [
    (0.0, 79, 1.5), (1.5, 83, 0.5), (2.0, 86, 1.5), (3.5, 83, 0.45),
    (4.0, 81, 1.0), (5.0, 86, 1.0), (6.0, 90, 1.0),
    # 1.0-beat breath for Cor Anglais answer
    (8.0, 88, 1.5), (9.5, 85, 0.5), (10.0, 81, 1.0), (11.0, 83, 0.85),
    (12.0, 79, 1.9),
    # 2.1-beat open gap answered by Cor Anglais!
    (16.0, 84, 1.5), (17.5, 83, 0.5), (18.0, 79, 1.0), (19.0, 84, 0.85),
    (20.0, 86, 1.5), (21.5, 83, 0.5), (22.0, 81, 1.0),
    (24.0, 82, 1.0), (25.0, 85, 1.0), (26.0, 88, 1.5), (27.5, 85, 0.45),
    (28.0, 83, 1.75), (30.0, 87, 0.9),
]

# Bars 48-55: Cor Anglais warm pastoral dialogue in Flute's gaps
CORRIDORS_B_ENG_HORN: List[Tuple[float, int, float]] = [
    (7.0, 66, 0.5), (7.5, 69, 0.45),
    (14.0, 64, 0.75), (14.75, 67, 0.75), (15.5, 71, 0.45),
    (23.0, 69, 0.5), (23.5, 71, 0.45),
    (30.5, 63, 0.75), (31.25, 66, 0.65),
]

# Bars 56-62 (A' Lift, 7 bars before bar 63 fanfare): Em, A, C, D | Am, C, D
CORRIDORS_A_PRIME: List[Tuple[float, int, float]] = [
    (0.0, 79, 0.75), (0.75, 83, 0.75), (1.5, 88, 0.5), (2.0, 86, 1.0), (3.0, 83, 0.85),
    (4.0, 85, 1.0), (5.0, 88, 1.0), (6.0, 85, 1.0), (7.0, 81, 0.85),
    (8.0, 84, 1.5), (9.5, 86, 0.5), (10.0, 88, 1.0), (11.0, 84, 0.85),
    (12.0, 86, 1.75), (14.0, 81, 0.9),
    # 1.1-beat breath at bar 59
    (16.0, 84, 1.0), (17.0, 88, 1.0), (18.0, 91, 1.5), (19.5, 88, 0.45),
    (20.0, 88, 1.0), (21.0, 86, 0.5), (21.5, 84, 0.5), (22.0, 83, 1.5),
    (24.0, 86, 1.5), (25.5, 88, 0.5), (26.0, 90, 1.6),
]

# Bars 56-62: Piccolo & Flutes airy high descant (distinct rhythm, never unison!)
CORRIDORS_PICC_DESCANT: List[Tuple[float, int, float]] = [
    (2.5, 91, 0.5), (3.0, 93, 0.5), (3.5, 95, 0.45),
    (6.5, 93, 0.5), (7.0, 91, 0.5), (7.5, 88, 0.45),
    (10.5, 91, 0.5), (11.0, 93, 0.5), (11.5, 91, 0.45),
    (14.5, 90, 0.5), (15.0, 93, 0.75),
    (18.5, 95, 0.5), (19.0, 93, 0.5), (19.5, 91, 0.45),
    (22.5, 91, 0.5), (23.0, 93, 0.5), (23.5, 95, 0.45),
    (26.0, 93, 1.5),
]

# --- Movement IV: Scars of Time: Across Eras (D minor, 128 BPM) ---
# Bars 64-71 (A): Dm, C, Bb, C | Dm, Bb, C, Dm (Concertmaster Solo Violin)
SCARS_A_SOLO_VLN: List[Tuple[float, int, float]] = [
    (0.0, 74, 0.5), (0.5, 77, 0.5), (1.0, 81, 1.0), (2.0, 79, 0.5), (2.5, 77, 0.5), (3.0, 76, 0.5), (3.5, 74, 0.45),
    (4.0, 76, 0.75), (4.75, 79, 0.75), (5.5, 84, 0.5), (6.0, 81, 1.0), (7.0, 79, 0.8),
    (8.0, 82, 1.0), (9.0, 81, 0.5), (9.5, 79, 0.5), (10.0, 77, 1.0), (11.0, 74, 0.8),
    (12.0, 76, 0.75), (12.75, 79, 0.75), (13.5, 81, 0.5), (14.0, 84, 1.0),
    # 1.0-beat breath at bar 67 beat 3-4
    (16.0, 86, 1.5), (17.5, 84, 0.5), (18.0, 81, 1.0), (19.0, 77, 0.8),
    (20.0, 82, 1.0), (21.0, 81, 0.5), (21.5, 79, 0.5), (22.0, 77, 1.0), (23.0, 74, 0.8),
    (24.0, 76, 0.5), (24.5, 79, 0.5), (25.0, 84, 1.0), (26.0, 81, 0.5), (26.5, 79, 0.5), (27.0, 76, 0.8),
    (28.0, 81, 1.5), (29.5, 85, 0.5), (30.0, 86, 1.0),
    # 1.0-beat dramatic breath at bar 71 before B section
]

# Bars 64-71: Principal Solo Cello driving contrapuntal counter-line
SCARS_A_SOLO_CEL: List[Tuple[float, int, float]] = [
    (0.0, 50, 1.5), (1.5, 53, 0.5), (2.0, 57, 1.5),
    (4.0, 55, 1.0), (5.0, 52, 1.0), (6.0, 48, 1.5),
    (8.0, 50, 1.5), (9.5, 53, 0.5), (10.0, 58, 1.5),
    (12.0, 55, 1.0), (13.0, 60, 1.0), (14.0, 64, 1.0),
    (16.0, 62, 1.5), (17.5, 60, 0.5), (18.0, 57, 1.5),
    (20.0, 58, 1.5), (21.5, 57, 0.5), (22.0, 53, 1.5),
    (24.0, 55, 1.0), (25.0, 60, 1.0), (26.0, 64, 1.5),
    (28.0, 62, 2.5),
]

# Bars 72-79 (B): F, C, Gm, Dm | Bb, C, F, A7 (NEW heroic B theme: Vln1 + Horns -12)
SCARS_B_HEROIC: List[Tuple[float, int, float]] = [
    (0.0, 81, 1.5), (1.5, 84, 0.5), (2.0, 86, 1.0), (3.0, 84, 0.9),
    (4.0, 84, 1.5), (5.5, 79, 0.5), (6.0, 76, 1.5),
    (8.0, 79, 1.0), (9.0, 82, 1.0), (10.0, 86, 1.5), (11.5, 82, 0.45),
    (12.0, 81, 2.0),
    # 2.0-beat breath filled by woodwind flourishes!
    (16.0, 77, 1.0), (17.0, 81, 1.0), (18.0, 86, 1.5), (19.5, 82, 0.45),
    (20.0, 84, 1.5), (21.5, 86, 0.5), (22.0, 88, 1.5),
    (24.0, 89, 1.5), (25.5, 88, 0.5), (26.0, 84, 1.0), (27.0, 81, 0.9),
    (28.0, 85, 1.75),
    # Beats 30-32 open for heroic brass fanfare pickup at bar 79!
]

# Bars 72-79: Oboes & Piccolo staggered flourishes in brass long notes/rests
SCARS_B_OBOE_FLOURISH: List[Tuple[float, int, float]] = [
    (6.5, 67, 0.5), (7.0, 69, 0.5), (7.5, 72, 0.45),
    (14.0, 69, 0.5), (14.5, 72, 0.5), (15.0, 74, 0.75),
    (22.5, 72, 0.5), (23.0, 76, 0.5), (23.5, 79, 0.45),
]
SCARS_B_PICC_FLOURISH: List[Tuple[float, int, float]] = [
    (14.5, 86, 0.5), (15.0, 89, 0.5), (15.5, 93, 0.45),
    (26.5, 88, 0.5), (27.0, 91, 0.5), (27.5, 93, 0.45),
]

# Bars 80-87 (A'): Dm, Bb, C, Dm | Gm, C, F, Bb (Evolved soaring A': Vln1 + Trumpets)
SCARS_A_PRIME: List[Tuple[float, int, float]] = [
    (0.0, 74, 0.75), (0.75, 77, 0.25), (1.0, 81, 1.0), (2.0, 86, 1.5), (3.5, 84, 0.45),
    (4.0, 82, 1.0), (5.0, 81, 0.5), (5.5, 77, 0.5), (6.0, 74, 1.5),
    (8.0, 76, 1.0), (9.0, 79, 1.0), (10.0, 84, 1.5), (11.5, 86, 0.45),
    (12.0, 86, 1.75), (14.0, 81, 1.0),
    # 1.0-beat breath at bar 83
    (16.0, 82, 1.0), (17.0, 86, 1.0), (18.0, 91, 1.5), (19.5, 89, 0.45),
    (20.0, 88, 1.5), (21.5, 86, 0.5), (22.0, 84, 1.0), (23.0, 79, 0.9),
    (24.0, 81, 1.0), (25.0, 84, 1.0), (26.0, 89, 1.5), (27.5, 86, 0.45),
    (28.0, 86, 1.5), (29.5, 84, 0.5), (30.0, 82, 1.5),
]

# Bars 80-87: Trombones heroic bass-tenor counter-motif
SCARS_A_PRIME_TROMB: List[Tuple[float, int, float]] = [
    (0.0, 50, 1.0), (2.0, 53, 0.75), (3.0, 57, 0.75),
    (4.0, 58, 1.5), (6.0, 53, 1.25),
    (8.0, 55, 1.0), (10.0, 60, 1.25),
    (12.0, 57, 1.5), (14.0, 50, 1.0),
    (16.0, 55, 1.0), (18.0, 58, 1.5),
    (20.0, 60, 1.5), (22.0, 55, 1.25),
    (24.0, 53, 1.0), (26.0, 57, 1.5),
    (28.0, 58, 2.0),
]

# Bars 88-94 (Heroic Bridge modulating to Em via II7=E7, 7 bars before bar 95 transition):
# Bb, C, Dm, Bb | C, C, E7
SCARS_BRIDGE: List[Tuple[float, int, float]] = [
    (0.0, 77, 1.0), (1.0, 81, 1.0), (2.0, 82, 1.5), (3.5, 81, 0.45),
    (4.0, 79, 1.0), (5.0, 84, 1.0), (6.0, 86, 1.5),
    (8.0, 86, 1.5), (9.5, 84, 0.5), (10.0, 81, 1.0), (11.0, 77, 0.9),
    (12.0, 82, 2.0), (14.0, 81, 1.0),
    # 1.0-beat gathering breath
    (16.0, 79, 1.0), (17.0, 84, 1.0), (18.0, 88, 1.5), (19.5, 86, 0.45),
    (20.0, 88, 1.0), (21.0, 86, 0.5), (21.5, 84, 0.5), (22.0, 88, 1.5),
    (24.0, 88, 1.0), (25.0, 91, 1.0), (26.0, 92, 1.6),
]

# --- Movement V: Dance of the Eclipse (E minor -> F# minor, 144 BPM) ---
# Bars 96-103 (A, Em): Em, D, C, B7 | Em, D, C, B7 (Vln1 + Horns -12)
ECLIPSE_A: List[Tuple[float, int, float]] = [
    (0.0, 76, 0.75), (0.75, 79, 0.25), (1.0, 83, 1.0), (2.0, 84, 0.5), (2.5, 83, 0.5), (3.0, 79, 0.5), (3.5, 78, 0.45),
    (4.0, 81, 1.0), (5.0, 79, 0.5), (5.5, 78, 0.5), (6.0, 74, 1.0), (7.0, 78, 0.5), (7.5, 81, 0.45),
    (8.0, 84, 1.0), (9.0, 83, 0.5), (9.5, 81, 0.5), (10.0, 79, 1.0), (11.0, 78, 0.5), (11.5, 76, 0.45),
    (12.0, 75, 0.5), (12.5, 78, 0.5), (13.0, 83, 1.0), (14.0, 87, 1.0),
    # 1.0-beat razor breath at bar 99!
    (16.0, 76, 0.75), (16.75, 79, 0.25), (17.0, 83, 1.0), (18.0, 88, 1.5), (19.5, 86, 0.45),
    (20.0, 86, 1.0), (21.0, 84, 0.5), (21.5, 83, 0.5), (22.0, 81, 1.0), (23.0, 78, 0.9),
    (24.0, 79, 1.0), (25.0, 83, 0.5), (25.5, 84, 0.5), (26.0, 88, 1.0), (27.0, 84, 0.9),
    (28.0, 83, 1.0), (29.0, 81, 0.5), (29.5, 78, 0.5), (30.0, 75, 1.0),
    # 1.0-beat dramatic drop into Chamber Storm Duel!
]

# Bars 104-110 (B Chamber Storm Duel, Em): Am, D, G, C | F(bII), C, F(bII)
# Alternating 2-bar call-and-response between Solo Violin (104-105, 108-109) and Piano RH (106-107, 109.5-110.75)!
ECLIPSE_DUEL_VLN: List[Tuple[float, int, float]] = [
    # Bars 104-105 (Am -> D): fiery gypsy violin blitz
    (0.0, 81, 0.5), (0.5, 84, 0.5), (1.0, 88, 0.75), (1.75, 86, 0.25), (2.0, 84, 0.5), (2.5, 81, 0.5), (3.0, 79, 0.8),
    (4.0, 78, 0.5), (4.5, 81, 0.5), (5.0, 86, 1.0), (6.0, 81, 1.25),
    # Bars 106-107: RESTS while Piano blazes!
    # Bars 108-109 (F Phrygian bII -> C): soaring dark Neapolitan climax
    (16.0, 81, 0.5), (16.5, 84, 0.5), (17.0, 89, 1.0), (18.0, 88, 0.5), (18.5, 84, 0.5), (19.0, 81, 0.8),
    (20.0, 79, 0.5), (20.5, 84, 0.5), (21.0, 88, 1.0),
]

ECLIPSE_DUEL_PNO: List[Tuple[float, int, float]] = [
    # Bars 106-107 (G -> C): blazing virtuosic Piano answer
    (8.0, 79, 0.5), (8.5, 83, 0.5), (9.0, 86, 1.0), (10.0, 83, 0.5), (10.5, 79, 0.5), (11.0, 78, 0.8),
    (12.0, 76, 0.5), (12.5, 79, 0.5), (13.0, 84, 1.0), (14.0, 83, 0.5), (14.5, 79, 0.5),
    # Bars 109.5-110 (C -> F Phrygian bII): surging turnaround into Bar 111 drop!
    (22.0, 84, 0.5), (22.5, 86, 0.5), (23.0, 88, 0.8),
    (24.0, 89, 0.75), (24.75, 88, 0.25), (25.0, 84, 0.5), (25.5, 81, 0.5), (26.0, 77, 1.25),
]

ECLIPSE_DUEL_OBOE: List[Tuple[float, int, float]] = [
    # Brief agile counter-snaps in the breathing cracks
    (7.0, 69, 0.5), (7.5, 74, 0.45),
    (15.0, 72, 0.5), (15.5, 76, 0.45),
    (23.0, 72, 0.5), (23.5, 77, 0.45),
]

# Bars 112-119 (A' F# minor Cathedral Eruption!): F#m, E, D, C#7 | F#m, D, E, F#m (Vln1 + Trumpets)
ECLIPSE_FSHARP_A_PRIME: List[Tuple[float, int, float]] = [
    (0.0, 78, 1.0), (1.0, 81, 0.5), (1.5, 85, 0.5), (2.0, 86, 1.5), (3.5, 85, 0.45),
    (4.0, 83, 1.0), (5.0, 80, 1.0), (6.0, 76, 1.5),
    (8.0, 78, 1.0), (9.0, 81, 1.0), (10.0, 86, 1.5), (11.5, 85, 0.45),
    (12.0, 85, 1.5), (13.5, 89, 1.25),
    # 1.25-beat dramatic breath before upper octave surge!
    (16.0, 90, 1.5), (17.5, 88, 0.5), (18.0, 85, 1.0), (19.0, 81, 0.9),
    (20.0, 86, 1.5), (21.5, 85, 0.5), (22.0, 81, 1.0), (23.0, 78, 0.9),
    (24.0, 80, 1.0), (25.0, 83, 1.0), (26.0, 88, 1.5), (27.5, 86, 0.45),
    (28.0, 85, 1.5), (29.5, 88, 0.5), (30.0, 90, 1.5),
]

# Bars 112-119: Piccolo & Flutes celestial high counter-arpeggios
ECLIPSE_FSHARP_PICC: List[Tuple[float, int, float]] = [
    (5.5, 88, 0.5), (6.0, 92, 0.5), (6.5, 95, 0.75),
    (14.5, 89, 0.5), (15.0, 92, 0.5), (15.5, 95, 0.45),
    (21.5, 90, 0.5), (22.0, 93, 0.5), (22.5, 95, 0.75),
    (29.5, 92, 0.5), (30.0, 93, 0.5), (30.5, 95, 1.0),
]

# Bars 120-127 (B' Heroic Tragic Scars Reprise in F#m!): Bm, E, A, D | G(bII), D, G#7(II7), C#7(V7)
# Rhythmically transformed & chromatically intensified — zero verbatim match with Mvt IV!
ECLIPSE_SCARS_REPRISE: List[Tuple[float, int, float]] = [
    (0.0, 83, 1.5), (1.5, 86, 0.5), (2.0, 90, 1.0), (3.0, 86, 0.9),
    (4.0, 88, 1.5), (5.5, 83, 0.5), (6.0, 80, 1.5),
    (8.0, 81, 1.0), (9.0, 85, 1.0), (10.0, 88, 1.5), (11.5, 85, 0.45),
    (12.0, 86, 2.0), (14.0, 81, 1.0),
    # 1.0-beat breath into haunting Neapolitan G Major lift!
    (16.0, 79, 1.0), (17.0, 83, 1.0), (18.0, 86, 1.5), (19.5, 91, 0.45),
    (20.0, 90, 1.5), (21.5, 86, 0.5), (22.0, 81, 1.5),
    (24.0, 84, 1.0), (25.0, 87, 1.0), (26.0, 90, 1.5), (27.5, 87, 0.45),
    (28.0, 89, 1.5), (29.5, 85, 0.5), (30.0, 83, 1.5),
]

# Bars 128-130 (Luminous unwinding decrescendo sigh): D -> E -> F#m
ECLIPSE_UNWIND: List[Tuple[float, int, float]] = [
    (0.0, 86, 2.0), (2.0, 85, 1.75),
    (4.0, 83, 2.0), (6.0, 80, 1.75),
    (8.0, 78, 3.0),
]

# --- Movement VI: Nocturne: To Far Away Times (G Major, 80 BPM) ---
# Bars 132-135 (A1): G, Em, C, D (Solo Piano RH intimate sanctuary)
NOCTURNE_A1_PIANO: List[Tuple[float, int, float]] = [
    (0.0, 71, 1.5), (1.5, 74, 0.5), (2.0, 79, 1.5), (3.5, 78, 0.45),
    (4.0, 76, 1.75), (6.0, 71, 1.0), (7.0, 74, 0.85),
    (8.0, 72, 1.5), (9.5, 74, 0.5), (10.0, 76, 1.0), (11.0, 79, 0.9),
    (12.0, 78, 2.0), (14.0, 74, 0.9),
    # 1.1-beat moonlit silence before Solo Cello enters!
]

# Bars 136-139 (A2): Bm, Em, C, D (Principal Solo Cello lead)
NOCTURNE_A2_CELLO: List[Tuple[float, int, float]] = [
    (0.0, 59, 1.5), (1.5, 62, 0.5), (2.0, 66, 1.5), (3.5, 64, 0.45),
    (4.0, 64, 1.5), (5.5, 62, 0.5), (6.0, 59, 1.5),
    (8.0, 60, 1.5), (9.5, 64, 0.5), (10.0, 67, 1.0), (11.0, 69, 0.9),
    (12.0, 69, 1.75), (14.0, 66, 1.0),
    # 1.0-beat moonlit silence!
]

# Bars 136-139 (REBASED cleanly to beat 0 at start_bar=136 — zero phase bug!): Solo Flute echo
NOCTURNE_FLUTE_ECHO: List[Tuple[float, int, float]] = [
    (6.0, 79, 1.0), (7.0, 76, 0.75),
    (14.0, 81, 0.75), (14.75, 78, 0.9),
]

# Bars 140-143 (B): G, Em, C, Bm (Cor Anglais heartfelt new B melody)
NOCTURNE_B_COR: List[Tuple[float, int, float]] = [
    (0.0, 67, 1.5), (1.5, 71, 0.5), (2.0, 74, 1.5), (3.5, 72, 0.45),
    (4.0, 71, 1.5), (5.5, 69, 0.5), (6.0, 67, 1.5),
    (8.0, 64, 1.0), (9.0, 67, 1.0), (10.0, 71, 1.5), (11.5, 69, 0.45),
    (12.0, 66, 2.0), (14.0, 62, 0.9),
    # 1.1-beat tender breath before Solo Violin climax!
]

# Bars 140-143: Solo Cello warm bass-tenor counter-line under Cor Anglais
NOCTURNE_B_CELLO_COUNTER: List[Tuple[float, int, float]] = [
    (0.5, 55, 1.5), (2.0, 59, 1.5),
    (4.0, 55, 1.5), (5.5, 52, 1.5),
    (8.0, 52, 1.5), (9.5, 55, 0.5), (10.0, 60, 1.5),
    (12.0, 59, 2.2),
]

# Bars 144-146 (A'): Em, C, G (Concertmaster Solo Violin luminous apex + Flute whisper answer)
NOCTURNE_A_PRIME_VLN: List[Tuple[float, int, float]] = [
    (0.0, 79, 1.5), (1.5, 83, 0.5), (2.0, 86, 1.5), (3.5, 83, 0.45),
    (4.0, 84, 1.5), (5.5, 81, 0.5), (6.0, 79, 1.5),
    (8.0, 79, 2.5),
]
NOCTURNE_A_PRIME_FLUTE: List[Tuple[float, int, float]] = [
    (9.5, 83, 1.0), (10.5, 86, 1.25),
]

# --- Movement VII: Legend of the Mana Tree (D Major Sunrise Triumph, 96 BPM) ---
# Bars 148-155 (Wave 1 — Golden Sunrise): D, Bm, G, A | D, Bb, C, D (Vln1 + Horns -12)
MANA_SUNRISE_W1: List[Tuple[float, int, float]] = [
    (0.0, 74, 1.0), (1.0, 76, 1.0), (2.0, 78, 1.0), (3.0, 81, 0.9),
    (4.0, 83, 1.5), (5.5, 81, 0.5), (6.0, 78, 1.0), (7.0, 74, 0.9),
    (8.0, 79, 1.0), (9.0, 83, 1.0), (10.0, 86, 1.5), (11.5, 83, 0.45),
    (12.0, 81, 2.25), (14.5, 78, 0.75),
    # 0.75-beat breath at bar 151 before epic bVI -> bVII -> I lift!
    (16.0, 78, 1.0), (17.0, 81, 1.0), (18.0, 86, 1.5), (19.5, 85, 0.45),
    (20.0, 82, 1.5), (21.5, 81, 0.5), (22.0, 77, 1.0), (23.0, 74, 0.9),
    (24.0, 84, 1.5), (25.5, 83, 0.5), (26.0, 79, 1.0), (27.0, 76, 0.9),
    (28.0, 81, 1.5), (29.5, 85, 0.5), (30.0, 86, 1.4),
    # 0.6-beat sunrise lift breath before Choir entry at bar 156!
]

# Bars 148-155: Cellos Legato warm soaring tenor counter-melody
MANA_SUNRISE_W1_CEL: List[Tuple[float, int, float]] = [
    (0.0, 57, 2.0), (2.0, 62, 1.75),
    (4.0, 59, 1.5), (5.5, 62, 0.5), (6.0, 66, 1.75),
    (8.0, 62, 1.5), (9.5, 59, 0.5), (10.0, 55, 1.75),
    (12.0, 57, 2.0), (14.0, 61, 1.25),
    (16.0, 62, 2.0), (18.0, 57, 1.75),
    (20.0, 58, 1.5), (21.5, 62, 0.5), (22.0, 65, 1.75),
    (24.0, 64, 1.5), (25.5, 60, 0.5), (26.0, 55, 1.75),
    (28.0, 57, 3.2),
]

# Bars 156-163 (Wave 2 — Radiant Choir & Counterpoint): G, A, F#m, Bm | Bb, C, D, A
# Brand-new exultant soaring theme (Solo Violin + Solo Flute radiant partner!)
MANA_SUNRISE_W2_VLN: List[Tuple[float, int, float]] = [
    (0.0, 79, 1.0), (1.0, 83, 1.0), (2.0, 86, 1.5), (3.5, 83, 0.45),
    (4.0, 85, 1.5), (5.5, 83, 0.5), (6.0, 81, 1.5),
    (8.0, 81, 1.0), (9.0, 85, 1.0), (10.0, 88, 1.5), (11.5, 85, 0.45),
    (12.0, 86, 2.0), (14.0, 83, 1.0),
    # 1.0-beat breath at bar 159!
    (16.0, 82, 1.5), (17.5, 86, 1.5), (19.0, 89, 0.9),
    (20.0, 88, 1.5), (21.5, 84, 0.5), (22.0, 86, 1.0), (23.0, 88, 0.9),
    (24.0, 90, 2.0), (26.0, 86, 1.5),
    (28.0, 85, 1.75),
    # Bar 163 beats 2-4 open for triumphant brass fanfare pickup!
]

# Bars 156-163: Solo Flute luminous upper-6th/echo partner (NEVER flat unison!)
MANA_SUNRISE_W2_FLUTE: List[Tuple[float, int, float]] = [
    (2.0, 91, 1.5), (3.5, 88, 0.45),
    (6.0, 88, 1.5), (7.5, 85, 0.45),
    (10.0, 93, 1.5), (11.5, 90, 0.45),
    (14.0, 90, 1.25),
    (18.0, 93, 1.5), (19.5, 91, 0.45),
    (22.0, 91, 1.5), (23.5, 93, 0.45),
    (24.0, 93, 2.0), (26.0, 90, 1.5),
]

# Bars 156-163: Oboes lyrical contrapuntal inner voice
MANA_SUNRISE_W2_OBOE: List[Tuple[float, int, float]] = [
    (0.0, 71, 1.5), (1.5, 74, 1.5),
    (4.0, 73, 1.5), (5.5, 76, 1.5),
    (8.0, 73, 1.5), (9.5, 76, 0.5), (10.0, 81, 1.5),
    (12.0, 78, 2.2),
    (16.0, 74, 1.5), (17.5, 77, 1.5),
    (20.0, 76, 1.5), (21.5, 79, 1.5),
    (24.0, 78, 2.5),
]

# Bars 164-171 (Wave 3 — 200-Piece Grand Apotheosis): D, Bm, Bb, C | G, A, Bb, C
# Evolved ecstatic finale climax (Vln1 + Trumpets)
MANA_APOTHEOSIS_W3: List[Tuple[float, int, float]] = [
    (0.0, 86, 1.5), (1.5, 85, 0.5), (2.0, 81, 1.0), (3.0, 86, 0.9),
    (4.0, 90, 1.5), (5.5, 86, 0.5), (6.0, 83, 1.5),
    (8.0, 82, 1.0), (9.0, 86, 1.0), (10.0, 89, 1.5), (11.5, 86, 0.45),
    (12.0, 88, 2.0), (14.0, 84, 1.0),
    # 1.0-beat majestic breath before final soaring climb!
    (16.0, 83, 1.0), (17.0, 86, 1.0), (18.0, 91, 1.5), (19.5, 88, 0.45),
    (20.0, 88, 1.5), (21.5, 85, 0.5), (22.0, 81, 1.5),
    (24.0, 82, 1.0), (25.0, 86, 1.0), (26.0, 89, 1.5), (27.5, 86, 0.45),
    (28.0, 88, 1.5), (29.5, 86, 0.5), (30.0, 84, 1.75),
]

# Bars 164-171: French Horns Heroic independent noble tenor counter-melody (NOT duplicating melody!)
MANA_APOTHEOSIS_HORNS: List[Tuple[float, int, float]] = [
    (0.0, 62, 1.5), (1.5, 66, 0.5), (2.0, 69, 1.5),
    (4.0, 66, 1.5), (5.5, 71, 0.5), (6.0, 74, 1.5),
    (8.0, 70, 1.5), (9.5, 69, 0.5), (10.0, 65, 1.5),
    (12.0, 67, 1.5), (13.5, 72, 1.5),
    (16.0, 67, 1.5), (17.5, 71, 0.5), (18.0, 74, 1.5),
    (20.0, 73, 1.5), (21.5, 69, 0.5), (22.0, 64, 1.5),
    (24.0, 65, 1.5), (25.5, 70, 0.5), (26.0, 74, 1.5),
    (28.0, 72, 1.5), (29.5, 74, 0.5), (30.0, 76, 1.75),
]

# Bars 164-171: Piccolo & Flutes airy celestial crown descant (high above mud zone!)
MANA_APOTHEOSIS_PICC: List[Tuple[float, int, float]] = [
    (2.5, 90, 0.5), (3.0, 93, 0.8),
    (6.5, 90, 0.5), (7.0, 95, 0.8),
    (10.5, 93, 0.5), (11.0, 94, 0.8),
    (14.5, 91, 0.5), (15.0, 96, 0.8),
    (18.5, 95, 0.5), (19.0, 93, 0.8),
    (22.5, 93, 0.5), (23.0, 95, 0.8),
    (26.5, 93, 0.5), (27.0, 94, 0.8),
    (30.0, 96, 1.6),
]

# --- Movement VIII: Epilogue: Seed of the World (D Major, 60 BPM) ---
# Bars 172-175: D, Bb, C, D (Violins I + Horns -12 graceful unwinding sunset)
EPILOGUE_FAREWELL: List[Tuple[float, int, float]] = [
    (0.0, 86, 2.0), (2.0, 81, 1.8),
    (4.0, 82, 2.0), (6.0, 86, 1.8),
    (8.0, 84, 2.0), (10.0, 79, 1.8),
    (12.0, 78, 3.2),
]

# Bars 174-175: Cor Anglais tender nostalgic echo as brass exits
EPILOGUE_ENG_HORN: List[Tuple[float, int, float]] = [
    (1.5, 67, 1.0), (2.5, 64, 1.25),
    (4.0, 66, 2.5),
]

# Bars 176-178: G, D, C (Solo Flute tender Dawn reminiscence transformed into D Major!)
EPILOGUE_FLUTE_CODA: List[Tuple[float, int, float]] = [
    (0.0, 74, 1.25), (1.25, 76, 0.75), (2.0, 78, 1.75),
    (4.0, 81, 1.5), (5.5, 78, 0.5), (6.0, 76, 1.25),
    # Gentle breath before final sunset resolution
    (8.0, 79, 1.5), (9.5, 76, 1.0), (10.5, 74, 1.25),
]


def _build_chart() -> List[Tuple[str, int]]:
    c: List[Tuple[str, int]] = []
    # Mvt I (0-15, Dm)
    c += [(k, 0) for k in ["i", "IV_dor", "bVI", "bVII", "i", "bVII", "bVI", "V7"]]
    c += [(k, 0) for k in ["i", "IV_dor", "bIII", "bVII", "bVI", "bVII", "i", "v"]]
    # Mvt II (16-39, Am)
    c += [(k, -5) for k in ["i", "bVII", "bVI", "bVII", "i", "v", "bVI", "V7"]]
    c += [(k, -5) for k in ["bIII", "bVII", "i", "bVI", "iv", "bVII", "bIII", "V7"]]
    c += [(k, -5) for k in ["i", "bVII", "bVI", "bVII", "bVI", "bVII", "i", "i"]]
    # Mvt III (40-63, Em)
    c += [(k, 2) for k in ["i", "IV_dor", "i", "IV_dor", "bVI", "bVII", "i", "v"]]
    c += [(k, 2) for k in ["bIII", "bVII", "IV_dor", "i", "bVI", "bVII", "II7", "V7"]]
    c += [(k, 2) for k in ["i", "IV_dor", "bVI", "bVII", "iv", "bVI", "bVII", "V7"]]
    # Mvt IV (64-95, Dm)
    c += [(k, 0) for k in ["i", "bVII", "bVI", "bVII", "i", "bVI", "bVII", "i"]]
    c += [(k, 0) for k in ["bIII", "bVII", "iv", "i", "bVI", "bVII", "bIII", "V7"]]
    c += [(k, 0) for k in ["i", "bVI", "bVII", "i", "iv", "bVII", "bIII", "bVI"]]
    c += [(k, 0) for k in ["bVI", "bVII", "i", "bVI", "bVII", "bVII", "II7", "II7"]]
    # Mvt V (96-131, Em -> F#m)
    c += [(k, 2) for k in ["i", "bVII", "bVI", "V7", "i", "bVII", "bVI", "V7"]]
    c += [(k, 2) for k in ["iv", "bVII", "bIII", "bVI", "bII", "bVI", "bII", "V7"]]
    c += [(k, 4) for k in ["i", "bVII", "bVI", "V7", "i", "bVI", "bVII", "i"]]
    c += [(k, 4) for k in ["iv", "bVII", "bIII", "bVI", "bII", "bVI", "II7", "V7"]]
    c += [(k, 4) for k in ["bVI", "bVII", "i", "bVII"]]
    # Mvt VI (132-147, G Major)
    c += [(k, 5) for k in ["IMaj", "vi", "IV_dor", "VMaj", "iii", "vi", "IV_dor", "VMaj"]]
    c += [(k, 5) for k in ["IMaj", "vi", "IV_dor", "iii", "vi", "IV_dor", "IMaj", "IMaj"]]
    # Mvt VII (148-171, D Major)
    c += [(k, 0) for k in ["IMaj", "vi", "IV_dor", "VMaj", "IMaj", "bVI", "bVII", "IMaj"]]
    c += [(k, 0) for k in ["IV_dor", "VMaj", "iii", "vi", "bVI", "bVII", "IMaj", "VMaj"]]
    c += [(k, 0) for k in ["IMaj", "vi", "bVI", "bVII", "IV_dor", "VMaj", "bVI", "bVII"]]
    # Mvt VIII (172-180, D Major)
    c += [(k, 0) for k in ["IMaj", "bVI", "bVII", "IMaj", "IV_dor", "IMaj", "bVII", "IMaj", "IMaj"]]
    return c


def _lift_above(pitch: int, floor_midi: int) -> int:
    p = int(pitch)
    while p < floor_midi:
        p += 12
    return p


def _fit_band(pitch: int, lo: int, hi: int) -> int:
    p = int(pitch)
    while p < lo:
        p += 12
    while p > hi:
        p -= 12
    return max(lo, min(hi, p))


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

    # ==========================================================================
    # 38 REAL STUDIO-SAMPLED TRACKS
    # Role-calibrated headroom, de-clustered concert hall seating (pan),
    # clean non-overlapping presence/low-end EQ, and restrained hall sends.
    # ==========================================================================

    # --- Concert Grand Piano & Mana Magic Ensemble (6 tracks) ---
    piano = mk(
        "01_concert_grand_piano.wav", ["Grand Piano/Grand Piano.sfz"], (21, 108),
        bus="Solo Piano Bus", display_name="01 Concert Grand Piano (Soloist)",
        color=[118, 198, 255], role="solo",
        fader_db=2.2, hall_send_db=-8.8, pan=-0.08, desks=1,
        timing_ms=3.0, detune_cents=0.4, hall_tier="stage_spotlight",
        target_db=-4.2, release_override=0.90, veltrack_override=86.0,
        use_compressor=True,
        eq_params={"hpf_on": 1.0, "hpf_freq": 46.0, "low_mid_freq": 265.0, "low_mid_gain": -1.4,
                   "high_mid_freq": 3000.0, "high_mid_gain": 1.2, "high_shelf_freq": 10000.0, "high_shelf_gain": 1.2},
    )
    harps = mk(
        "04_dual_concert_harps.wav", ["Concert Harp.sfz"], (36, 96),
        bus="Mana Magic Bus", display_name="02 Dual Concert Harps",
        color=[82, 228, 248], role="rhythm",
        fader_db=0.4, hall_send_db=-7.8, echo_send_db=-11.5, pan=-0.58, desks=2, pan_spread=0.18,
        timing_ms=6.0, detune_cents=2.0, hall_tier="mid_winds_keys", target_db=-7.8,
        eq_params={"hpf_on": 1.0, "hpf_freq": 120.0, "low_mid_freq": 320.0, "low_mid_gain": -1.4,
                   "high_shelf_freq": 9500.0, "high_shelf_gain": 1.4},
    )
    marimba = mk(
        "05_mana_marimba.wav", ["Percussion/Marimba Hits.sfz"], (36, 96),
        bus="Mana Magic Bus", display_name="03 Mana Forest Marimba",
        color=[96, 232, 152], role="rhythm",
        fader_db=-1.6, hall_send_db=-10.2, pan=-0.42, desks=1,
        timing_ms=3.5, detune_cents=1.0, hall_tier="mid_winds_keys", target_db=-8.2,
        eq_params={"hpf_on": 1.0, "hpf_freq": 115.0, "low_mid_freq": 300.0, "low_mid_gain": -1.8,
                   "high_mid_freq": 2600.0, "high_mid_gain": -0.8},
    )
    vibe = mk(
        "06_corridors_vibraphone.wav", ["Percussion/Vibraphone.sfz"], (48, 89),
        bus="Mana Magic Bus", display_name="04 Corridors Vibraphone",
        color=[116, 238, 220], role="rhythm",
        fader_db=-1.8, hall_send_db=-8.0, echo_send_db=-13.0, pan=0.44, desks=1,
        timing_ms=4.0, detune_cents=1.0, hall_tier="mid_winds_keys", target_db=-8.6,
        eq_params={"hpf_on": 1.0, "hpf_freq": 200.0, "low_mid_freq": 380.0, "low_mid_gain": -1.5,
                   "high_shelf_freq": 9500.0, "high_shelf_gain": 1.2},
    )
    celes = mk(
        "07_crystal_celesta.wav", ["Percussion/Celeste.sfz"], (60, 108),
        bus="Mana Magic Bus", display_name="05 Crystal Celesta",
        color=[152, 242, 255], role="pad",
        fader_db=-0.6, hall_send_db=-7.2, echo_send_db=-10.5, pan=0.54, desks=1,
        timing_ms=4.0, detune_cents=1.0, hall_tier="mid_winds_keys", target_db=-9.2,
        release_override=1.6,
        eq_params={"hpf_on": 1.0, "hpf_freq": 320.0, "high_shelf_freq": 9500.0, "high_shelf_gain": 1.8},
    )
    conga = mk(
        "08_mana_hand_congas.wav", ["Percussion/Conga.sfz"], (48, 52),
        bus="Mana Magic Bus", display_name="06 Mana Hand Congas",
        color=[218, 156, 86], role="percussion",
        fader_db=-1.8, hall_send_db=-12.0, pan=0.58, desks=1,
        timing_ms=4.0, detune_cents=0.5, hall_tier="mid_winds_keys", target_db=-8.0,
        eq_params={"hpf_on": 1.0, "hpf_freq": 100.0, "low_mid_freq": 290.0, "low_mid_gain": -1.6,
                   "mid_freq": 900.0, "mid_gain": 1.0},
    )

    # --- 140-Piece Grand Symphony Strings & Soloists (14 tracks) ---
    vln1_leg = mk(
        "09_violins1_legato_32p.wav", ["Strings - Performance/1st Violins Sustain.sfz"], (55, 96),
        bus="High Strings Bus", display_name="07 Violins I Legato (32p)",
        color=[248, 200, 74], role="lead",
        fader_db=1.6, hall_send_db=-8.0, pan=-0.62, desks=3, pan_spread=0.16,
        timing_ms=12.0, detune_cents=4.8, vib_rate=5.3, vib_depth=14.0, vib_delay=0.22,
        hall_tier="front_strings", target_db=-4.8, auto_sustain_loop=True, use_compressor=True,
        eq_params={"hpf_on": 1.0, "hpf_freq": 180.0, "low_mid_freq": 340.0, "low_mid_gain": -1.5,
                   "high_mid_freq": 3400.0, "high_mid_gain": 1.4, "high_shelf_freq": 10000.0, "high_shelf_gain": 1.8},
    )
    vln1_stac = mk(
        "10_violins1_staccato_32p.wav", ["Strings - Performance/1st Violins Staccato.sfz"], (55, 96),
        bus="High Strings Bus", display_name="08 Violins I Staccato (32p)",
        color=[240, 182, 62], role="rhythm",
        fader_db=-0.6, hall_send_db=-10.2, pan=-0.58, desks=3, pan_spread=0.15,
        timing_ms=5.5, detune_cents=3.8, hall_tier="front_strings", target_db=-8.2,
        eq_params={"hpf_on": 1.0, "hpf_freq": 200.0, "high_shelf_freq": 10000.0, "high_shelf_gain": 1.0},
    )
    vln2_leg = mk(
        "11_violins2_legato_28p.wav", ["Strings - Performance/2nd Violins Sustain.sfz"], (55, 96),
        bus="High Strings Bus", display_name="09 Violins II Legato (28p)",
        color=[234, 174, 58], role="pad",
        fader_db=-2.2, hall_send_db=-7.8, pan=-0.36, desks=3, pan_spread=0.16,
        timing_ms=13.0, detune_cents=5.0, vib_rate=5.1, vib_depth=12.0, vib_delay=0.24,
        hall_tier="front_strings", target_db=-9.0, auto_sustain_loop=True,
        eq_params={"hpf_on": 1.0, "hpf_freq": 165.0, "low_mid_freq": 340.0, "low_mid_gain": -1.8,
                   "high_mid_freq": 2800.0, "high_mid_gain": -1.0},
    )
    vln2_stac = mk(
        "12_violins2_staccato_28p.wav", ["Strings - Performance/2nd Violins Staccato.sfz"], (55, 96),
        bus="High Strings Bus", display_name="10 Violins II Staccato (28p)",
        color=[224, 158, 52], role="rhythm",
        fader_db=-0.8, hall_send_db=-10.2, pan=-0.34, desks=3, pan_spread=0.15,
        timing_ms=5.8, detune_cents=4.0, hall_tier="front_strings", target_db=-8.4,
        eq_params={"hpf_on": 1.0, "hpf_freq": 180.0, "low_mid_freq": 320.0, "low_mid_gain": -1.2},
    )
    vla_leg = mk(
        "13_violas_legato_24p.wav", ["Strings - Performance/Violas Sustain.sfz"], (48, 84),
        bus="Low Strings Bus", display_name="11 Violas Legato (24p)",
        color=[214, 144, 48], role="pad",
        fader_db=-2.0, hall_send_db=-8.2, pan=0.06, desks=3, pan_spread=0.18,
        timing_ms=13.5, detune_cents=4.8, vib_rate=4.9, vib_depth=11.0, vib_delay=0.25,
        hall_tier="front_strings", target_db=-9.0, auto_sustain_loop=True,
        eq_params={"hpf_on": 1.0, "hpf_freq": 125.0, "low_mid_freq": 290.0, "low_mid_gain": -1.8,
                   "high_mid_freq": 2600.0, "high_mid_gain": -0.8},
    )
    vla_stac = mk(
        "14_violas_staccato_24p.wav", ["Strings - Performance/Violas Staccato.sfz"], (48, 84),
        bus="Low Strings Bus", display_name="12 Violas Staccato (24p)",
        color=[204, 134, 44], role="rhythm",
        fader_db=-0.6, hall_send_db=-10.8, pan=0.10, desks=3, pan_spread=0.16,
        timing_ms=5.8, detune_cents=4.0, hall_tier="front_strings", target_db=-8.4,
        eq_params={"hpf_on": 1.0, "hpf_freq": 140.0, "low_mid_freq": 280.0, "low_mid_gain": -1.2},
    )
    cel_leg = mk(
        "15_cellos_legato_20p.wav", ["Strings - Performance/Celli Sustain.sfz"], (36, 73),
        bus="Low Strings Bus", display_name="13 Cellos Legato (20p)",
        color=[194, 120, 40], role="pad",
        fader_db=-1.0, hall_send_db=-8.8, pan=0.36, desks=3, pan_spread=0.16,
        timing_ms=13.5, detune_cents=4.6, vib_rate=4.7, vib_depth=12.0, vib_delay=0.24,
        hall_tier="front_strings", target_db=-9.0, auto_sustain_loop=True,
        eq_params={"hpf_on": 1.0, "hpf_freq": 62.0, "low_mid_freq": 260.0, "low_mid_gain": -1.8},
    )
    cel_stac = mk(
        "16_cellos_staccato_20p.wav", ["Strings - Performance/Celli Staccato.sfz"], (36, 73),
        bus="Low Strings Bus", display_name="14 Cellos Staccato (20p)",
        color=[184, 110, 38], role="rhythm",
        fader_db=-0.4, hall_send_db=-11.2, pan=0.40, desks=3, pan_spread=0.15,
        timing_ms=5.2, detune_cents=3.6, hall_tier="front_strings", target_db=-8.0,
        eq_params={"hpf_on": 1.0, "hpf_freq": 72.0, "low_mid_freq": 250.0, "low_mid_gain": -1.6},
    )
    bas_leg = mk(
        "17_basses_legato_16p.wav", ["Strings - Performance/Basses Sustain.sfz"], (24, 60),
        bus="Low Strings Bus", display_name="15 Contrabasses Legato (16p)",
        color=[170, 96, 34], role="bass",
        fader_db=-1.2, hall_send_db=-13.5, pan=0.68, desks=2, pan_spread=0.14,
        timing_ms=12.5, detune_cents=4.0, hall_tier="front_strings", target_db=-7.2,
        auto_sustain_loop=True,
        eq_params={"hpf_on": 1.0, "hpf_freq": 28.0, "low_shelf_freq": 68.0, "low_shelf_gain": 1.4,
                   "low_mid_freq": 230.0, "low_mid_gain": -2.4},
    )
    bas_stac = mk(
        "18_basses_staccato_16p.wav", ["Strings - Performance/Basses Staccato.sfz"], (24, 60),
        bus="Low Strings Bus", display_name="16 Contrabasses Staccato (16p)",
        color=[160, 88, 32], role="bass",
        fader_db=-0.8, hall_send_db=-14.0, pan=0.66, desks=2, pan_spread=0.12,
        timing_ms=5.2, detune_cents=3.4, hall_tier="front_strings", target_db=-7.5,
        eq_params={"hpf_on": 1.0, "hpf_freq": 32.0, "low_mid_freq": 230.0, "low_mid_gain": -2.0},
    )
    str_pizz = mk(
        "19_strings_pizzicato.wav",
        [("Strings - Performance/1st Violins Pizzicato.sfz", 0.0),
         ("Strings - Performance/Celli Pizzicato.sfz", 0.0)], (36, 92),
        bus="Low Strings Bus", display_name="17 Strings Pizzicato",
        color=[236, 168, 92], role="rhythm",
        fader_db=-0.8, hall_send_db=-10.0, pan=-0.14, desks=2, pan_spread=0.28,
        timing_ms=5.8, detune_cents=3.2, hall_tier="front_strings", target_db=-8.2,
        eq_params={"hpf_on": 1.0, "hpf_freq": 72.0, "low_mid_freq": 270.0, "low_mid_gain": -1.2},
    )
    str_trem = mk(
        "20_strings_tremolo.wav", ["Strings - Performance/1st Violins Tremolo.sfz"], (55, 96),
        bus="High Strings Bus", display_name="18 Strings Tremolo",
        color=[242, 154, 68], role="pad",
        fader_db=-2.8, hall_send_db=-7.2, pan=-0.18, desks=2, pan_spread=0.32,
        timing_ms=11.0, detune_cents=4.8, hall_tier="front_strings", target_db=-9.5,
        eq_params={"hpf_on": 1.0, "hpf_freq": 280.0, "high_shelf_freq": 10000.0, "high_shelf_gain": 1.4},
    )
    solo_vln = mk(
        "21_concertmaster_violin.wav", ["Strings - Performance/Violin Solo 1 Sustain.sfz"], (55, 96),
        bus="High Strings Bus", display_name="19 Concertmaster Solo Violin",
        color=[255, 226, 118], role="solo",
        fader_db=2.2, hall_send_db=-8.0, pan=-0.28, desks=1,
        timing_ms=4.0, detune_cents=1.4, vib_rate=5.6, vib_depth=17.0, vib_delay=0.18,
        hall_tier="stage_spotlight", target_db=-4.4, auto_sustain_loop=True, use_compressor=True,
        eq_params={"hpf_on": 1.0, "hpf_freq": 195.0, "high_mid_freq": 3200.0, "high_mid_gain": 1.8,
                   "high_shelf_freq": 10000.0, "high_shelf_gain": 1.4},
    )
    solo_cel = mk(
        "22_principal_solo_cello.wav", ["Strings - Performance/Cello Solo Sustain.sfz"], (36, 84),
        bus="Low Strings Bus", display_name="20 Principal Solo Cello",
        color=[252, 194, 96], role="solo",
        fader_db=2.4, hall_send_db=-8.2, pan=0.26, desks=1,
        timing_ms=4.5, detune_cents=1.4, vib_rate=5.0, vib_depth=16.0, vib_delay=0.20,
        hall_tier="stage_spotlight", target_db=-4.4, auto_sustain_loop=True, use_compressor=True,
        eq_params={"hpf_on": 1.0, "hpf_freq": 62.0, "low_mid_freq": 265.0, "low_mid_gain": -1.0,
                   "mid_freq": 1250.0, "mid_gain": 1.4, "high_mid_freq": 2900.0, "high_mid_gain": 1.8},
    )

    # --- Woodwind Choir & Soloists (6 tracks) ---
    s_flute = mk(
        "23_solo_flute_alto_flute.wav", ["Woodwinds - Performance/Flute Solo 1 Sustain (looped).sfz"], (60, 96),
        bus="Woodwinds Bus", display_name="21 Solo Concert Flute",
        color=[136, 248, 206], role="solo",
        fader_db=2.0, hall_send_db=-8.0, echo_send_db=-13.5, pan=-0.16, desks=1,
        timing_ms=4.5, detune_cents=1.2, vib_rate=5.4, vib_depth=13.0, vib_delay=0.20,
        hall_tier="stage_spotlight", target_db=-4.6, use_compressor=True,
        eq_params={"hpf_on": 1.0, "hpf_freq": 240.0, "high_mid_freq": 3200.0, "high_mid_gain": 1.2,
                   "high_shelf_freq": 10000.0, "high_shelf_gain": 1.6},
    )
    picc_fl = mk(
        "24_piccolo_4flutes.wav",
        [("Woodwinds - Performance/Flutes Sustain (looped).sfz", 0.0),
         ("Woodwinds - Performance/Piccolo Solo Sustain (looped).sfz", -5.5)], (60, 96),
        bus="Woodwinds Bus", display_name="22 Piccolo & 4 Flutes",
        color=[106, 232, 186], role="counter",
        fader_db=-0.6, hall_send_db=-7.5, pan=-0.32, desks=2, pan_spread=0.14,
        timing_ms=8.5, detune_cents=3.8, vib_rate=5.4, vib_depth=10.0, vib_delay=0.22,
        hall_tier="mid_winds_keys", target_db=-7.0,
        eq_params={"hpf_on": 1.0, "hpf_freq": 320.0, "high_shelf_freq": 10500.0, "high_shelf_gain": 1.2},
    )
    eng_horn = mk(
        "25_cor_anglais.wav", ["Woodwinds - Performance/Cor Anglais Solo Sustain (looped).sfz"], (53, 77),
        bus="Woodwinds Bus", display_name="23 Cor Anglais (English Horn)",
        color=[82, 212, 172], role="solo",
        fader_db=2.2, hall_send_db=-8.0, pan=0.18, desks=1,
        timing_ms=5.0, detune_cents=1.2, vib_rate=5.1, vib_depth=13.0, vib_delay=0.22,
        hall_tier="stage_spotlight", target_db=-4.6,
        eq_params={"hpf_on": 1.0, "hpf_freq": 175.0, "mid_freq": 1150.0, "mid_gain": 1.5,
                   "high_mid_freq": 2800.0, "high_mid_gain": 0.8},
    )
    oboes = mk(
        "26_oboes_4p.wav", ["Woodwinds - Performance/Oboes Sustain (looped).sfz"], (58, 91),
        bus="Woodwinds Bus", display_name="24 Oboes (4p)",
        color=[72, 198, 158], role="counter",
        fader_db=0.4, hall_send_db=-7.8, pan=0.12, desks=2, pan_spread=0.12,
        timing_ms=7.8, detune_cents=3.5, vib_rate=5.2, vib_depth=11.0, vib_delay=0.24,
        hall_tier="mid_winds_keys", target_db=-6.6,
        eq_params={"hpf_on": 1.0, "hpf_freq": 220.0, "mid_freq": 1450.0, "mid_gain": 0.9,
                   "high_mid_freq": 3600.0, "high_mid_gain": -0.8},
    )
    clarinets = mk(
        "27_clarinets_4p.wav", ["Woodwinds - Performance/Clarinets Sustain (looped).sfz"], (50, 89),
        bus="Woodwinds Bus", display_name="25 Clarinets (4p)",
        color=[84, 208, 194], role="pad",
        fader_db=-2.4, hall_send_db=-8.2, pan=-0.22, desks=2, pan_spread=0.14,
        timing_ms=8.0, detune_cents=3.4, hall_tier="mid_winds_keys", target_db=-9.0,
        eq_params={"hpf_on": 1.0, "hpf_freq": 165.0, "low_mid_freq": 330.0, "low_mid_gain": -1.6,
                   "high_mid_freq": 2800.0, "high_mid_gain": -0.8},
    )
    bassoons = mk(
        "28_bassoons_contrabassoon.wav",
        [("Woodwinds - Performance/Bassoons Sustain (looped).sfz", 0.0),
         ("Woodwinds - Performance/Contrabassoon Solo Sustain (looped).sfz", -1.5)], (34, 58),
        bus="Woodwinds Bus", display_name="26 Bassoons & Contrabassoon",
        color=[48, 158, 144], role="bass",
        fader_db=-2.2, hall_send_db=-11.5, pan=0.30, desks=2, pan_spread=0.14,
        timing_ms=9.0, detune_cents=3.6, hall_tier="mid_winds_keys", target_db=-8.2,
        eq_params={"hpf_on": 1.0, "hpf_freq": 52.0, "low_mid_freq": 240.0, "low_mid_gain": -2.2},
    )

    # --- Grand Symphonic Brass (5 tracks) ---
    horns_hero = mk(
        "29_french_horns_8p_heroic.wav", ["Brass - Performance/Horns Marcato.sfz"], (40, 77),
        bus="Grand Brass Bus", display_name="27 French Horns Heroic (8p)",
        color=[254, 198, 44], role="lead",
        fader_db=1.2, hall_send_db=-7.5, pan=-0.46, desks=2, pan_spread=0.18,
        timing_ms=9.5, detune_cents=4.2, hall_tier="rear_brass_perc", target_db=-5.0,
        use_compressor=True,
        eq_params={"hpf_on": 1.0, "hpf_freq": 85.0, "low_mid_freq": 270.0, "low_mid_gain": -1.6,
                   "mid_freq": 1050.0, "mid_gain": 1.2},
    )
    horns_sus = mk(
        "30_french_horns_8p_sustain.wav", ["Brass - Performance/Horns Sustain.sfz"], (40, 77),
        bus="Grand Brass Bus", display_name="28 French Horns Sustain (8p)",
        color=[240, 180, 42], role="pad",
        fader_db=-2.4, hall_send_db=-7.8, pan=-0.38, desks=2, pan_spread=0.20,
        timing_ms=13.5, detune_cents=4.8, hall_tier="rear_brass_perc", target_db=-9.0,
        eq_params={"hpf_on": 1.0, "hpf_freq": 90.0, "low_mid_freq": 290.0, "low_mid_gain": -2.0,
                   "high_mid_freq": 2600.0, "high_mid_gain": -1.0},
    )
    trumpets = mk(
        "31_trumpets_6p_fanfare.wav", ["Brass - Performance/Trumpets Marcato (looped).sfz"], (52, 88),
        bus="Grand Brass Bus", display_name="29 Orchestral Trumpets (6p)",
        color=[255, 222, 82], role="lead",
        fader_db=0.8, hall_send_db=-7.8, pan=0.22, desks=2, pan_spread=0.18,
        timing_ms=8.5, detune_cents=4.0, hall_tier="rear_brass_perc", target_db=-5.0,
        use_compressor=True,
        eq_params={"hpf_on": 1.0, "hpf_freq": 180.0, "high_mid_freq": 2800.0, "high_mid_gain": 1.0},
    )
    trombones = mk(
        "32_trombones_6p_power.wav",
        [("Brass - Performance/Trombones Marcato (looped).sfz", 0.0),
         ("Brass - Performance/Bass Trombone Solo Sustain (looped).sfz", -2.5)], (40, 74),
        bus="Grand Brass Bus", display_name="30 Tenor & Bass Trombones (6p)",
        color=[226, 148, 40], role="counter",
        fader_db=-0.6, hall_send_db=-8.8, pan=0.48, desks=2, pan_spread=0.18,
        timing_ms=9.5, detune_cents=4.2, hall_tier="rear_brass_perc", target_db=-7.2,
        eq_params={"hpf_on": 1.0, "hpf_freq": 60.0, "low_mid_freq": 250.0, "low_mid_gain": -2.2,
                   "mid_freq": 950.0, "mid_gain": 0.8},
    )
    tubas = mk(
        "33_concert_tubas_2p.wav", ["Brass - Performance/Tuba Sustain (looped).sfz"], (28, 62),
        bus="Grand Brass Bus", display_name="31 Concert Tubas (2p)",
        color=[186, 116, 32], role="bass",
        fader_db=-2.8, hall_send_db=-13.0, pan=0.64, desks=2, pan_spread=0.12,
        timing_ms=11.5, detune_cents=3.2, hall_tier="rear_brass_perc", target_db=-8.8,
        eq_params={"hpf_on": 1.0, "hpf_freq": 30.0, "low_shelf_freq": 70.0, "low_shelf_gain": 1.2,
                   "low_mid_freq": 240.0, "low_mid_gain": -2.8},
    )

    # --- Cathedral Pipe Organ & 80-Voice Double Opera Choir (4 tracks) ---
    organ = mk(
        "34_cathedral_pipe_organ.wav",
        [("Organ/Pedal - Bourdon 16ft.sfz", -2.0), ("Organ/Great - Bourdon 16ft.sfz", -3.5),
         ("Organ/Great - Open Diapason 8ft.sfz", -0.5), ("Organ/Great - Principal 4ft.sfz", -2.5),
         ("Organ/Great - Fifteenth 2ft.sfz", -5.0)], (36, 91),
        bus="Organ Choir Bus", display_name="32 Cathedral Pipe Organ (5-Rank)",
        color=[164, 88, 246], role="pad",
        fader_db=-4.2, hall_send_db=-7.2, pan=0.0, desks=1,
        timing_ms=4.0, detune_cents=1.0, hall_tier="cathedral_loft", target_db=-10.2,
        release_override=0.75,
        eq_params={"hpf_on": 1.0, "hpf_freq": 38.0, "low_mid_freq": 260.0, "low_mid_gain": -3.4,
                   "high_mid_freq": 2400.0, "high_mid_gain": -1.2},
    )
    choir_m = mk(
        "35_male_opera_choir_40v.wav", ["Chorus - Performance/Large Chorus.sfz"], (43, 66),
        bus="Organ Choir Bus", display_name="33 Male Opera Choir (40v)",
        color=[182, 108, 244], role="pad",
        fader_db=-2.0, hall_send_db=-6.5, pan=0.28, desks=2, pan_spread=0.34,
        timing_ms=20.0, detune_cents=5.5, vib_rate=5.0, vib_depth=11.0, vib_delay=0.30,
        hall_tier="cathedral_loft", target_db=-9.0,
        eq_params={"hpf_on": 1.0, "hpf_freq": 115.0, "low_mid_freq": 285.0, "low_mid_gain": -2.2,
                   "high_mid_freq": 2600.0, "high_mid_gain": -0.8},
    )
    choir_f = mk(
        "36_female_opera_choir_40v.wav", ["Chorus - Performance/Large Chorus.sfz"], (67, 84),
        bus="Organ Choir Bus", display_name="34 Female Opera Choir (40v)",
        color=[218, 118, 248], role="pad",
        fader_db=-1.6, hall_send_db=-6.2, pan=-0.26, desks=2, pan_spread=0.34,
        timing_ms=20.0, detune_cents=5.5, vib_rate=5.4, vib_depth=13.0, vib_delay=0.28,
        hall_tier="cathedral_loft", target_db=-9.0,
        eq_params={"hpf_on": 1.0, "hpf_freq": 210.0, "low_mid_freq": 360.0, "low_mid_gain": -1.6,
                   "high_shelf_freq": 9500.0, "high_shelf_gain": 1.6},
    )
    choir_s = mk(
        "37_staccato_choir_accents.wav", ["Chorus - Performance/Mixed Chorus.sfz"], (43, 84),
        bus="Organ Choir Bus", display_name="35 Staccato Choir Accents (80v)",
        color=[238, 96, 212], role="rhythm",
        fader_db=-0.2, hall_send_db=-7.5, pan=0.0, desks=2, pan_spread=0.40,
        timing_ms=10.0, detune_cents=4.8, hall_tier="cathedral_loft", target_db=-8.0,
        attack_override=0.052, release_override=0.32, offset_override=55000, veltrack_override=72.0,
        eq_params={"hpf_on": 1.0, "hpf_freq": 160.0, "low_mid_freq": 310.0, "low_mid_gain": -2.0},
    )

    # --- Concert Percussion (3 tracks) ---
    timp = mk(
        "38_concert_timpani_rolls.wav", ["Percussion/Timpani.sfz"], (36, 96),
        bus="Percussion Bus", display_name="36 Concert Timpani & Rolls",
        color=[218, 60, 72], role="percussion",
        fader_db=-0.4, hall_send_db=-10.5, pan=-0.30, desks=1,
        timing_ms=3.5, detune_cents=0.5, hall_tier="rear_brass_perc", target_db=-6.4,
        use_compressor=True,
        eq_params={"hpf_on": 1.0, "hpf_freq": 32.0, "low_mid_freq": 250.0, "low_mid_gain": -2.4},
    )
    drums = mk(
        "39_gran_cassa_military_snare.wav", ["Percussion/Bass Drum & Snare.sfz"], (48, 50),
        bus="Percussion Bus", display_name="37 Gran Cassa & Military Snare",
        color=[238, 84, 78], role="percussion",
        fader_db=-0.2, hall_send_db=-11.2, pan=0.34, desks=2, pan_spread=0.20,
        timing_ms=5.0, detune_cents=0.0, hall_tier="rear_brass_perc", target_db=-6.0,
        use_compressor=True,
        eq_params={"hpf_on": 1.0, "hpf_freq": 28.0, "low_shelf_freq": 66.0, "low_shelf_gain": 1.2,
                   "low_mid_freq": 260.0, "low_mid_gain": -2.0, "high_mid_freq": 3800.0, "high_mid_gain": 1.0},
    )
    cymb = mk(
        "40_piatti_cymbals_tamtam.wav", ["Percussion/Cymbals & Tamtam.sfz"], (48, 60),
        bus="Percussion Bus", display_name="38 Piatti Cymbals & Tam-Tam Gong",
        color=[248, 138, 96], role="percussion",
        fader_db=-0.2, hall_send_db=-7.5, pan=-0.04, desks=1,
        timing_ms=4.0, detune_cents=0.0, hall_tier="rear_brass_perc", target_db=-6.6,
        eq_params={"hpf_on": 1.0, "hpf_freq": 150.0, "high_shelf_freq": 9500.0, "high_shelf_gain": 1.8},
    )

    all_tracks = [
        piano, harps, marimba, vibe, celes, conga,
        vln1_leg, vln1_stac, vln2_leg, vln2_stac, vla_leg, vla_stac,
        cel_leg, cel_stac, bas_leg, bas_stac, str_pizz, str_trem, solo_vln, solo_cel,
        s_flute, picc_fl, eng_horn, oboes, clarinets, bassoons,
        horns_hero, horns_sus, trumpets, trombones, tubas,
        organ, choir_m, choir_f, choir_s,
        timp, drums, cymb,
    ]

    # Macro concert dynamic curve (respects bar 111 subito breath, bar 128-131 unwind, bar 179-180 sunset)
    macro_cc = [
        (0.0,   54,  76),   # Mvt I Dawn (pp-mp)
        (32.0,  64,  84),   # Mvt I bar 8 Flute awakening
        (63.8,  52,  72),   # Mvt I cadence breath
        (64.0,  72,  90),   # Mvt II Wind Scene (mp-mf)
        (160.0, 86, 100),   # Mvt III Corridors (mf)
        (252.0, 96, 108),   # Mvt III bar 63 transition
        (256.0, 108, 114),  # Mvt IV Scars of Time (f)
        (384.0, 118, 122),  # Mvt V Eclipse Em (ff)
        (416.0, 86,  98),   # Mvt V bar 104 Chamber Storm Duel (mf-f contrast!)
        (444.0, 58,  76),   # Mvt V bar 111 subito breath!
        (447.8, 122, 125),  # Mvt V bar 111 crescendo apex
        (448.0, 125, 127),  # Mvt V bar 112 F#m Cathedral Eruption (fff!)
        (512.0, 108, 114),  # Mvt V bar 128 unwinding decrescendo
        (518.0, 74,  88),   # Mvt V bar 129-130 fading strings
        (524.0, 48,  66),   # Mvt V bar 131 solo harp hush
        (528.0, 48,  70),   # Mvt VI Nocturne (pp-mp)
        (588.0, 78,  92),   # Mvt VI bar 147 dawn bloom
        (592.0, 96, 106),   # Mvt VII Wave 1 Golden Sunrise (mf-f)
        (624.0, 110, 116),  # Mvt VII Wave 2 Choir Expansion (f-ff)
        (656.0, 124, 127),  # Mvt VII Wave 3 200-Piece Apotheosis (fff!)
        (688.0, 102, 110),  # Mvt VIII bar 172 sunset resolution
        (704.0, 66,  80),   # Mvt VIII bar 176 intimate flute coda
        (716.0, 50,  64),   # Mvt VIII bar 179 final chord
        (722.0, 22,  26),   # Mvt VIII bar 180 clean fade into hall silence
    ]
    for t in all_tracks:
        for beat, c1, c11 in macro_cc:
            t.dyn(beat, c1, c11)

    # Voice-leading state registers (reset cleanly at key/movement boundaries)
    vl_str: Optional[List[int]] = None      # 3-voice inner strings (cel/vla/vln2)
    vl_ww: Optional[List[int]] = None       # 2-voice woodwinds / horns
    vl_choir_m: Optional[List[int]] = None  # Male choir tenor
    vl_choir_f: Optional[List[int]] = None  # Female choir high soprano

    # ==========================================================================
    # BAR-BY-BAR ORCHESTRAL ACCOMPANIMENT, HOCKETED RHYTHM & VOICE LEADING
    # ==========================================================================
    for bar in range(cm.total_bars):
        if bar in (0, 16, 40, 64, 96, 112, 132, 148, 172):
            vl_str = None
            vl_ww = None
            vl_choir_m = None
            vl_choir_f = None

        ck, tr = chart[bar]
        r0, v0, a0 = SYMPHONIC_CHORDS[ck]
        root = r0 + tr
        voic = [m + tr for m in v0]
        a8 = [m + tr for m in a0]
        b0 = bar * 4.0

        t_hit = root
        while t_hit < 36:
            t_hit += 12
        while t_hit > 48:
            t_hit -= 12
        t_cresc = t_hit + 48

        # ----------------------------------------------------------------------
        # MOVEMENT I: Dawn Beneath the Mana Tree (bars 0..15, Dm, 80 BPM)
        # Chamber transparency: Solo Piano -> Solo Cello dialogue -> Solo Flute
        # ----------------------------------------------------------------------
        if bar < 16:
            if bar < 8:
                # Two-hand human Piano: sparse resonant LH open 5th/10th (<60 MIDI) ONLY!
                lh_root = _fit_band(root, 36, 48)
                lh_fifth = _fit_band(voic[2], 43, 55)
                lh_tenth = _fit_band(voic[1], 50, 59)
                piano.note(lh_root, b0, 3.65, 68, jitter_ms=5.0)
                piano.note(lh_fifth, b0 + 1.0, 2.5, 56, jitter_ms=6.0)
                if bar != 7:
                    piano.note(lh_tenth, b0 + 2.0, 1.65, 58, jitter_ms=6.0)
            else:
                # Bars 8-15: Solo Flute leads -> Harp ripples on beats 0.0 & 2.0 (NOT 8ths!),
                # Celesta single star chimes on phrase landmarks, Piano whisper sigh only in b12-14.
                harps.note(_fit_band(voic[0], 48, 60), b0 + 0.0, 1.85, 62, jitter_ms=4.5)
                harps.note(_fit_band(voic[2], 60, 72), b0 + 0.25, 1.65, 58, jitter_ms=5.0)
                if bar < 15:
                    harps.note(_fit_band(voic[3], 64, 76), b0 + 2.0, 1.75, 60, jitter_ms=5.0)
                    harps.note(_fit_band(voic[4] + 12, 74, 86), b0 + 2.25, 1.5, 54, jitter_ms=5.5)
                if bar in (8, 12, 14):
                    celes.note(_lift_above(voic[4] + 12, 76), b0 + 3.0, 1.9, 58, jitter_ms=4.5)
                if 12 <= bar <= 14:
                    # Delicate Piano whisper sigh on beat 3.0 (interlocking cleanly with Harp 0 & 2!)
                    piano.note(_fit_band(voic[2], 55, 67), b0 + 3.0, 0.9, 50, jitter_ms=6.0)
                    piano.note(_fit_band(voic[4], 64, 74), b0 + 3.12, 0.8, 48, jitter_ms=6.0)

                # Warm pp voice-led chamber strings (leaving beat 3.5 of bar 15 silent for breath!)
                dur_str = 3.2 if bar == 15 else 3.88
                vl_str = voice_lead_chord(vl_str, [voic[0], voic[1], voic[2]], lo=51, hi=72)
                for st in (vln2_leg, vla_leg, cel_leg):
                    st.swell(b0, dur_str, 40, 66, 46, steps=6)
                bas_leg.note(_fit_band(root, 31, 45), b0, dur_str, 52)
                cel_leg.note(vl_str[0], b0, dur_str, 58)
                vla_leg.note(vl_str[1], b0, dur_str, 54)
                vln2_leg.note(vl_str[2], b0, dur_str, 56)

                if bar >= 12:
                    hi_halo = _lift_above(voic[4] + 12, 76)
                    vln1_leg.swell(b0, dur_str, 38, 62, 42, steps=6)
                    vln1_leg.note(hi_halo, b0, dur_str, 54)
                    vl_choir_f = voice_lead_chord(vl_choir_f, [voic[3] + 12], lo=74, hi=83)
                    choir_f.swell(b0, dur_str, 36, 62, 42, steps=6)
                    choir_f.note(vl_choir_f[0], b0, dur_str, 56)

        # ----------------------------------------------------------------------
        # MOVEMENT II: Wind Scene: 600 AD Ballad (bars 16..39, Am, 96 BPM)
        # Folk chamber clarity: A (Cello) -> B (Oboe + Flute echo) -> A' (Flute + Vln1 counter)
        # ----------------------------------------------------------------------
        elif bar < 40:
            if bar < 24:
                # Bars 16-23: Solo Cello leads; Pizzicato on beats 0,2; Piano broken offbeats 1,3 (Harp RESTS!)
                pizz_root = _fit_band(root + 12, 43, 53)
                str_pizz.note(pizz_root, b0 + 0.0, 0.45, 76, jitter_ms=4.0)
                str_pizz.note(_fit_band(voic[2], 52, 64), b0 + 2.0, 0.45, 66, jitter_ms=4.5)
                # Piano gentle folk offbeat comping on beats 1.0 & 3.0 (never colliding with pizz 0 & 2!)
                piano.note(_fit_band(voic[1], 52, 62), b0 + 1.0, 0.85, 62, jitter_ms=5.0)
                if bar in (17, 19, 21, 23):
                    # Delicate crystalline RH chime answering Solo Cello's breath!
                    piano.note(_lift_above(voic[4] + 12, 74), b0 + 3.0, 0.9, 64, jitter_ms=5.0)
                else:
                    piano.note(_fit_band(voic[3], 60, 71), b0 + 3.0, 0.85, 56, jitter_ms=5.0)

                bas_leg.note(_fit_band(root, 31, 45), b0, 3.85, 62)
                vl_ww = voice_lead_chord(vl_ww, [voic[1], voic[2]], lo=52, hi=70)
                vla_leg.note(vl_ww[0], b0, 3.85, 62)
                clarinets.note(vl_ww[1], b0, 3.6, 62)

            elif bar < 32:
                # Bars 24-31: Oboe B-theme + Flute echo; Harp beats 0,1,2,3 (Piano RESTS!),
                # Marimba soft syncopated offbeat 8ths (0.5, 1.5, 2.5, 3.5 ONLY -> zero overlap with Harp!),
                # Light Conga folk pulse (authentic SFZ keys 48, 50, 52!).
                for beat_i, idx in [(0.0, 0), (1.0, 2), (2.0, 4), (3.0, 5)]:
                    harps.note(_fit_band(a8[idx] + 12, 60, 81), b0 + beat_i, 1.3, 66 if beat_i in (0.0, 2.0) else 58, jitter_ms=4.5)
                for off, idx in [(0.5, 1), (1.5, 3), (2.5, 4), (3.5, 2)]:
                    marimba.note(_fit_band(a8[idx], 48, 66), b0 + off, 0.35, 62 if off in (1.5, 3.5) else 54, jitter_ms=3.8)
                for off, p, cv in [(0.0, 48, 72), (1.5, 50, 62), (2.0, 52, 66), (3.5, 50, 58)]:
                    conga.note(p, b0 + off, 0.30, cv, exact_pitch=True)

                bas_leg.note(_fit_band(root, 31, 45), b0, 3.85, 68)
                bassoons.note(_fit_band(voic[0], 41, 53), b0, 3.6, 64)
                vl_str = voice_lead_chord(vl_str, [voic[1], voic[2]], lo=51, hi=68)
                cel_leg.note(vl_str[0], b0, 3.85, 66)
                vla_leg.note(vl_str[1], b0, 3.85, 64)
                horns_sus.note(_fit_band(voic[2], 52, 64), b0, 3.7, 62)

            else:
                # Bars 32-39: Solo Flute A' + Violins I warm counter-melody (vln2_leg rests for clarity!);
                # Pizzicato beats 0,2 + Piano sparse LH anchor even bars 0.0 (octave apart) + Harp high offbeats 0.5,1.5,2.5,3.5
                dur_end = 3.0 if bar == 39 else 3.85
                str_pizz.note(_fit_band(root + 12, 43, 53), b0 + 0.0, 0.45, 78, jitter_ms=4.0)
                if bar < 39:
                    str_pizz.note(_fit_band(voic[2], 51, 54), b0 + 2.0, 0.45, 68, jitter_ms=4.0)
                if bar % 2 == 0:
                    piano.note(_fit_band(root, 33, 45), b0 + 0.0, 2.8, 70, jitter_ms=4.5)
                if bar < 39:
                    for off, idx in [(0.5, 2), (1.5, 4), (2.5, 5), (3.5, 3)]:
                        harps.note(_lift_above(a8[idx] + 12, 74), b0 + off, 1.0, 64, jitter_ms=4.5)
                    for off, p, cv in [(0.0, 48, 74), (1.5, 50, 64), (2.0, 52, 68), (3.5, 50, 60)]:
                        conga.note(p, b0 + off, 0.30, cv, exact_pitch=True)

                bas_leg.note(_fit_band(root, 31, 45), b0, dur_end, 70)
                vl_str = voice_lead_chord(vl_str, [voic[0], voic[1]], lo=51, hi=66)
                cel_leg.note(vl_str[0], b0, dur_end, 68)
                horns_sus.note(vl_str[1], b0, dur_end - 0.1, 66)

        # ----------------------------------------------------------------------
        # MOVEMENT III: Corridors of the Mana Forest (bars 40..63, Em, 120 BPM)
        # True Hiroki Kikuta interlocking hocket — ZERO 3+ pileups, ZERO unison!
        # ----------------------------------------------------------------------
        elif bar < 64:
            if bar == 63:
                # Bar 63: Clean orchestral transition (Mallet/Harp drop out!)
                timp.note(t_cresc, b0, 3.9, 114, exact_pitch=True)
                cymb.note(48, b0, 3.9, 108, exact_pitch=True)
                drums.note(50, b0, 3.9, 106, exact_pitch=True)
            elif bar < 48:
                # Bars 40-47: Solo Piano A lead (LH sparse root on 0.0; bassoons rest until b48!)
                # Hocket slots:
                #   Piano LH = 0.0; Pizz = 0.5, 3.0 (tenor 51-58); Marimba = 0.75, 1.5, 2.5, 3.5 (mid);
                #   Harp = 1.0 (high sparkle); Conga = Kikuta pulse; Celesta = phrase ends b43,47!
                piano.note(_fit_band(root, 36, 48), b0 + 0.0, 1.8, 76, jitter_ms=3.5)
                str_pizz.note(_fit_band(voic[0], 51, 58), b0 + 0.5, 0.35, 76, jitter_ms=3.5)
                str_pizz.note(_fit_band(voic[1], 51, 59), b0 + 3.0, 0.35, 68, jitter_ms=3.5)
                for off, idx, mv in [(0.75, 1, 78), (1.5, 3, 82), (2.5, 5, 80), (3.5, 4, 72)]:
                    marimba.note(_fit_band(a8[idx], 52, 68), b0 + off, 0.32, mv, jitter_ms=3.2)
                if bar != 47:
                    harps.note(_fit_band(a8[4] + 12, 74, 86), b0 + 1.0, 1.4, 70, jitter_ms=4.0)
                if bar in (43, 47):
                    celes.note(_lift_above(a8[5] + 12, 86), b0 + 3.5, 1.4, 72, jitter_ms=3.5)
                for off, p, cv in [(0.0, 48, 82), (0.75, 52, 70), (1.5, 50, 78), (2.0, 48, 74), (2.75, 52, 72), (3.5, 50, 68)]:
                    conga.note(p, b0 + off, 0.28, cv, exact_pitch=True)

                bas_leg.note(_fit_band(root, 31, 45), b0, 3.85, 76)
                vl_str = voice_lead_chord(vl_str, [voic[1], voic[2]], lo=55, hi=70)
                vla_leg.note(vl_str[0], b0, 3.85, 70)
                clarinets.note(vl_str[1], b0, 3.6, 68)

            elif bar < 56:
                # Bars 48-55: Solo Flute B-theme + Cor Anglais dialogue; Piano & Pizz REST!
                # Hocket slots (EXACTLY 1-2 per slot, octave-separated!):
                #   Marimba = 0.0, 0.75, 1.5, 2.5, 3.0 (mid 52..67)
                #   Vibe    = 0.0, 2.0 (shimmering 2-beat harmonies +12, 74..86!)
                #   Harp    = 1.0, 3.5 (crystalline upper sweeps, 66..81!)
                #   Celesta = phrase ends b51, 55 on beat 3.5 (+24!)
                for off, idx, mv in [(0.0, 0, 84), (0.75, 2, 72), (1.5, 4, 82), (2.5, 5, 78), (3.0, 3, 74)]:
                    marimba.note(_fit_band(a8[idx], 52, 67), b0 + off, 0.34, mv, jitter_ms=3.2)
                vibe.note(_fit_band(a8[3] + 12, 74, 86), b0 + 0.0, 1.8, 70, jitter_ms=4.0)
                vibe.note(_fit_band(a8[5] + 12, 74, 88), b0 + 2.0, 1.8, 66, jitter_ms=4.0)
                harps.note(_fit_band(a8[2] + 12, 66, 79), b0 + 1.0, 1.3, 72, jitter_ms=4.0)
                if bar not in (51, 55):
                    harps.note(_fit_band(a8[6] + 12, 71, 84), b0 + 3.5, 0.9, 64, jitter_ms=4.0)
                else:
                    celes.note(_lift_above(a8[5] + 12, 84), b0 + 3.5, 1.4, 74, jitter_ms=3.5)
                for off, p, cv in [(0.0, 48, 86), (0.75, 52, 74), (1.5, 50, 82), (2.0, 48, 78), (2.75, 52, 76), (3.5, 50, 72)]:
                    conga.note(p, b0 + off, 0.28, cv, exact_pitch=True)

                bas_leg.note(_fit_band(root, 31, 45), b0, 3.85, 78)
                bassoons.note(_fit_band(voic[0], 41, 53), b0, 3.6, 72)
                vl_str = voice_lead_chord(vl_str, [voic[0], voic[1], voic[2]], lo=51, hi=72)
                cel_leg.note(vl_str[0], b0, 3.85, 72)
                vla_leg.note(vl_str[1], b0, 3.85, 68)
                vln2_leg.note(vl_str[2], b0, 3.85, 70)

            else:
                # Bars 56-62: A' Orchestral Lift (Vln1 + Horns -12 + Picc descant; Piano RESTS!)
                for off, idx, mv in [(0.0, 0, 88), (0.75, 2, 76), (1.5, 4, 84), (2.5, 5, 82), (3.0, 3, 78)]:
                    marimba.note(_fit_band(a8[idx], 52, 67), b0 + off, 0.34, mv, jitter_ms=3.2)
                vibe.note(_fit_band(a8[3] + 12, 74, 86), b0 + 0.0, 1.8, 74, jitter_ms=4.0)
                vibe.note(_fit_band(a8[5] + 12, 74, 88), b0 + 2.0, 1.8, 70, jitter_ms=4.0)
                harps.note(_fit_band(a8[2] + 12, 66, 80), b0 + 1.0, 1.3, 76, jitter_ms=4.0)
                if bar == 59:
                    celes.note(_lift_above(a8[5] + 12, 86), b0 + 3.5, 1.5, 76, jitter_ms=3.5)
                else:
                    harps.note(_fit_band(a8[6] + 12, 72, 85), b0 + 3.5, 0.9, 68, jitter_ms=4.0)
                for off, p, cv in [(0.0, 48, 90), (0.75, 52, 78), (1.5, 50, 86), (2.0, 48, 82), (2.75, 52, 80), (3.5, 50, 74)]:
                    conga.note(p, b0 + off, 0.28, cv, exact_pitch=True)

                # Stop cleanly at 3.8 beats on bar 62 so ZERO spill into bar 64 staccato!
                dur_lift = 3.75 if bar == 62 else 3.88
                bas_leg.note(_fit_band(root, 31, 45), b0, dur_lift, 82)
                timp.note(t_hit, b0 + 0.0, 0.85, 84, exact_pitch=True)
                timp.note(t_hit, b0 + 2.5, 0.65, 78, exact_pitch=True)
                vl_str = voice_lead_chord(vl_str, [voic[0], voic[1], voic[2]], lo=51, hi=72)
                cel_leg.note(vl_str[0], b0, dur_lift, 76)
                vla_leg.note(vl_str[1], b0, dur_lift, 72)
                vln2_leg.note(vl_str[2], b0, dur_lift, 74)
                vl_choir_f = voice_lead_chord(vl_choir_f, [voic[4] + 12], lo=74, hi=84)
                choir_f.swell(b0, dur_lift, 58, 84, 64, steps=6)
                choir_f.note(vl_choir_f[0], b0, dur_lift, 76)

        # ----------------------------------------------------------------------
        # MOVEMENT IV: Scars of Time: Across Eras (bars 64..95, Dm, 128 BPM)
        # Heroic clarity: ZERO Leg+Stac same-section overlap! Strict 2-track hocket!
        # ----------------------------------------------------------------------
        elif bar < 96:
            if bar == 95:
                # Bar 95: Clean dramatic transition into Dance of the Eclipse
                timp.note(t_cresc, b0, 3.9, 122, exact_pitch=True)
                drums.note(50, b0, 3.9, 118, exact_pitch=True)
                cymb.note(48, b0, 3.9, 116, exact_pitch=True)
                add_harp_glissando(
                    harps,
                    [52, 54, 55, 57, 59, 60, 63, 64, 66, 67, 69, 71, 72, 75, 76, 79, 83, 88],
                    b0 + 1.2, 2.4, 86,
                )
            else:
                if bar in (64, 80):
                    cymb.note(55, b0, 3.2, 116, exact_pitch=True)
                    drums.note(48, b0, 1.5, 114, exact_pitch=True)

                # Motor rhythm (bas_stac + cel_stac ALWAYS hocketed; bas_leg & cel_leg REST all Mvt IV!)
                bas_stac.note(_fit_band(root, 29, 43), b0 + 0.0, 0.35, 108, jitter_ms=2.8)
                bas_stac.note(_fit_band(root, 29, 43), b0 + 2.0, 0.35, 100, jitter_ms=2.8)

                if bar < 72:
                    # Bars 64-71: Concertmaster Solo Violin + Solo Cello counter-line
                    # Hocket: bas_stac (0,2) | cel_stac (0.5,1.0,2.5,3.0) | marimba b64-67 or vln1_stac b68-71 (1.5,3.5)
                    # Piano tenor accent ONLY on b64-67 beat 0.0 (above bass 50!)
                    for off, idx, av in [(0.5, 1, 86), (1.0, 2, 94), (2.5, 3, 86), (3.0, 1, 92)]:
                        cel_stac.note(_fit_band(a8[idx], 45, 55), b0 + off, 0.28, av, jitter_ms=2.8)
                    if bar < 68:
                        piano.note(_fit_band(voic[1], 51, 58), b0 + 0.0, 0.65, 96, jitter_ms=2.8)
                        piano.note(_fit_band(voic[3], 62, 72), b0 + 2.0, 0.55, 88, jitter_ms=3.0)
                        marimba.note(_fit_band(a8[4] + 12, 69, 81), b0 + 1.5, 0.30, 82, jitter_ms=3.0)
                        marimba.note(_fit_band(a8[5] + 12, 72, 84), b0 + 3.5, 0.30, 78, jitter_ms=3.0)
                        conga.note(48, b0 + 0.5, 0.25, 82, exact_pitch=True)
                        conga.note(52, b0 + 2.5, 0.25, 84, exact_pitch=True)
                    else:
                        # vln1_stac sparkles cleanly while vln1_leg rests (zero Leg+Stac overlap!)
                        vln1_stac.note(_lift_above(voic[4] + 12, 76), b0 + 1.5, 0.24, 92, jitter_ms=2.8)
                        vln1_stac.note(_lift_above(voic[3] + 12, 74), b0 + 3.5, 0.24, 88, jitter_ms=2.8)
                        # vla_stac cleanly in 58..69 (above cel_stac 45..55 -> ZERO unison!)
                        vla_stac.note(_fit_band(voic[3], 60, 69), b0 + 1.0, 0.26, 88, jitter_ms=3.0)
                        vla_stac.note(_fit_band(voic[2], 58, 67), b0 + 3.0, 0.26, 84, jitter_ms=3.0)
                    horns_sus.note(_fit_band(voic[1], 51, 61), b0, 3.6, 82)
                    timp.note(t_hit, b0 + 0.0, 0.65, 102, exact_pitch=True)
                    timp.note(t_hit, b0 + 2.5, 0.45, 90, exact_pitch=True)
                    drums.note(48, b0 + 0.0, 0.6, 98, exact_pitch=True)
                    for off, sv in [(1.0, 88), (2.0, 76), (3.0, 92), (3.5, 78)]:
                        drums.note(49, b0 + off, 0.22, sv, exact_pitch=True)

                elif bar < 80:
                    # Bars 72-79: Heroic B-Theme (Vln1_leg + Horns_hero -12 + WW flourishes)
                    # Hocket: bas_stac (0,2) | cel_stac (0.5,1.5,2.5,3.5) | vla_stac (1.0,3.0)
                    # Piano & Marimba REST! vln2_leg sings warm voice-led inner line (vln2_stac RESTS!)
                    for off, idx, av in [(0.5, 1, 88), (1.5, 2, 94), (2.5, 3, 88), (3.5, 2, 92)]:
                        cel_stac.note(_fit_band(a8[idx], 45, 57), b0 + off, 0.26, av, jitter_ms=2.8)
                    vla_stac.note(_fit_band(voic[2], 55, 66), b0 + 1.0, 0.26, 92, jitter_ms=3.0)
                    vla_stac.note(_fit_band(voic[1], 53, 64), b0 + 3.0, 0.26, 88, jitter_ms=3.0)
                    vl_str = voice_lead_chord(vl_str, [voic[3]], lo=60, hi=72)
                    vln2_leg.note(vl_str[0], b0, 3.75, 86)
                    # Bass budget (<= 3 tracks <= 50): bas_stac(0,2) + tubas(0.0, dur 1.4) + timp(1.5, 2.5)!
                    tubas.note(_fit_band(root, 29, 43), b0 + 0.0, 1.45, 96)
                    timp.note(t_hit, b0 + 1.5, 0.50, 96, exact_pitch=True)
                    timp.note(t_hit, b0 + 2.5, 0.50, 102, exact_pitch=True)
                    drums.note(48, b0 + 0.0, 0.7, 106, exact_pitch=True)
                    drums.note(48, b0 + 2.0, 0.7, 98, exact_pitch=True)
                    for off, sv in [(1.0, 96), (1.5, 76), (3.0, 102), (3.5, 82)]:
                        drums.note(49, b0 + off, 0.22, sv, exact_pitch=True)

                elif bar < 88:
                    # Bars 80-87: Triumphant A' (Vln1_leg soaring + Trumpets heroic -12 + Trombones counter + Choir + High Tremolo)
                    # Hocket: bas_stac (0,2) | cel_stac (0.5,1.5,2.5,3.5, tenor 51..58) | vln2_stac (1.0,3.0, vln2_leg RESTS!)
                    for off, idx, av in [(0.5, 1, 92), (1.5, 2, 98), (2.5, 3, 92), (3.5, 2, 96)]:
                        cel_stac.note(_fit_band(a8[idx], 51, 59), b0 + off, 0.26, av, jitter_ms=2.8)
                    vln2_stac.note(_fit_band(voic[3] + 12, 67, 77), b0 + 1.0, 0.24, 94, jitter_ms=2.8)
                    vln2_stac.note(_fit_band(voic[2] + 12, 65, 75), b0 + 3.0, 0.24, 90, jitter_ms=2.8)
                    # High icy string tremolo crown (88..96) cleanly above melody & soprano choir!
                    str_trem.note(_fit_band(voic[2] + 24, 88, 95), b0, 3.85, 94)
                    vl_choir_m = voice_lead_chord(vl_choir_m, [voic[1]], lo=51, hi=62)
                    vl_choir_f = voice_lead_chord(vl_choir_f, [voic[3] + 12], lo=74, hi=83)
                    choir_m.swell(b0, 3.85, 78, 106, 86, steps=6)
                    choir_f.swell(b0, 3.85, 80, 108, 88, steps=6)
                    choir_m.note(vl_choir_m[0], b0, 3.85, 98)
                    choir_f.note(vl_choir_f[0], b0, 3.85, 102)
                    tubas.note(_fit_band(root, 29, 43), b0 + 0.0, 1.45, 102)
                    timp.note(t_hit, b0 + 1.5, 0.50, 104, exact_pitch=True)
                    timp.note(t_hit, b0 + 3.0, 0.50, 108, exact_pitch=True)
                    drums.note(48, b0 + 0.0, 0.75, 110, exact_pitch=True)
                    drums.note(48, b0 + 2.0, 0.75, 104, exact_pitch=True)
                    for off, sv in [(0.0, 82), (1.0, 104), (1.5, 80), (2.0, 88), (3.0, 108), (3.5, 86)]:
                        drums.note(49, b0 + off, 0.22, sv, exact_pitch=True)

                else:
                    # Bars 88-94: Urgent Bridge into Em (Vln1_leg + Horns_hero -12; vla_leg & vln2_leg enter cleanly while stac rests!)
                    for off, idx, av in [(0.5, 1, 94), (1.5, 2, 100), (2.5, 3, 94), (3.5, 2, 98)]:
                        cel_stac.note(_fit_band(a8[idx], 51, 59), b0 + off, 0.26, av, jitter_ms=2.8)
                    vl_str = voice_lead_chord(vl_str, [voic[1], voic[3]], lo=55, hi=72)
                    vla_leg.note(vl_str[0], b0, 3.75, 92)
                    vln2_leg.note(vl_str[1], b0, 3.75, 94)
                    str_trem.note(_fit_band(voic[2] + 24, 88, 95), b0, 3.75, 98)
                    vl_choir_f = voice_lead_chord(vl_choir_f, [voic[3] + 12], lo=74, hi=83)
                    choir_f.swell(b0, 3.75, 84, 112, 92, steps=6)
                    choir_f.note(vl_choir_f[0], b0, 3.75, 104)
                    trombones.note(_fit_band(voic[1], 51, 58), b0 + 0.0, 0.85, 102)
                    trombones.note(_fit_band(voic[2], 52, 60), b0 + 2.0, 0.85, 100)
                    tubas.note(_fit_band(root, 29, 43), b0 + 0.0, 1.45, 104)
                    timp.note(t_hit, b0 + 1.5, 0.50, 106, exact_pitch=True)
                    timp.note(t_hit, b0 + 3.0, 0.50, 110, exact_pitch=True)
                    drums.note(48, b0 + 0.0, 0.75, 112, exact_pitch=True)
                    drums.note(48, b0 + 2.0, 0.75, 106, exact_pitch=True)
                    for off, sv in [(1.0, 106), (1.5, 82), (2.0, 90), (3.0, 110), (3.5, 88)]:
                        drums.note(49, b0 + off, 0.22, sv, exact_pitch=True)

        # ----------------------------------------------------------------------
        # MOVEMENT V: Dance of the Eclipse (bars 96..131, Em -> F#m, 144 BPM)
        # Dramatic alternating waves:
        #   96-103 Em Assault -> 104-110 Chamber Storm Duel -> 111 Subito Breath
        #   -> 112-119 F#m Cathedral Eruption -> 120-127 Scars Reprise -> 128-131 Unwind
        # ----------------------------------------------------------------------
        elif bar < 132:
            if bar < 104:
                # Wave 1 (96-103): Fierce Em String/Brass Assault (NO Organ, NO Piano, NO Clarinets, NO Legato Low Strings!)
                if bar == 96:
                    cymb.note(55, b0, 3.6, 122, exact_pitch=True)
                    cymb.note(57, b0 + 0.02, 4.8, 116, exact_pitch=True)
                    drums.note(48, b0, 1.8, 122, exact_pitch=True)

                # Hocket: bas_stac (0,2) | cel_stac (0.5,1.5,2.5,3.5) | vla_stac (1.0) | choir_s (0.0 even bars, 3.0 all bars)
                bas_stac.note(_fit_band(root, 31, 45), b0 + 0.0, 0.30, 116, jitter_ms=2.5)
                bas_stac.note(_fit_band(root, 31, 45), b0 + 2.0, 0.30, 110, jitter_ms=2.5)
                for off, idx, av in [(0.5, 1, 96), (1.5, 2, 108), (2.5, 3, 100), (3.5, 2, 106)]:
                    cel_stac.note(_fit_band(a8[idx], 46, 58), b0 + off, 0.26, av, jitter_ms=2.6)
                vla_stac.note(_fit_band(voic[2], 57, 68), b0 + 1.0, 0.26, 104, jitter_ms=2.8)
                # Staccato Latin Choir shouts cleanly on slot 0 (even bars) & slot 6 (3.0) -> max 2 rhythmic tracks/slot!
                ch_hi = _lift_above(voic[4] + 12, 74)
                if bar % 2 == 0:
                    choir_s.note(ch_hi, b0 + 0.0, 0.40, 112)
                choir_s.note(ch_hi, b0 + 3.0, 0.65, 114)
                # Punchy rhythmic Trombones (evolving rhythm bars 96-99 -> 100-103 for forward drive!)
                if bar < 100:
                    trombones.note(_fit_band(voic[1], 46, 58), b0 + 0.0, 0.65, 112)
                    trombones.note(_fit_band(voic[2], 48, 60), b0 + 1.5, 0.55, 108)
                else:
                    trombones.note(_fit_band(voic[2], 48, 60), b0 + 0.0, 0.70, 114)
                    trombones.note(_fit_band(voic[1], 46, 58), b0 + 2.5, 0.60, 110)
                # Percussion (timp hits 1.5 & 3.0 so bass tracks stay <= 3!)
                timp.note(t_hit, b0 + 1.5, 0.45, 108, exact_pitch=True)
                timp.note(t_hit, b0 + 3.0, 0.45, 114, exact_pitch=True)
                drums.note(48, b0 + 0.0, 0.7, 116, exact_pitch=True)
                drums.note(48, b0 + 2.0, 0.7, 110, exact_pitch=True)
                for off, sv in [(0.0, 90), (1.0, 112), (1.5, 86), (2.0, 96), (3.0, 116), (3.5, 94)]:
                    drums.note(49, b0 + off, 0.22, sv, exact_pitch=True)

            elif bar < 111:
                # Wave 2 (104-110): Dramatic Chamber Storm Duel (Brass/Organ/Choir/Tubas/Perc ALL DROP OUT!)
                # Solo Violin (104-105, 108-109) vs Solo Piano (106-107, 109.5-110)
                # Feather-light hocket: bas_stac (0.0) | vln2_stac (1.0, 3.0) | vln1_stac (1.5, 3.5 ONLY when Piano rests!)
                bas_stac.note(_fit_band(root, 31, 45), b0 + 0.0, 0.35, 92, jitter_ms=2.8)
                vln2_stac.note(_fit_band(voic[2], 58, 70), b0 + 1.0, 0.24, 86, jitter_ms=2.8)
                vln2_stac.note(_fit_band(voic[1], 56, 68), b0 + 3.0, 0.24, 84, jitter_ms=2.8)
                if bar in (104, 105, 108):
                    # Piano LH crisp sparse accent + vln1_stac crisp offbeat sparkle (vln1_leg RESTS!)
                    piano.note(_fit_band(root + 12, 46, 56), b0 + 2.0, 0.55, 88, jitter_ms=3.0)
                    vln1_stac.note(_lift_above(voic[4] + 12, 74), b0 + 1.5, 0.22, 86, jitter_ms=2.8)
                    vln1_stac.note(_lift_above(voic[3] + 12, 74), b0 + 3.5, 0.22, 84, jitter_ms=2.8)
                else:
                    # Piano has RH duel spotlight -> LH plays crisp resonant bass octave on 0.0 & 2.0 ONLY!
                    piano.note(_fit_band(root + 12, 46, 56), b0 + 0.0, 0.55, 94, jitter_ms=2.8)
                    piano.note(_fit_band(root + 12, 46, 56), b0 + 2.0, 0.55, 90, jitter_ms=2.8)
                # Clarinets agile woodwind harmonic cushion (half-note pulses, NOT colliding 8ths!)
                vl_ww = voice_lead_chord(vl_ww, [voic[1]], lo=52, hi=66)
                clarinets.note(vl_ww[0], b0 + 0.0, 1.5, 78)
                clarinets.note(_fit_band(voic[3], 60, 72), b0 + 2.0, 1.5, 76)

            elif bar == 111:
                # CRITICAL DRAMATIC BREATH AT BAR 111: Subito drop -> solo Percussion swell + Brass pickup into F#m!
                bas_stac.note(_fit_band(root, 31, 45), b0 + 0.0, 0.35, 112, jitter_ms=2.0)
                timp.note(t_cresc, b0 + 0.5, 3.45, 124, exact_pitch=True)
                drums.note(50, b0 + 0.5, 3.45, 122, exact_pitch=True)
                cymb.note(48, b0 + 0.5, 3.45, 120, exact_pitch=True)

            elif bar < 128:
                # Waves 3 & 4 (112-127): F# minor Cathedral Eruption & Scars Reprise!
                # Wide open Organ + 80-Voice Choir + Stratified Strings/Brass (Piano & Clarinets STEP BACK!)
                is_reprise = bar >= 120
                if bar in (112, 120):
                    cymb.note(55, b0, 3.8, 124, exact_pitch=True)
                    if bar == 112:
                        cymb.note(60, b0 + 0.02, 5.2, 120, exact_pitch=True)
                    drums.note(48, b0, 2.0, 124, exact_pitch=True)

                # Hocketed staccato strings (zero Leg+Stac overlap; cel_stac in tenor 51..61 so bass stays <= 3!)
                for off, idx, av in [(0.5, 1, 100), (1.5, 2, 112), (2.5, 3, 102), (3.5, 2, 110)]:
                    cel_stac.note(_fit_band(a8[idx], 51, 61), b0 + off, 0.26, av, jitter_ms=2.6)
                vla_stac.note(_fit_band(voic[2], 60, 70), b0 + 1.0, 0.26, 106, jitter_ms=2.8)
                vla_stac.note(_fit_band(voic[1], 58, 68), b0 + 2.0, 0.26, 102, jitter_ms=2.8)

                # Staccato Choir accents cleanly on 0.0 (even bars) & 3.0 -> distinct chord tone from Organ/Choir_f!
                ch_hi = _fit_band(voic[0] + 24, 74, 83)
                if bar % 2 == 0:
                    choir_s.note(ch_hi, b0 + 0.0, 0.42, 116)
                if not is_reprise:
                    choir_s.note(ch_hi, b0 + 3.0, 0.65, 118)

                # Voice-led upper sustained string + high icy tremolo crown (88..95, never clashing with melody!)
                vl_str = voice_lead_chord(vl_str, [voic[3]], lo=63, hi=73)
                vln2_leg.note(vl_str[0], b0, 3.80, 102)
                str_trem.note(_fit_band(voic[2] + 24, 88, 95), b0, 3.80, 100)

                # 80-Voice Opera Choir: voice-led baritone + high soprano (distinct pitches!)
                vl_choir_m = voice_lead_chord(vl_choir_m, [voic[1]], lo=52, hi=63)
                vl_choir_f = voice_lead_chord(vl_choir_f, [voic[3] + 12], lo=74, hi=83)
                choir_m.swell(b0, 3.80, 92, 118, 98, steps=6)
                choir_f.swell(b0, 3.80, 94, 120, 100, steps=6)
                choir_m.note(vl_choir_m[0], b0, 3.80, 110)
                choir_f.note(vl_choir_f[0], b0, 3.80, 114)

                # Cathedral Pipe Organ: WIDE OPEN VOICING (16ft pedal + open fifth/octave crown, ZERO unison with Choir_f/Trem!)
                organ_ped = _fit_band(root, 36, 46)
                organ_hi1 = _fit_band(voic[2] + 12, 74, 85)
                if organ_hi1 == vl_choir_f[0]:
                    organ_hi1 = _fit_band(voic[0] + 24, 74, 85)
                organ.note(organ_ped, b0, 3.80, 110)
                organ.note(organ_hi1, b0, 3.80, 98)

                # Heroic Trombone rhythmic accents (beats 0.0 & 2.0, warm baritone 51..62!)
                trombones.note(_fit_band(voic[1], 51, 60), b0 + 0.0, 0.75, 114)
                trombones.note(_fit_band(voic[2], 52, 62), b0 + 2.0, 0.75, 112)

                # Sub-bass budget (<= 3 tracks <= 50 simultaneously!):
                # organ pedal (0..3.8) + bas_leg (0..3.8) + tubas (0..1.35) | timp hits beats 1.5 & 2.5!
                bas_leg.note(_fit_band(root, 29, 44), b0, 3.80, 112)
                tubas.note(_fit_band(root, 29, 44), b0 + 0.0, 1.35, 110)
                timp.note(t_hit, b0 + 1.5, 0.45, 112, exact_pitch=True)
                timp.note(t_hit, b0 + 2.5, 0.45, 116, exact_pitch=True)
                drums.note(48, b0 + 0.0, 0.75, 118, exact_pitch=True)
                drums.note(48, b0 + 2.0, 0.75, 112, exact_pitch=True)
                for off, sv in [(0.0, 92), (1.0, 114), (1.5, 86), (2.0, 98), (3.0, 118), (3.5, 96)]:
                    drums.note(49, b0 + off, 0.22, sv, exact_pitch=True)

            else:
                # Wave 5 (128-131): Luminous 4-Bar Unwinding Decrescendo into Moonlit Nocturne!
                if bar == 128:
                    # Final blazing release -> Brass, Organ, Perc, Staccato Strings exit cleanly after beat 1.5!
                    cymb.note(55, b0, 3.8, 116, exact_pitch=True)
                    timp.note(t_hit, b0 + 0.0, 1.4, 112, exact_pitch=True)
                    drums.note(48, b0 + 0.0, 1.4, 110, exact_pitch=True)
                    trombones.note(_fit_band(voic[1], 48, 60), b0 + 0.0, 1.6, 102)
                    horns_hero.note(_fit_band(voic[2], 54, 66), b0 + 0.0, 2.2, 100)
                if bar in (128, 129, 130):
                    v_fade = [96, 74, 54][bar - 128]
                    dur_f = 3.1 if bar == 130 else 3.85
                    vl_str = voice_lead_chord(vl_str, [voic[0], voic[1], voic[2]], lo=51, hi=72)
                    bas_leg.note(_fit_band(root, 31, 45), b0, dur_f, v_fade - 4)
                    cel_leg.note(vl_str[0], b0, dur_f, v_fade)
                    vla_leg.note(vl_str[1], b0, dur_f, v_fade - 4)
                    vln2_leg.note(vl_str[2], b0, dur_f, v_fade - 2)
                    vl_choir_f = voice_lead_chord(vl_choir_f, [voic[4] + 12], lo=74, hi=83)
                    choir_f.swell(b0, dur_f, v_fade, max(40, v_fade - 10), max(34, v_fade - 24), steps=6)
                    choir_f.note(vl_choir_f[0], b0, dur_f, v_fade - 4)
                elif bar == 131:
                    # Pure solo descending Harp glissando + 1 full beat of moonlit silence before Nocturne!
                    add_harp_glissando(
                        harps,
                        [83, 81, 79, 76, 74, 71, 69, 67, 64, 62, 59, 55],
                        b0 + 0.3, 2.5, 74,
                    )

        # ----------------------------------------------------------------------
        # MOVEMENT VI: Nocturne: To Far Away Times (bars 132..147, G Major, 80 BPM)
        # Intimate moonlit chamber sanctuary: Piano -> Cello/Flute -> Cor Anglais -> Solo Vln
        # ----------------------------------------------------------------------
        elif bar < 148:
            if bar < 136:
                # Bars 132-135: Pure Solo Concert Grand Piano (sparse human LH 10ths/5ths <60 MIDI ONLY!)
                lh_root = _fit_band(root, 36, 47)
                lh_fifth = _fit_band(voic[2], 45, 55)
                lh_tenth = _fit_band(voic[1], 50, 59)
                piano.note(lh_root, b0, 3.6, 66, jitter_ms=5.5)
                piano.note(lh_fifth, b0 + 1.0, 2.5, 56, jitter_ms=6.0)
                if bar != 135:
                    piano.note(lh_tenth, b0 + 2.0, 1.65, 58, jitter_ms=6.5)

            elif bar < 140:
                # Bars 136-139: Solo Cello + Flute echo; interlocking Piano/Pizz (0.0) & Harp (1.0, 3.0)
                if bar % 2 == 0:
                    piano.note(_fit_band(root, 36, 47), b0 + 0.0, 2.8, 62, jitter_ms=5.5)
                    piano.note(_fit_band(voic[2], 52, 62), b0 + 0.15, 2.6, 54, jitter_ms=6.0)
                else:
                    str_pizz.note(_fit_band(root + 12, 43, 53), b0 + 0.0, 0.5, 64, jitter_ms=4.5)
                harps.note(_fit_band(a8[2], 55, 69), b0 + 1.0, 1.8, 60, jitter_ms=5.0)
                if bar < 139:
                    harps.note(_fit_band(a8[4] + 12, 67, 81), b0 + 3.0, 1.4, 56, jitter_ms=5.0)
                if bar == 138:
                    celes.note(_lift_above(a8[5] + 12, 83), b0 + 2.5, 1.8, 56, jitter_ms=4.5)
                    vibe.note(_lift_above(a8[3] + 12, 74), b0 + 2.0, 1.8, 52, jitter_ms=5.0)

            elif bar < 147:
                # Bars 140-146: Cor Anglais B (140-143) -> Solo Violin A' (144-146) + whisper pp String/Horn Halo
                # Keep Harp ripples airy (>= 74) and rest cel_leg during b140-143 while solo_cel sings tenor!
                harps.note(_lift_above(a8[2] + 12, 74), b0 + 0.0, 1.7, 60, jitter_ms=5.0)
                harps.note(_lift_above(a8[4] + 12, 76), b0 + 2.0, 1.6, 56, jitter_ms=5.0)
                if bar in (142, 143):
                    piano.note(_fit_band(voic[3] + 12, 74, 83), b0 + 3.0, 0.95, 50, jitter_ms=6.0)
                if bar in (142, 146):
                    vibe.note(_lift_above(a8[5] + 12, 79), b0 + 2.5, 1.6, 52, jitter_ms=5.0)
                if bar == 144:
                    celes.note(_lift_above(a8[5] + 24, 86), b0 + 2.5, 1.8, 56, jitter_ms=4.5)

                dur_n = 3.4 if bar == 146 else 3.85
                # Voice-lead ALL active mid pads together so ZERO duplicate unisons occur!
                vl_str = voice_lead_chord(vl_str, [voic[0], voic[1], voic[2]], lo=51, hi=72)
                for st in (vln2_leg, vla_leg):
                    st.swell(b0, dur_n, 40, 66, 48, steps=6)
                bas_leg.note(_fit_band(root, 31, 45), b0, dur_n, 52)
                if bar >= 144:
                    cel_leg.swell(b0, dur_n, 40, 66, 48, steps=6)
                    cel_leg.note(vl_str[0], b0, dur_n, 58)
                else:
                    horns_sus.note(vl_str[0], b0, dur_n - 0.1, 56)
                vla_leg.note(vl_str[1], b0, dur_n, 54)
                vln2_leg.note(vl_str[2], b0, dur_n, 56)

                if bar >= 144:
                    vl_choir_f = voice_lead_chord(vl_choir_f, [voic[4] + 12], lo=74, hi=83)
                    choir_f.swell(b0, dur_n, 38, 64, 46, steps=6)
                    choir_f.note(vl_choir_f[0], b0, dur_n, 58)

            else:
                # Bar 147: Warm golden dawn bloom into Legend of the Mana Tree!
                timp.note(t_cresc, b0 + 0.5, 3.4, 94, exact_pitch=True)
                cymb.note(50, b0 + 0.5, 3.4, 88, exact_pitch=True)
                add_harp_glissando(
                    harps,
                    [50, 52, 54, 57, 59, 62, 64, 66, 69, 71, 74, 76, 78, 81, 83, 86],
                    b0 + 1.2, 2.4, 80,
                )
                # Tender noble French Horn sunrise pickup (A3 -> B3 -> C#4 -> D4)
                for bo, m, db in [(2.5, 57, 0.45), (3.0, 59, 0.45), (3.5, 61, 0.48)]:
                    horns_hero.note(m, b0 + bo, db, 86, jitter_ms=3.5)

        # ----------------------------------------------------------------------
        # MOVEMENT VII: Legend of the Mana Tree (bars 148..171, D Major, 96 BPM)
        # Progressive Terraced Sunrise:
        #   Wave 1 (148-155): Warm Strings + Horns + Harp ONLY
        #   Wave 2 (156-163): Choir + Solo Vln/Flute + Oboe + 1-per-slot Magic Hocket
        #   Wave 3 (164-171): 200-Piece Grand Apotheosis with wide octave stratification
        # ----------------------------------------------------------------------
        elif bar < 172:
            if bar < 156:
                # WAVE 1 (148-155): Golden Sunrise (NO Organ, NO Choir, NO Trumpets, NO Piano/Marimba/Vibe/Celesta!)
                if bar == 148:
                    cymb.note(55, b0, 3.8, 108, exact_pitch=True)
                if bar in (148, 152, 155):
                    timp.note(t_hit, b0 + 0.0, 1.2, 94, exact_pitch=True)
                # Flowing sunlit Harp 8ths (solo rhythmic texture!)
                for s in range(8):
                    harps.note(_fit_band(a8[s] + (12 if s >= 4 else 0), 54, 81), b0 + s * 0.5, 1.35, 82 if s % 2 == 0 else 70, jitter_ms=3.8)
                bas_leg.note(_fit_band(root, 31, 45), b0, 3.88, 92)
                bassoons.note(_fit_band(voic[0], 42, 53), b0, 3.7, 84)
                # Voice-led 3 inner harmonies across vla_leg, vln2_leg, clarinets (cel_leg owns soaring tenor counter-melody!)
                vl_str = voice_lead_chord(vl_str, [voic[1], voic[2], voic[3]], lo=55, hi=73)
                vla_leg.note(vl_str[0], b0, 3.88, 86)
                vln2_leg.note(vl_str[1], b0, 3.88, 88)
                clarinets.note(vl_str[2], b0, 3.7, 82)

            elif bar < 164:
                # WAVE 2 (156-163): Radiant Choir Expansion + Exact 1-Track-Per-8th-Slot Magic Hocket!
                # Slots: Piano (0, 4) | Marimba (1, 5) | Vibe (2, 6) | Celesta (3, 7) -> ZERO pileups!
                if bar == 156:
                    cymb.note(55, b0, 4.0, 114, exact_pitch=True)
                    drums.note(48, b0, 1.8, 110, exact_pitch=True)
                # Voice-led strings/horns/choir together in ONE call -> ZERO duplicate unisons, <= 5 mid tracks!
                # (vla_leg rests cleanly in Wave 2 so horns_sus + choir_m + oboes breathe in the warm midrange!)
                vl_str = voice_lead_chord(vl_str, [voic[0], voic[1], voic[2]], lo=51, hi=68)
                cel_leg.note(vl_str[0], b0, 3.88, 94)
                horns_sus.note(vl_str[1], b0, 3.7, 88)
                choir_m.swell(b0, 3.88, 82, 108, 90, steps=6)
                choir_m.note(vl_str[2], b0, 3.88, 100)
                # vln2_leg & choir_f share distinct high voices (>= 74)
                vl_choir_f = voice_lead_chord(vl_choir_f, [voic[2] + 12, voic[4] + 12], lo=74, hi=84)
                vln2_leg.note(vl_choir_f[0], b0, 3.88, 90)
                choir_f.swell(b0, 3.88, 84, 110, 92, steps=6)
                choir_f.note(vl_choir_f[1], b0, 3.88, 104)

                # Piano majestic resonant half-note chordal punctuation (avoiding vln2_leg/choir_f exact pitches!)
                pno_w2_a = _fit_band(voic[0] + 24, 74, 85)
                if pno_w2_a in vl_choir_f:
                    pno_w2_a = _fit_band(voic[3] + 12, 74, 86)
                pno_w2_b = _fit_band(voic[1] + 24, 74, 86)
                if pno_w2_b in vl_choir_f:
                    pno_w2_b = _fit_band(voic[4] + 12, 74, 86)
                piano.note(_fit_band(voic[0], 51, 54), b0 + 0.0, 1.65, 94, jitter_ms=3.5)
                piano.note(pno_w2_a, b0 + 0.0, 1.55, 92, jitter_ms=4.0)
                piano.note(pno_w2_b, b0 + 2.0, 1.55, 88, jitter_ms=4.0)
                # Warm woody Marimba offbeat pulse (0.5, 2.5 in woody 60..72 register, clear of oboes/vln2!)
                marimba.note(_fit_band(a8[1], 58, 69), b0 + 0.5, 0.35, 68, jitter_ms=3.5)
                marimba.note(_fit_band(a8[3], 60, 71), b0 + 2.5, 0.35, 66, jitter_ms=3.5)
                # Shimmering Vibraphone bells (1.0, 3.0 in shimmering 81..89 crown!)
                vibe.note(_fit_band(a8[5] + 12, 81, 89), b0 + 1.0, 1.35, 74, jitter_ms=4.0)
                vibe.note(_fit_band(a8[6] + 12, 81, 89), b0 + 3.0, 1.25, 70, jitter_ms=4.0)
                # Crystal Celesta star chimes (1.5, 3.5, ultra-high crown 88..98!)
                celes.note(_lift_above(a8[5] + 24, 88), b0 + 1.5, 1.4, 72, jitter_ms=3.8)
                if bar != 163:
                    celes.note(_lift_above(a8[6] + 24, 90), b0 + 3.5, 1.3, 70, jitter_ms=3.8)
                trombones.note(_fit_band(voic[0], 51, 54), b0 + 0.0, 1.6, 94)
                bas_leg.note(_fit_band(root, 31, 45), b0, 3.88, 102)
                tubas.note(_fit_band(root, 31, 45), b0 + 0.0, 1.65, 98)
                timp.note(t_hit, b0 + 2.0, 1.0, 98, exact_pitch=True)
                drums.note(48, b0 + 0.0, 1.2, 102, exact_pitch=True)
                drums.note(49, b0 + 1.0, 0.25, 84, exact_pitch=True)
                drums.note(49, b0 + 3.0, 0.25, 90, exact_pitch=True)

            else:
                # WAVE 3 (164-171): 200-Piece Grand Apotheosis!
                # Wide Octave Stratification:
                #   Sub-bass (<=50, max 3!): organ 16ft pedal + bas_leg + tubas(0.0..1.5) | timp(2.0)
                #   Midrange core (55..73, strictly <= 5!): horns_hero(counter) + vla_leg + vln2_leg + choir_m + trumpets(-12)
                #   Treble crown (>=74!): vln1_leg + picc_fl + choir_f + organ high + str_trem(88..95) + harp + celes
                #   Hocket (1 track/slot!): Piano (0, 4) | Harp (1, 2, 3, 5, 6) | Celesta (7) — Marimba & Vibe REST!
                if bar == 164:
                    cymb.note(55, b0, 4.2, 124, exact_pitch=True)
                    drums.note(48, b0, 2.2, 122, exact_pitch=True)

                # Voice-led mid trio (choir_m, vla_leg, vln2_leg) -> guaranteed distinct pitches!
                vl_str = voice_lead_chord(vl_str, [voic[1], voic[2], voic[3]], lo=55, hi=72)
                choir_m.swell(b0, 3.90, 96, 122, 104, steps=6)
                choir_m.note(vl_str[0], b0, 3.90, 114)
                vla_leg.note(vl_str[1], b0, 3.90, 104)
                vln2_leg.note(vl_str[2], b0, 3.90, 108)

                # Distinct high treble voices (choir_f vs organ vs str_trem) -> zero 3-way unisons!
                vl_choir_f = voice_lead_chord(vl_choir_f, [voic[3] + 12], lo=74, hi=83)
                choir_f.swell(b0, 3.90, 98, 124, 106, steps=6)
                choir_f.note(vl_choir_f[0], b0, 3.90, 118)
                organ_hi = _fit_band(voic[2] + 12, 74, 85)
                if organ_hi == vl_choir_f[0]:
                    organ_hi = _fit_band(voic[0] + 24, 74, 85)
                organ.note(_fit_band(root, 36, 46), b0, 3.90, 110)
                organ.note(organ_hi, b0, 3.90, 98)
                str_trem.note(_fit_band(voic[2] + 24, 88, 95), b0, 3.90, 102)

                # Piano majestic chordal punctuation (0.0 & 2.0 ONLY — tenor 51..54 + distinct bright octave!)
                pno_hi1 = _fit_band(voic[0] + 24, 74, 85)
                if pno_hi1 in (vl_choir_f[0], organ_hi):
                    pno_hi1 = _fit_band(voic[4] + 12, 74, 86)
                piano.note(_fit_band(voic[0], 51, 54), b0 + 0.0, 1.5, 106, jitter_ms=3.0)
                piano.note(pno_hi1, b0 + 0.0, 1.4, 104, jitter_ms=3.5)
                piano.note(_fit_band(voic[1], 51, 54), b0 + 2.0, 1.5, 100, jitter_ms=3.0)
                piano.note(_fit_band(voic[4] + 12, 74, 86), b0 + 2.0, 1.4, 100, jitter_ms=3.5)

                # Harp sweeping sunlit treble arpeggios (slots 1, 2, 3, 5, 6 -> zero overlap with Piano!)
                for off, idx in [(0.5, 2), (1.0, 4), (1.5, 5), (2.5, 4), (3.0, 6)]:
                    hp = _lift_above(a8[idx] + 12, 74)
                    if hp in (vl_choir_f[0], organ_hi):
                        hp += 12 if hp + 12 <= 95 else -12
                    harps.note(hp, b0 + off, 0.85, 90 if off in (1.0, 3.0) else 80, jitter_ms=3.5)
                # Celesta high star bell (slot 7)
                celes.note(_lift_above(a8[5] + 24, 90), b0 + 3.5, 1.4, 82, jitter_ms=3.5)

                # Brass low/tenor support (trombones 51..54 so sub-50 stays <= 3!)
                trombones.note(_fit_band(voic[0], 51, 54), b0 + 0.0, 1.7, 112)
                bas_leg.note(_fit_band(root, 31, 45), b0, 3.90, 116)
                tubas.note(_fit_band(root, 31, 45), b0 + 0.0, 1.55, 112)

                if bar == 171:
                    timp.note(t_cresc, b0, 3.90, 122, exact_pitch=True)
                    cymb.note(48, b0, 3.90, 118, exact_pitch=True)
                    drums.note(50, b0, 3.90, 116, exact_pitch=True)
                else:
                    timp.note(t_hit, b0 + 2.0, 1.2, 110, exact_pitch=True)
                    drums.note(48, b0 + 0.0, 1.3, 112, exact_pitch=True)
                    drums.note(49, b0 + 1.0, 0.25, 96, exact_pitch=True)
                    drums.note(49, b0 + 3.0, 0.25, 102, exact_pitch=True)

        # ----------------------------------------------------------------------
        # MOVEMENT VIII: Epilogue: Seed of the World (bars 172..180, D Major, 60 BPM)
        # Graceful voice-by-voice sunset resolving into <= -60 dBFS silence by 420.000 s
        # ----------------------------------------------------------------------
        else:
            if bar == 172:
                cymb.note(55, b0, 4.5, 116, exact_pitch=True)
                cymb.note(57, b0 + 0.04, 5.2, 110, exact_pitch=True)
                timp.note(38, b0, 3.0, 114, exact_pitch=True)
                drums.note(48, b0, 2.4, 110, exact_pitch=True)

            if bar < 176:
                # Bars 172-175: Orchestral sunset unwinding voice by voice (Piano RESTS so Harp breathes!)
                v_ep = 104 - (bar - 172) * 14
                vl_str = voice_lead_chord(vl_str, [voic[1], voic[2], voic[3]], lo=52, hi=72)
                bas_leg.note(_fit_band(root, 31, 45), b0, 3.90, v_ep - 6)
                cel_leg.note(vl_str[0], b0, 3.90, v_ep - 4)
                if bar < 175:
                    vla_leg.note(vl_str[1], b0, 3.90, v_ep - 8)
                    vln2_leg.note(vl_str[2], b0, 3.90, v_ep - 6)
                if bar == 172:
                    trombones.note(_fit_band(voic[1], 46, 57), b0, 3.2, 94)
                    tubas.note(_fit_band(root, 31, 45), b0, 3.2, 92)
                if bar <= 173:
                    vl_choir_m = voice_lead_chord(vl_choir_m, [voic[1]], lo=52, hi=62)
                    choir_m.note(vl_choir_m[0], b0, 3.8, v_ep - 6)
                vl_choir_f = voice_lead_chord(vl_choir_f, [voic[4] + 12], lo=74, hi=84)
                choir_f.note(vl_choir_f[0], b0, 3.85, v_ep - 6)
                # Harp slow luminous quarter-note sunset ripples (solo rhythmic texture!)
                for beat_i, idx in [(0.0, 0), (1.0, 2), (2.0, 4), (3.0, 5)]:
                    harps.note(_fit_band(a8[idx] + (12 if beat_i >= 2.0 else 0), 54, 83), b0 + beat_i, 1.9, max(54, v_ep - 22), jitter_ms=5.0)

            elif bar < 179:
                # Bars 176-178: Intimate Moonlit Chamber Coda (Solo Flute + Piano + Harp + Celesta)
                v_sun = 76 - (bar - 176) * 8
                # Interlocking: Piano (0.5, 1.5, 2.5 + LH 0.0 on b176,178) | Harp (0.0 b177, 2.0 b176/178) | Celesta (3.5)
                if bar in (176, 178):
                    piano.note(_fit_band(root, 36, 48), b0 + 0.0, 3.6, v_sun - 4, jitter_ms=5.5)
                    harps.note(_fit_band(a8[4] + 12, 66, 81), b0 + 2.0, 1.9, v_sun - 10, jitter_ms=5.5)
                else:
                    harps.note(_fit_band(a8[0], 48, 60), b0 + 0.0, 2.4, v_sun - 8, jitter_ms=5.5)
                for off, idx in [(0.5, 1), (1.5, 2), (2.5, 4)]:
                    piano.note(_fit_band(voic[idx], 54, 72), b0 + off, 1.7, v_sun - 10, jitter_ms=6.0)
                celes.note(_lift_above(a8[5] + 12, 84), b0 + 3.5, 1.8, v_sun - 14, jitter_ms=4.5)
                bas_leg.note(_fit_band(root, 31, 45), b0, 3.85, max(44, v_sun - 16))
                if bar == 176:
                    choir_f.note(78, b0, 3.7, 56)

            elif bar == 179:
                # Bar 179 (412.0..416.0 s): Final Luminous Dmaj9 Resolution (distinct open orchestral chord tones!)
                # All notes release cleanly by beat 2.6..3.8 (414.6..415.8 s) so the 416-420 s
                # concert hall reverb tail decays cleanly below -60 dBFS by 420.000 s!
                for off, p, v in [(0.0, 38, 78), (0.12, 50, 72), (0.24, 57, 68), (0.36, 64, 66), (0.48, 69, 68), (0.65, 74, 70)]:
                    piano.note(p, b0 + off, 2.65 - off, v, jitter_ms=4.0)
                for i, m in enumerate([54, 62, 69, 76, 81, 86]):
                    harps.note(m, b0 + 0.55 + i * 0.24, 1.5, 68 - i * 2, jitter_ms=3.0)
                celes.note(90, b0 + 2.15, 1.4, 64, jitter_ms=3.0)
                celes.note(98, b0 + 2.55, 1.2, 56, jitter_ms=3.0)
                vln1_leg.note(86, b0, 2.55, 62)
                vln2_leg.note(66, b0, 2.55, 56)
                cel_leg.note(50, b0, 2.55, 58)
                bas_leg.note(38, b0, 2.55, 54)
                s_flute.note(78, b0 + 0.35, 2.2, 60)
                choir_f.note(81, b0, 2.55, 56)

    # ==========================================================================
    # EXPRESSIVE SOLOIST, LEAD & CONTRAPUNTAL MELODY PLACEMENT
    # Max 1 primary lead (+ at most 1 octave/harmonized partner OR independent
    # counter-melody). ZERO 3-to-6-way unison stacks! ZERO verbatim loops!
    # ==========================================================================

    # --- Movement I: Dawn Beneath the Mana Tree (bars 0..15) ---
    place_expressive_melody(piano,    0,  MANA_DAWN_A,              base_vel=86, breath_beats=0.08, legato_overlap=0.03)
    place_expressive_melody(solo_cel, 3,  MANA_DAWN_CELLO_DIALOGUE, base_vel=84, breath_beats=0.08, legato_overlap=0.05)
    place_expressive_melody(s_flute,  8,  MANA_DAWN_A_PRIME,        base_vel=92, breath_beats=0.09, legato_overlap=0.04, ornament_prob=0.14)
    place_expressive_melody(solo_cel, 10, MANA_DAWN_CELLO_COUNTER,  base_vel=82, breath_beats=0.08, legato_overlap=0.05)

    # --- Movement II: Wind Scene: 600 AD Ballad (bars 16..39) ---
    place_expressive_melody(solo_cel, 16, WIND_A_CELLO,              base_vel=94, breath_beats=0.08, legato_overlap=0.05, ornament_prob=0.10)
    place_expressive_melody(oboes,    24, WIND_B_OBOE,               base_vel=92, breath_beats=0.08, legato_overlap=0.04, ornament_prob=0.12)
    place_expressive_melody(s_flute,  24, WIND_B_FLUTE_ECHO,         base_vel=84, breath_beats=0.07, legato_overlap=0.03)
    place_expressive_melody(s_flute,  32, WIND_A_PRIME_FLUTE,        base_vel=96, breath_beats=0.09, legato_overlap=0.04, ornament_prob=0.16)
    place_expressive_melody(vln1_leg, 32, WIND_A_PRIME_VLN1_COUNTER, base_vel=86, breath_beats=0.08, legato_overlap=0.05)

    # --- Movement III: Corridors of the Mana Forest (bars 40..63) ---
    place_expressive_melody(piano,      40, CORRIDORS_A_PIANO,      base_vel=98,  breath_beats=0.06, legato_overlap=0.02)
    place_expressive_melody(s_flute,    48, CORRIDORS_B_FLUTE,      base_vel=98,  breath_beats=0.08, legato_overlap=0.04, ornament_prob=0.14)
    place_expressive_melody(eng_horn,   48, CORRIDORS_B_ENG_HORN,   base_vel=92,  breath_beats=0.07, legato_overlap=0.04)
    place_expressive_melody(vln1_leg,   56, CORRIDORS_A_PRIME,      base_vel=104, breath_beats=0.07, legato_overlap=0.04)
    place_expressive_melody(horns_hero, 56, CORRIDORS_A_PRIME,      base_vel=98,  oct_shift=-12, breath_beats=0.07, legato_overlap=0.03)
    place_expressive_melody(picc_fl,    56, CORRIDORS_PICC_DESCANT, base_vel=88,  breath_beats=0.06, legato_overlap=0.02)

    # --- Movement IV: Scars of Time: Across Eras (bars 64..95) ---
    place_expressive_melody(solo_vln,   64, SCARS_A_SOLO_VLN,      base_vel=110, breath_beats=0.06, legato_overlap=0.03, ornament_prob=0.12)
    place_expressive_melody(solo_cel,   64, SCARS_A_SOLO_CEL,      base_vel=100, breath_beats=0.06, legato_overlap=0.04)
    place_expressive_melody(vln1_leg,   72, SCARS_B_HEROIC,        base_vel=112, breath_beats=0.07, legato_overlap=0.04)
    place_expressive_melody(horns_hero, 72, SCARS_B_HEROIC,        base_vel=110, oct_shift=-12, breath_beats=0.07, legato_overlap=0.03)
    place_expressive_melody(oboes,      72, SCARS_B_OBOE_FLOURISH, base_vel=98,  breath_beats=0.05, legato_overlap=0.02)
    place_expressive_melody(picc_fl,    72, SCARS_B_PICC_FLOURISH, base_vel=96,  breath_beats=0.05, legato_overlap=0.02)
    place_expressive_melody(vln1_leg,   80, SCARS_A_PRIME,         base_vel=116, breath_beats=0.06, legato_overlap=0.04)
    place_expressive_melody(trumpets,   80, SCARS_A_PRIME,         base_vel=112, oct_shift=-12, breath_beats=0.06, legato_overlap=0.02)
    place_expressive_melody(trombones,  80, SCARS_A_PRIME_TROMB,   base_vel=106, breath_beats=0.06, legato_overlap=0.02)
    place_expressive_melody(vln1_leg,   88, SCARS_BRIDGE,          base_vel=116, breath_beats=0.06, legato_overlap=0.04)
    place_expressive_melody(horns_hero, 88, SCARS_BRIDGE,          base_vel=114, oct_shift=-12, breath_beats=0.06, legato_overlap=0.03)

    # --- Movement V: Dance of the Eclipse (bars 96..131) ---
    place_expressive_melody(vln1_leg,   96,  ECLIPSE_A,              base_vel=118, breath_beats=0.05, legato_overlap=0.03)
    place_expressive_melody(horns_hero, 96,  ECLIPSE_A,              base_vel=116, oct_shift=-12, breath_beats=0.05, legato_overlap=0.02)
    place_expressive_melody(solo_vln,   104, ECLIPSE_DUEL_VLN,       base_vel=114, breath_beats=0.05, legato_overlap=0.02, ornament_prob=0.14)
    place_expressive_melody(piano,      104, ECLIPSE_DUEL_PNO,       base_vel=112, breath_beats=0.05, legato_overlap=0.02)
    place_expressive_melody(oboes,      104, ECLIPSE_DUEL_OBOE,      base_vel=98,  breath_beats=0.05, legato_overlap=0.02)
    place_expressive_melody(vln1_leg,   112, ECLIPSE_FSHARP_A_PRIME, base_vel=122, breath_beats=0.06, legato_overlap=0.04)
    place_expressive_melody(trumpets,   112, ECLIPSE_FSHARP_A_PRIME, base_vel=118, oct_shift=-12, breath_beats=0.06, legato_overlap=0.02)
    place_expressive_melody(picc_fl,    112, ECLIPSE_FSHARP_PICC,    base_vel=104, breath_beats=0.05, legato_overlap=0.02)
    place_expressive_melody(vln1_leg,   120, ECLIPSE_SCARS_REPRISE,  base_vel=122, breath_beats=0.06, legato_overlap=0.04)
    place_expressive_melody(horns_hero, 120, ECLIPSE_SCARS_REPRISE,  base_vel=120, oct_shift=-12, breath_beats=0.06, legato_overlap=0.03)
    place_expressive_melody(vln1_leg,   128, ECLIPSE_UNWIND,         base_vel=86,  breath_beats=0.09, legato_overlap=0.05)

    # --- Movement VI: Nocturne: To Far Away Times (bars 132..147) ---
    place_expressive_melody(piano,    132, NOCTURNE_A1_PIANO,       base_vel=88, breath_beats=0.09, legato_overlap=0.03)
    place_expressive_melody(solo_cel, 136, NOCTURNE_A2_CELLO,       base_vel=90, breath_beats=0.09, legato_overlap=0.05, ornament_prob=0.10)
    place_expressive_melody(s_flute,  136, NOCTURNE_FLUTE_ECHO,     base_vel=82, breath_beats=0.08, legato_overlap=0.04)
    place_expressive_melody(eng_horn, 140, NOCTURNE_B_COR,          base_vel=92, breath_beats=0.09, legato_overlap=0.05, ornament_prob=0.10)
    place_expressive_melody(solo_cel, 140, NOCTURNE_B_CELLO_COUNTER, base_vel=80, breath_beats=0.08, legato_overlap=0.05)
    place_expressive_melody(solo_vln, 144, NOCTURNE_A_PRIME_VLN,    base_vel=92, breath_beats=0.09, legato_overlap=0.05, ornament_prob=0.12)
    place_expressive_melody(s_flute,  144, NOCTURNE_A_PRIME_FLUTE,  base_vel=80, breath_beats=0.08, legato_overlap=0.04)

    # --- Movement VII: Legend of the Mana Tree (bars 148..171) ---
    place_expressive_melody(vln1_leg,   148, MANA_SUNRISE_W1,       base_vel=110, breath_beats=0.08, legato_overlap=0.05)
    place_expressive_melody(horns_hero, 148, MANA_SUNRISE_W1,       base_vel=106, oct_shift=-12, breath_beats=0.08, legato_overlap=0.03)
    place_expressive_melody(cel_leg,    148, MANA_SUNRISE_W1_CEL,   base_vel=96,  breath_beats=0.08, legato_overlap=0.05)
    place_expressive_melody(solo_vln,   156, MANA_SUNRISE_W2_VLN,   base_vel=114, breath_beats=0.07, legato_overlap=0.05, ornament_prob=0.12)
    place_expressive_melody(s_flute,    156, MANA_SUNRISE_W2_FLUTE, base_vel=104, breath_beats=0.07, legato_overlap=0.04)
    place_expressive_melody(oboes,      156, MANA_SUNRISE_W2_OBOE,  base_vel=98,  breath_beats=0.07, legato_overlap=0.04)
    place_expressive_melody(vln1_leg,   164, MANA_APOTHEOSIS_W3,    base_vel=124, breath_beats=0.07, legato_overlap=0.05)
    place_expressive_melody(trumpets,   164, MANA_APOTHEOSIS_W3,    base_vel=118, oct_shift=-12, breath_beats=0.07, legato_overlap=0.02)
    place_expressive_melody(horns_hero, 164, MANA_APOTHEOSIS_HORNS, base_vel=116, breath_beats=0.07, legato_overlap=0.03)
    place_expressive_melody(picc_fl,    164, MANA_APOTHEOSIS_PICC,  base_vel=104, breath_beats=0.06, legato_overlap=0.03)

    # --- Movement VIII: Epilogue: Seed of the World (bars 172..180) ---
    place_expressive_melody(vln1_leg,   172, EPILOGUE_FAREWELL,   base_vel=100, breath_beats=0.09, legato_overlap=0.05)
    place_expressive_melody(horns_hero, 172, EPILOGUE_FAREWELL,   base_vel=96,  oct_shift=-12, breath_beats=0.09, legato_overlap=0.04)
    place_expressive_melody(eng_horn,   174, EPILOGUE_ENG_HORN,   base_vel=86,  breath_beats=0.08, legato_overlap=0.05)
    place_expressive_melody(s_flute,    176, EPILOGUE_FLUTE_CODA, base_vel=82,  breath_beats=0.10, legato_overlap=0.04, ornament_prob=0.12)

    # --- Heroic Brass Fanfare Pickups into Major Structural Arrivals ---
    for pbar, base_m, fvel in [(63, 69, 118), (79, 69, 116), (95, 71, 120), (111, 73, 124), (163, 69, 120)]:
        add_brass_fanfare_pickup(trumpets, horns_hero, pbar, base_m, vel=fvel)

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
