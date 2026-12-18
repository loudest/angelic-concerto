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

Any intermediate integer `N` in `[16, 200]` is smoothly Hamilton-apportioned so section counts sum strictly to `N` (note that `x-large=200` budgets `36` musicians to `choir_organ` to preserve exact `N=200` roster totals, whereas flagship preset display labels describe an 80-voice double opera chorus), while multi-desk divisi counts (`1..3`), stage panning spread, unison detune cents, timing jitter, and hall wetness scale proportionally:

- **`16` (min):** Minimum Chamber Symphony (`1` desk, tight chamber seating & acoustics).
- **`small` (`35`):** Modern Chamber / Classical Symphony (`1` desk, intimate stage spread, no cathedral organ/choir).
- **`medium` (`65`):** Film / Studio Scoring Symphony (`2` desks, balanced studio orchestral seating).
- **`large` (`100`):** Full Modern Concert Philharmonic (`2` desks, full concert hall philharmonic width).
- **`x-large` (`200`):** Monumental Grand Symphony + Choir (`2-3` desks, full Suntory / Abbey Road 200-piece scale).

### CLI Examples (`--symphony-size`)
```bash
angelic-concerto agent "5-minute winter starlight symphony" --provider local --symphony-size large --out-dir output/winter_100
angelic-concerto compose --preset chronicles_of_the_mana_tree --out output/chronicles_medium.json --symphony-size medium
angelic-concerto run --preset aeterna_fantasia_ff200 --out-dir output/aeterna_75 --symphony-size 75
```

## Symphonic Seating & Bus Topology (200-Piece `x-large` Reference)

| Bus (Internal ID) | Tracks | Seating Tier | Panning Arc |
| :--- | :--- | :--- | :--- |
| **Concert Grand Piano Bus** (`Solo Piano Bus`) | 5-Velocity-Layer Concert Grand Piano | `stage_spotlight` | `-0.08` (front left-center) |
| **Mana Magic Ensemble Bus** (`Mana Magic Bus`) | Dual Harps, 183-sample Marimba, Vibraphone, Celesta, Hand Congas | `mid_winds_keys` | `-0.58` to `+0.58` |
| **High Strings Bus** (`High Strings Bus`) | 32 Violins I (Leg/Stac), 28 Violins II (Leg/Stac), Tremolo, Concertmaster Violin | `front_strings` | `-0.62` to `-0.18` |
| **Low Strings Bus** (`Low Strings Bus`) | 24 Violas (Leg/Stac), 20 Cellos (Leg/Stac), 16 Contrabasses (Leg/Stac), Pizzicato, Principal Solo Cello | `front_strings` | `-0.14` to `+0.68` |
| **Woodwinds Bus** (`Woodwinds Bus`) | Solo Flute, Piccolo & 4 Flutes, Cor Anglais, 4 Oboes, 4 Clarinets, Bassoons & Contrabassoon | `mid_winds_keys` | `-0.32` to `+0.30` |
| **Grand Brass Bus** (`Grand Brass Bus`) | 8 Heroic Horns, 8 Sustain Horns, 6 Trumpets, 6 Tenor/Bass Trombones, 2 Tubas | `rear_brass_perc` | `-0.46` to `+0.64` |
| **Organ & 80-Voice Choir Bus** (`Organ Choir Bus`) | 5-Rank Cathedral Pipe Organ, 40 Male Choir, 40 Female Choir, 80 Staccato Choir | `cathedral_loft` | `-0.26` to `+0.28` |
| **Percussion Bus** (`Percussion Bus`) | Concert Timpani & Rolls, Gran Cassa & Military Snare, Piatti Cymbals & Tam-Tam Gong | `rear_brass_perc` | `-0.30` to `+0.34` |

## Key Engineering Rules Learned in Production
- **Separate Articulations Beat Keyswitching Loops:** Rendering Legato, Staccato, Tremolo, and Pizzicato onto independent mixer channels allows bespoke EQ, hall sends, and bus compression per articulation.
- **Keep Organ & Sub-Brass Carved:** A 5-rank pipe organ easily dominates `180-350 Hz`. High-pass at `38 Hz`, notch `260 Hz` by `-3.4 dB`, and sit the organ fader around `-4.2 dB` so it supports rather than masks strings and piano.
- **Avoid Inter-Sample True-Peak Overshoot:** Always place a lookahead limiter (`compressor` with `limiter: 1.0`, `lookahead: 4.0 ms`, `threshold: -3.0 dB`) immediately before SoundCraft's sample-peak `maximizer` (`threshold: -1.8 dB`, `ceiling: -1.6 dB`).
- **Maintain `6-8 dB` Dynamic Range Across Movements:** Pull back to intimate solo piano, cello, flute, harp, and English horn passages (`-18.5` to `-22 dBFS`) between full-tutti climaxes (`-13 dBFS`) so the 200-person orchestra feels monumental.

---

## Related Guides
- [Architecture Deep-Dive](ARCHITECTURE.md)
- [Reproducible Flagship Masterpieces](FLAGSHIP_MASTERPIECES.md)
- [Back to README](../README.md)
