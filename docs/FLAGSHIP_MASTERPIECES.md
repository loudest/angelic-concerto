# Reproducible Flagship Masterpieces

Angelic Concerto ships two complete, reproducible 200-piece orchestral reference suites under [`presets/`](../presets/). Both run end-to-end from real studio-sampled Sonatina Symphonic Orchestra (SSO) recordings through native Rust/Go/C++20 DSP, 5-tier concert hall acoustics, headless ArtCraft SoundCraft mastering, and automated QC verification.

---

## 1. *Chronicles of the Mana Tree: Echoes Across Time* (`7:00.000`)

- **Watch Live-Score + SoundCraft Video (YouTube):** [https://www.youtube.com/watch?v=Ekl1jKp4d5w](https://www.youtube.com/watch?v=Ekl1jKp4d5w)
- **Listen on SoundCloud:** [https://soundcloud.com/wonaldo/chronicles-of-the-mana-tree](https://soundcloud.com/wonaldo/chronicles-of-the-mana-tree)

[![Watch Chronicles of the Mana Tree Live-Score + SoundCraft Export on YouTube](https://img.youtube.com/vi/Ekl1jKp4d5w/hqdefault.jpg)](https://www.youtube.com/watch?v=Ekl1jKp4d5w)

Reproducible from [`presets/chronicles_of_the_mana_tree.py`](../presets/chronicles_of_the_mana_tree.py), an 8-movement, 7-minute *Chrono Trigger x Secret of Mana* symphonic suite (`38` real audio stems routed to a `49`-track SoundCraft console):

| Movement | Time | Tempo & Key | Current v2 RMS | Orchestration Highlight |
| :--- | :--- | :--- | ---: | :--- |
| **I. Dawn Beneath the Mana Tree** | `0:00.0-0:48.0` | `80 BPM` · D Dorian/Dm | `-18.74 dBFS` | Concert Grand Piano, Solo Flute, Principal Solo Cello, Harp & whispering Strings |
| **II. Wind Scene: 600 AD Ballad** | `0:48.0-1:48.0` | `96 BPM` · A Minor | `-18.92 dBFS` | Piano & Solo Cello handing off to Solo Flute, Oboe, Pizzicato, Marimba & Congas |
| **III. Corridors of the Mana Forest** | `1:48.0-2:36.0` | `120 BPM` · E Dorian/Em | `-17.36 dBFS` | Interlocking 183-sample Marimba, Vibraphone, Celesta, Harp, Piano & Angelic Choir |
| **IV. Scars of Time: Across Eras** | `2:36.0-3:36.0` | `128 BPM` · D Minor | `-15.87 dBFS` | 200-person heroic surge: Concertmaster Violin, Piano, Staccato Strings & Grand Brass |
| **V. Dance of the Eclipse** | `3:36.0-4:36.0` | `144 BPM` · **Em -> F#m** | `-15.78 dBFS` | Full symphonic storm + 5-Rank Cathedral Pipe Organ + 80-Voice Choir across key lift |
| **VI. Nocturne: To Far Away Times** | `4:36.0-5:24.0` | `80 BPM` · G Major | `-19.64 dBFS` | Intimate moonlight Concert Grand Piano, Solo Cello, Solo Flute & Cor Anglais duet |
| **VII. Legend of the Mana Tree** | `5:24.0-6:24.0` | `96 BPM` · **D Major** | **`-14.61 dBFS`** | Radiant D Major sunrise apotheosis uniting all 200 musicians, Piano & Mana Ensemble |
| **VIII. Epilogue: Seed of the World** | `6:24.0-7:00.0` | `60 BPM` · D Major | `-19.69 dBFS` | Gradual sunset taper to Piano, Harp, Celesta & Flute dissolving to `-138.47 dBFS` |

**Verified Current v2 Master Specs:** `420.000 s` (`20,160,000` samples @ `48 kHz / 24-bit`) · `-13.38 LUFS` · Sample Peak `-1.60 dBFS` · True Peak `-1.31 dBTP` · Crest Factor `15.38 dB` · Stereo Correlation `+0.22..+0.47` · `0` clips · `session.audio_health: healthy=true`. *(The published v1 SoundCloud reference master measured `-12.30 LUFS`, `-1.63 dBTP`, Crest `13.97 dB` prior to the v2 voice-leading and stage-IR calibration upgrade.)*

### Reproduce Locally
```bash
angelic-concerto run \
  --preset chronicles_of_the_mana_tree \
  --out-dir output/chronicles \
  --open
```

---

## 2. *Aeterna Fantasia: 200-Piece Final Fantasy Symphony* (`4:00.000`)

Reproducible from [`presets/aeterna_fantasia_ff200.py`](../presets/aeterna_fantasia_ff200.py), a 7-segment (6-movement), 4-minute Nobuo Uematsu-inspired 200-piece orchestral epic (`36` real audio stems routed to a `46`-track SoundCraft console):

- **I. Prelude of the Crystal** (`0:00.0-0:24.0`, `80 BPM`, Cm): Cascading harp, celesta, and piano opening.
- **II. Omen: Requiem of the Star** (`0:24.0-0:48.0`, `80 BPM`, Cm Phrygian/tritone): Low brass, ominous strings, and timpani swells.
- **III. Wings of the Apocalypse** (`0:48.0-1:36.0`, `140 BPM`, Dm): Driving staccato strings, brass fanfares, and battle percussion.
- **IV. Promise of the Lifestream** (`1:36.0-2:06.0`, `80 BPM`, F Major): Intimate solo nocturne providing dynamic contrast before the finale.
- **V. Apotheosis: Fallen God** (`2:06.0-3:06.0`, `144 BPM`, Em -> F#m): Key-lift storm featuring the 5-rank Cathedral Pipe Organ and 80-voice Opera Choir.
- **VIa. Crystal Fanfare: Main Hymn** (`3:06.0-3:36.0`, `96 BPM`, D Major): Triumphant sunrise brass and choir hymn.
- **VIb. Eternal Dawn: Grand Coda** (`3:36.0-4:00.0`, `60 BPM`, D Major): Broadened concert-hall resolution fading to `-120.41 dBFS`.

**Verified Current Master Specs:** `240.000 s` (`11,520,000` samples @ `48 kHz / 24-bit`) · `-11.13 LUFS` · Sample Peak `-1.60 dBFS` · True Peak `-1.09 dBTP` · Crest Factor `12.78 dB` · Stereo Correlation `+0.30..+0.41` · `0` clips · `session.audio_health: healthy=true`.

### Reproduce Locally
```bash
angelic-concerto run \
  --preset aeterna_fantasia_ff200 \
  --out-dir output/aeterna_fantasia \
  --open
```

---

## Related Guides
- [Sheet Music & Live-Score Video Export](SHEET_MUSIC_AND_VIDEO.md)
- [N-Size Symphonic Orchestration Guide](ORCHESTRATION_GUIDE.md)
- [Back to README](../README.md)
