# Angelic Concerto — Autonomous Orchestration Rules

When composing, rendering, mixing, or mastering symphonic works with **Angelic Concerto**:

1. **Real Studio Samples Only:** Prefer real multi-articulation orchestral SFZ recordings (Sonatina Symphonic Orchestra: separate Legato, Staccato, Tremolo, Pizzicato, Soloists, 4-layer Grand Piano, 5-rank Cathedral Pipe Organ, Male/Female Opera Choirs, and Timpani rolls/crescendos) over synthetic GM patches.
2. **Acoustic Realism First:** Apply multi-desk divisi layering (`desks=2..3`), organic phrase rubato (`ConductorMap`), continuous `CC1/CC11` dynamic swells, and 5-tier physical concert hall depth staging (`stage_spotlight`, `front_strings`, `mid_winds_keys`, `rear_brass_perc`, `cathedral_loft`).
3. **Never Leave Melodic Holes:** When muting or removing a solo stem (such as removing a guitar or woodwind lead), always audit every phrase boundary and reassign exposed melodies to complementary soloists (Concert Grand Piano, Solo Flute, Concertmaster Violin, Principal Solo Cello, or Cor Anglais).
4. **True-Peak-Safe Symphonic Mastering:** Keep integrated loudness around `-13.0` to `-11.5 LUFS`, sample peak `<= -1.5 dBFS`, true peak `<= -1.0 dBTP` (lookahead limiter + ceiling maximizer), `0` clipped samples, and a clean silent tail (`<= -60 dBFS`).
5. **macOS SoundCraft Launching:** Always open `.scraft` sessions via `open -n -a /Applications/Artcraft/SoundCraft.app --args <path>` (never plain `open -a` without `--args`).
6. **Safe Declarative AI Maestro Loop:** When composing autonomously via the `angelic-maestro` agent or `angelic-concerto agent`, validate every JSON Symphonic Blueprint with `validator.validate_blueprint`, compile deterministically via `blueprint_compiler.py` (never `exec()`), and re-bounce QC Pass 2+ with `clear_cached_audio_files=True` whenever `evaluate_qc_gates` recommends bus headroom adjustments.
