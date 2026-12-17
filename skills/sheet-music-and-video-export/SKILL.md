---
name: sheet-music-and-video-export
description: Export compiled Angelic Concerto symphonies as engraved orchestral sheet music (MusicXML 4.0, MXL, vector PDF, multi-track MIDI) and synchronized Live-Score + ArtCraft SoundCraft MP4 videos (portrait 9:16 Reels and landscape flagship ultrawide/16:9 full-song videos with target file-size compression).
---

# Sheet Music & Live-Score Video Export Skill

Use this skill whenever the user wants to publish, print, share, or visually showcase a symphony created with **Angelic Concerto**:
1. **Engraved Sheet Music (`sheet_music.py` / `angelic-concerto sheet`)**: Editable orchestral and solo piano notation in MusicXML 4.0, compressed `.mxl`, printable vector `.pdf`, and Standard MIDI Format 1 (`.mid`).
2. **Synchronized Live-Score + SoundCraft Video (`video_export.py` / `angelic-concerto video`)**: Portrait (`1080x1920`, 9:16) Instagram/TikTok/Shorts Reels and landscape (`2868x1320` flagship iPhone ultrawide or `1920x1080` 16:9) full-song Facebook/YouTube videos showing real-time glowing sheet music notes synchronized directly above the ArtCraft SoundCraft multitrack waveforms, 48-band FFT spectrum, and bus console.

---

## 1. Exporting Orchestral & Piano Sheet Music

### CLI Usage
```bash
# Full 29-part orchestral MusicXML/MXL, landscape condensed PDF, and multi-track MIDI
angelic-concerto sheet \
  --score output/score.json \
  --out-dir output/sheet_music \
  --formats musicxml mxl pdf mid \
  --layout full \
  --pdf-layout condensed \
  --preview-png

# Playable Solo Piano reduction (Grand Staff MusicXML + printable letter PDF)
angelic-concerto sheet \
  --score output/score.json \
  --out-dir output/sheet_music \
  --formats musicxml pdf \
  --layout piano \
  --pdf-layout piano \
  --preview-png
```

Pass `--sheet-music` to `angelic-concerto run` or `angelic-concerto agent` to generate sheet music automatically alongside the audio master.

### Engraving Guarantees & Layouts
- **`full`**: Consolidates multi-articulation stems (Legato, Staccato, Tremolo, Pizzicato) onto canonical symphonic parts in orchestral score order (Woodwinds, Brass, Percussion, Mallets & Harp, Piano & Organ, Choir, Strings) with `<staccato/>`, `<strong-accent/>`, `<tremolo>`, Alto/Bass/Treble/Percussion clefs, and Grand Staves (`<staves>2</staves>`).
- **`condensed`**: Readable landscape concert score grouping orchestral families into clean grand/single staves for study and conducting.
- **`piano`**: Playable 2-staff Concert Grand Piano reduction quantized to an eighth-note grid with balanced right/left hand split around middle C (`MIDI 60`).
- **Measure Integrity**: Every voice in every measure sums strictly to `48` divisions (`DIVISIONS = 12` per quarter note) with proper barline ties, metric rests, key signatures, and tempo marks. Opens cleanly in MuseScore, Dorico, Sibelius, Finale, Logic Pro, and Flat.io.

---

## 2. Exporting Synchronized Live-Score + SoundCraft Videos

### Portrait Instagram / TikTok / Shorts Reel (`1080 x 1920`, 9:16, 60 fps)
Choose an emotional highlight window (for example, `45` seconds starting at `5:00` / `300s` capturing a quiet Nocturne transition into a full-orchestra sunrise):
```bash
angelic-concerto video \
  --score output/score.json \
  --stems output/stems \
  --wav output/master_48k24b.wav \
  --out output/live_score_reel_5m00_45s.mp4 \
  --mode portrait \
  --start 300 \
  --duration 45 \
  --fps 60 \
  --preview-png output/reel_preview.png
```

### Full-Song Landscape Facebook / YouTube Video (`2868 x 1320`, 30 fps, `< 200 MB`)
`2868 x 1320` (`19.55:9`) matches Apple's 6.9-inch flagship iPhone Pro Max / Ultra ultrawide landscape display. Pass `--width 1920 --height 1080` for standard 16:9, and `--max-size-mb 200` to automatically run 2-pass `libx264` VBR compression when needed for platform upload caps:
```bash
angelic-concerto video \
  --score output/score.json \
  --stems output/stems \
  --wav output/master_48k24b.wav \
  --out output/full_symphony_landscape_under200mb.mp4 \
  --mode landscape \
  --fps 30 \
  --max-size-mb 200 \
  --preview-png output/landscape_preview.png
```

---

## 3. Programmatic Python API

```python
from angelic_concerto import export_sheet_music, export_score_video, compress_video_to_limit

# 1. Export sheet music bundle
sheet_info = export_sheet_music(
    "output/score.json",
    out_dir="output/sheet_music",
    formats=("musicxml", "mxl", "pdf", "mid"),
    layout="full",
    pdf_layout="condensed",
)

# 2. Export 45-second portrait Live-Score Reel
reel_info = export_score_video(
    score_json_path="output/score.json",
    stem_dir="output/stems",
    master_wav_path="output/master_48k24b.wav",
    out_mp4="output/reel_45s.mp4",
    mode="portrait",
    start_sec=300.0,
    duration_sec=45.0,
    fps=60,
)

# 3. Compress an existing MP4 cleanly under a 200 MB upload limit
comp_info = compress_video_to_limit("output/full_7min.mp4", "output/full_7min_under200mb.mp4", max_size_mb=200.0)
```

---

## 4. Verification Checklist Before Delivery

1. **Sheet Music Audit:** Verify `unbalanced == 0` across all MusicXML part-measures, confirm `.mxl` contains `META-INF/container.xml`, and visually inspect `*_page1.png` for unclipped instrument labels, clean Unicode accidentals, and readable spacing.
2. **Video Audit:** Run `ffprobe` on the output MP4 to verify exact `width x height`, `fps`, `duration`, `h264` (`yuv420p`), `aac` (`48000 Hz`, stereo), `+faststart` moov placement, and file size below any requested `--max-size-mb` ceiling. Visually inspect `--preview-png` to confirm clean playhead alignment between the 3-staff glowing notes and the SoundCraft waveforms.
