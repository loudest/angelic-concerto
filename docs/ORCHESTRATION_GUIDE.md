# N-Size Symphonic Orchestration & Acoustic Guide (16 to 200 Musicians)

## Configurable Symphony Sizes (`--symphony-size`)

Angelic Concerto supports any orchestra size `N` from **`16` (minimum 4-family Chamber Symphony)** up to **`200` (maximum Monumental Grand Symphony + Double Choir)**:

| Preset | Musicians (`N`) | Strings | Winds | Brass | Percussion | Keys/Harp | Choir/Organ |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| *(min)* | `16` | `7` (`2/2/1/1/1`) | `4` | `3` | `1` | `1` | `0` |
| `small` | `35` | `21` (`6/5/4/4/2`) | `6` | `5` | `1` | `2` | `0` |
| `medium` | `65` | `38` (`12/10/6/6/4`) | `8` | `10` | `3` | `3` | `3` |
| `large` | `100` | `60` (`16/14/12/10/8`) | `12` | `15` | `5` | `4` | `4` |
| `x-large` | `200` | `120` (`32/28/24/20/16`) | `12` | `22` | `6` | `4` | `36` |

Any intermediate integer `N` in `[16, 200]` is smoothly Hamilton-apportioned so section counts sum strictly to `N`, while multi-desk divisi counts (`1..3`), stage panning spread, unison detune cents, timing jitter, and hall wetness scale proportionally.

## Symphonic Seating & Bus Topology (200-Piece `x-large` Reference)

| Bus | Tracks | Seating Tier | Panning Arc |
| :--- | :--- | :--- | :--- |
| **Concert Grand Piano Bus** | 4-Layer Splendid Concert Grand | `stage_spotlight` | `-0.12` (front left-center) |
| **Mana Magic Bus** | Dual Harps, 183-sample Marimba, Vibraphone, Celesta, Hand Congas | `mid_winds_keys` | `-0.50` to `+0.46` |
| **High Strings Bus** | 32 Violins I (Leg/Stac), 28 Violins II (Leg/Stac), Pizzicato, Tremolo, Concertmaster Violin, Solo Cello | `front_strings` | `-0.64` to `+0.34` |
| **Low Strings Bus** | 24 Violas (Leg/Stac), 20 Cellos (Leg/Stac), 16 Contrabasses (Leg/Stac) | `front_strings` | `+0.04` to `+0.68` |
| **Woodwinds Bus** | Solo Flute, Piccolo & 4 Flutes, Cor Anglais, 4 Oboes, 4 Clarinets, Bassoons & Contrabassoon | `mid_winds_keys` | `-0.30` to `+0.28` |
| **Grand Brass Bus** | 8 Heroic Horns, 8 Sustain Horns, 6 Trumpets, 6 Tenor/Bass Trombones, 2 Tubas | `rear_brass_perc` | `-0.38` to `+0.66` |
| **Organ & Choir Bus** | 5-Rank Cathedral Pipe Organ, 40 Male Choir, 40 Female Choir, 80 Staccato Choir | `cathedral_loft` | `-0.24` to `+0.24` |
| **Percussion Bus** | Concert Timpani & Rolls, Gran Cassa & Military Snare, Piatti Cymbals & Tam-Tam Gong | `rear_brass_perc` | `-0.28` to `+0.36` |

## Key Engineering Rules Learned in Production
- **Separate Articulations Beat Keyswitching Loops:** Rendering Legato, Staccato, Tremolo, and Pizzicato onto independent mixer channels allows bespoke EQ, hall sends, and bus compression per articulation.
- **Keep Organ & Sub-Brass Carved:** A 5-rank pipe organ easily dominates `180–350 Hz`. High-pass at `36 Hz`, notch `240 Hz` by `-3.2 dB`, and sit the organ fader around `-4.4 dB` so it supports rather than masks strings and piano.
- **Avoid Inter-Sample True-Peak Overshoot:** Always place a lookahead limiter (`compressor` with `limiter: 1.0`, `lookahead: 4.0 ms`, `threshold: -3.5 dB`) immediately before SoundCraft's sample-peak `maximizer` (`ceiling: -1.7 dB`).
- **Maintain `6–8 dB` Dynamic Range Across Movements:** Pull back to intimate solo piano, cello, flute, harp, and English horn passages (`-18.5` to `-22 dBFS`) between full-tutti climaxes (`-13 dBFS`) so the 200-person orchestra feels monumental.
