---
name: jrpg-symphonic-composer
description: >-
  Compositional craft skill for writing expressive Chrono Trigger, Secret of Mana,
  and Final Fantasy concert grand symphonies. Use when designing multi-movement arcs,
  modal progressions, melodies, tempo/rubato maps, and orchestral instrumentation.
---

# JRPG & Concert Grand Symphonic Composer

Guides the musical architecture of realistic symphonic suites in the tradition of Yasunori Mitsuda (*Chrono Trigger / Chrono Cross*), Hiroki Kikuta (*Secret of Mana*), and Nobuo Uematsu (*Final Fantasy*).

## Core Musical Principles

1. **Exact Multi-Tempo Conductor Maps (`ConductorMap`)**:
   - Real concert orchestras breathe across movements instead of locking to a robotic single BPM.
   - Choose integer BPMs whose bar totals sum to an exact target duration (e.g., `16@80 + 24@96 + 24@120 + 32@128 + 36@144 + 16@80 + 24@96 + 9@60 = 420.000 s` exact).
   - Apply gentle phrase rubato (`14–26 ms`) on lyrical/pastoral movements and tight rhythmic focus (`4–6 ms`) on staccato battle climaxes.
2. **Signature Modal Harmony**:
   - **Chrono Trigger / Mana Tree:** Luminous Dorian (`i -> IV_dor -> bVI -> bVII -> i`), nostalgic `add9` / `maj7` voicings, playful syncopated Marimba/Vibraphone/Harp/Pizzicato counter-grooves, and warm pastoral Solo Flute / Oboe / Piano / Solo Cello handoffs.
   - **Final Fantasy Grand Epic:** Cascading `add9` Crystal Prelude harp/celesta openings, ominous Phrygian `bII` & tritone brass stabs, staccato Latin opera choir shouts, heart-wrenching solo cello/violin interludes, and double key lifts (`Dm -> Em -> F#m -> D Major`).
3. **True Articulation Splitting (Never Use One Patch for Everything)**:
   - Pair **Legato/Sustain** strings (`1st/2nd Violins, Violas, Celli, Basses Sustain`) for soaring themes with **2× Round-Robin Staccato** strings for crisp rhythmic bow-bite ostinatos, plus **Pizzicato** and **Tremolo** on dedicated stems.
   - Respect exact SSO playable ranges (`OrchTrack.fit_pitch()` / `key_range`): Violins `55..96`, Violas `48..84`, Cellos `36..73`, Contrabasses `24..60`, Horns `40..77`, Trumpets `52..88`, Male Choir `43..66`, Female Choir `67..84`, Timpani Hits `36..48` / Rolls `60..72` / Crescendo Rolls `84..96`.
4. **Dynamic Contrast & Melodic Continuity**:
   - Always program explicit `CC1/CC11` swells (`track.swell(...)`) so notes bloom acoustically rather than playing as static blocks.
   - Include at least one intimate `6–8 dB` drop (e.g., solo Concert Grand Piano, Solo Cello, Cor Anglais, Harp) before the final key-lift apotheosis so the 200-person tutti climax hits with maximum emotional impact.
   - Audit every 8-bar phrase when revising instrumentation to guarantee no melody drops out unexpectedly.
5. **Score Validation & Collision Audits (`composer.py` / `validator.py`)**:
   - Use strict plain `.wav` stem filenames (`safe_stem_filename`, no directory separators or leading `-`), finite positive BPMs (`ConductorMap`), and valid desk counts (`1..16`).
   - Run `validate_score_payload()` and `audit_score_collisions()` to verify register separation, zero legato/staccato same-section overlaps, and low verbatim phrase repetition.

## Reference Blueprint

See [chronicles_of_the_mana_tree.py](../../presets/chronicles_of_the_mana_tree.py) for a complete 7:00.000, 8-movement, 38-stem Concert Grand Piano + 200-person orchestra reference score (listen: https://soundcloud.com/wonaldo/chronicles-of-the-mana-tree).
