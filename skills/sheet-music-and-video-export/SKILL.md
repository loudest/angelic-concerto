---
name: sheet-music-and-video-export
description: Export compiled Angelic Concerto symphonies as engraved orchestral sheet music (MusicXML 4.0, MXL, vector PDF with custom print/tablet page dimensions, multi-track MIDI) and synchronized Live-Score + ArtCraft SoundCraft MP4 videos (portrait 9:16 Reels, landscape flagship ultrawide/16:9, or any custom WxH pixel dimensions with aspect-safe fit modes and 2-pass target file-size compression).
---

# Sheet Music & Live-Score Video Export Skill

Use this skill whenever the user wants to publish, print, share, or visually showcase a symphony created with **Angelic Concerto**:
1. **Engraved Sheet Music (`sheet_music.py` / `angelic-concerto sheet`)**: Editable orchestral and solo piano notation in MusicXML 4.0, compressed `.mxl`, printable vector `.pdf` (including custom page dimensions in inches, mm, cm, or print presets), and Standard MIDI Format 1 (`.mid`).
2. **Synchronized Live-Score + SoundCraft Video (`video_export.py` / `angelic-concerto video`)**: Portrait (`1080x1920`, 9:16) Instagram/TikTok/Shorts Reels, landscape (`2868x1320` flagship iPhone ultrawide or `1920x1080` 16:9) full-song Facebook/YouTube videos, or **any custom pixel dimensions** (`--dimensions WxH`, presets, or `--width`/`--height`) with automatic portrait/landscape layout matching and aspect-safe scaling (`--fit contain|cover|stretch`).

---

## 1. Exporting Orchestral & Piano Sheet Music (with Custom Page Dimensions)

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

# Playable Solo Piano reduction on A4 paper (or custom dimensions like 9x12in / 210x297mm)
angelic-concerto sheet \
  --score output/score.json \
  --out-dir output/sheet_music \
  --formats musicxml pdf \
  --layout piano \
  --pdf-layout piano \
  --page-size a4 \
  --preview-png

# Conductor full score on custom tabloid ledger paper (11 x 17 inches)
angelic-concerto sheet \
  --score output/score.json \
  --out-dir output/sheet_music \
  --formats pdf \
  --pdf-layout full \
  --page-size 11x17
```

Pass `--sheet-music` to `angelic-concerto run` or `angelic-concerto agent` to generate sheet music automatically alongside the audio master.

### Supported Sheet Music PDF Page Dimension Options
Pass `--page-size <preset-or-WxH>` or explicit `--page-width` / `--page-height` (in inches; giving only one axis scales the other proportionally):

| Preset / Format | Dimensions | Best For |
| :--- | :--- | :--- |
| `letter` / `letter-landscape` | `8.5 x 11.0 in` / `11.0 x 8.5 in` | Standard US print piano & condensed scores |
| `a4` / `a4-landscape` | `8.27 x 11.69 in` (`210x297mm`) | International ISO A4 print scores |
| `a3` / `a3-landscape` | `11.69 x 16.54 in` (`297x420mm`) | Large orchestral study & rehearsal scores |
| `concert` / `concert-landscape` | `9.0 x 12.0 in` / `12.0 x 9.0 in` | Music-stand concert parts & recitals |
| `conductor` / `conductor-landscape` | `11.0 x 14.0 in` / `14.0 x 11.0 in` | Full symphonic conductor podium scores |
| `tabloid` / `tabloid-landscape` (`ledger`) | `11.0 x 17.0 in` / `17.0 x 11.0 in` | Oversized 29-part symphonic scores |
| `ipad` / `ipad-landscape` | `8.5 x 11.3 in` / `11.3 x 8.5 in` | Digital tablet music readers (forScore) |
| Custom `WxH[in\|mm\|cm\|pt]` | e.g. `10x13`, `210x297mm`, `24x32cm` | Any custom print or screen page size (3 to 60 in) |

### Engraving Guarantees & Layouts
- **`full`**: Consolidates multi-articulation stems (Legato, Staccato, Tremolo, Pizzicato) onto canonical symphonic parts in orchestral score order (Woodwinds, Brass, Percussion, Mallets & Harp, Piano & Organ, Choir, Strings) with `<staccato/>`, `<strong-accent/>`, `<tremolo>`, Alto/Bass/Treble/Percussion clefs, and Grand Staves (`<staves>2</staves>`).
- **`condensed`**: Readable landscape concert score grouping orchestral families into clean grand/single staves for study and conducting.
- **`piano`**: Playable 2-staff Concert Grand Piano reduction quantized to an eighth-note grid with balanced right/left hand split around middle C (`MIDI 60`).
- **Measure Integrity**: Every voice in every measure sums strictly to `48` divisions (`DIVISIONS = 12` per quarter note) with proper barline ties, metric rests, key signatures, and tempo marks. Opens cleanly in MuseScore, Dorico, Sibelius, Finale, Logic Pro, and Flat.io.

---

## 2. Exporting Synchronized Live-Score + SoundCraft Videos (with Custom Dimensions)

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

### Full-Song Landscape Video (`2868 x 1320`, 30 fps, `< 200 MB`)
`2868 x 1320` (`19.55:9`) matches Apple's 6.9-inch flagship iPhone Pro Max / Ultra ultrawide landscape display. Add `--max-size-mb 200` to automatically run 2-pass `libx264` VBR compression whenever the rendered video exceeds platform upload caps:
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

### Custom Video Dimensions & Aspect-Safe Fit Modes
Pass `--dimensions <WxH-or-preset>` (alias `--size`) or explicit `--width` / `--height`. When `--mode` is left at `auto` (the default), the exporter automatically chooses the portrait (`1080x1920`) or landscape (`2868x1320`) studio canvas with the closest aspect ratio, rounds dimensions to even pixels for H.264 `yuv420p`, and preserves circular noteheads and typography using `--fit`:

- **`--fit contain` (default):** Zero distortion. Scales cleanly with Lanczos resampling and pads any remaining border with the exact SoundCraft studio background (`#0A0D14`) so margins blend seamlessly.
- **`--fit cover`:** Edge-to-edge full-bleed fill via uniform scaling and center crop (no padding).
- **`--fit stretch`:** Exact non-uniform scale to fill `WxH` without padding or cropping.

```bash
# Standard 16:9 Full HD YouTube / Facebook video (auto-selects landscape canvas)
angelic-concerto video \
  --score output/score.json --stems output/stems --wav output/master_48k24b.wav \
  --out output/symphony_1080p.mp4 --dimensions 1920x1080 --fps 30

# Instagram Feed 4:5 portrait post (auto-selects portrait canvas, zero stretching)
angelic-concerto video \
  --score output/score.json --stems output/stems --wav output/master_48k24b.wav \
  --out output/symphony_ig_feed.mp4 --dimensions 4:5 --start 300 --duration 45

# 4K UHD concert showcase with custom explicit width/height
angelic-concerto video \
  --score output/score.json --stems output/stems --wav output/master_48k24b.wav \
  --out output/symphony_4k.mp4 --dimensions 4k --fit contain --fps 30

# Square 1:1 post or arbitrary custom pixel resolution (e.g. 2400x1080 ultrawide)
angelic-concerto video \
  --score output/score.json --stems output/stems --wav output/master_48k24b.wav \
  --out output/symphony_custom.mp4 --width 2400 --height 1080 --fit contain --preview-png output/custom_preview.png
```

#### Built-In Video Dimension Presets
| Preset | Aliases | Resolution (px) | Auto Canvas | Typical Use |
| :--- | :--- | :---: | :---: | :--- |
| `reel` | `shorts`, `tiktok`, `9:16`, `portrait` | `1080 x 1920` | `portrait` | Instagram Reels, TikTok, YouTube Shorts |
| `instagram-feed` | `4:5` | `1080 x 1350` | `portrait` | Instagram / Facebook vertical feed post |
| `square` | `1:1` | `1080 x 1080` | `portrait` | Square social feeds, LinkedIn, album cards |
| `iphone18-ultra` | `iphone-pro-max`, `ultrawide`, `landscape` | `2868 x 1320` | `landscape` | 6.9-inch flagship iPhone full-screen landscape |
| `1080p` | `fhd`, `youtube`, `facebook`, `16:9` | `1920 x 1080` | `landscape` | Standard 16:9 HD web & broadcast |
| `720p` | `hd` | `1280 x 720` | `landscape` | Fast preview / lightweight web embeds |
| `1440p` | `2k`, `qhd` | `2560 x 1440` | `landscape` | High-DPI desktop monitors & YouTube 1440p |
| `4k` | `uhd` | `3840 x 2160` | `landscape` | 4K Ultra HD concert showcase |
| `cinema` | `21:9` | `2560 x 1080` | `landscape` | Ultrawide cinematic desktop & banner video |
| Custom `WxH` | `--dimensions 1600x900` or `--width W --height H` | Any even `>= 160` px | `auto` | Custom displays, phones, kiosks, projections |

Passing only `--width` or only `--height` automatically computes the other axis from the active layout's aspect ratio (rounded to an even pixel count).

---

## 3. Programmatic Python API

```python
from angelic_concerto import (
    export_sheet_music,
    export_score_video,
    compress_video_to_limit,
    VIDEO_DIMENSION_PRESETS,
    PDF_PAGE_PRESETS,
)

# 1. Export sheet music bundle with custom A4 landscape PDF dimensions
sheet_info = export_sheet_music(
    "output/score.json",
    out_dir="output/sheet_music",
    formats=("musicxml", "mxl", "pdf", "mid"),
    layout="full",
    pdf_layout="condensed",
    page_size="a4-landscape",  # or "11x17", "210x297mm", or page_width=12.0, page_height=9.0
)

# 2. Export Live-Score video at any custom dimensions (auto-selects portrait/landscape)
custom_video = export_score_video(
    score_json_path="output/score.json",
    stem_dir="output/stems",
    master_wav_path="output/master_48k24b.wav",
    out_mp4="output/symphony_1920x1080.mp4",
    dimensions="1920x1080",  # or "4k", "4:5", "square", "iphone18-ultra", or (2400, 1080)
    fit="contain",           # "contain" (zero stretch), "cover", or "stretch"
    start_sec=0.0,
    duration_sec=60.0,
    fps=30,
    max_size_mb=200.0,
    preview_png="output/symphony_1920x1080_preview.png",
)

# 3. Compress an existing MP4 cleanly under a 200 MB upload limit
comp_info = compress_video_to_limit("output/full_7min.mp4", "output/full_7min_under200mb.mp4", max_size_mb=200.0)
```

---

## 4. Export Safety Bounds & Verification Checklist Before Delivery

1. **Built-In Export Guards (`SECURITY.md`):**
   - **Sheet Music:** `--prefix` is sanitized via `sanitize_filename_prefix()` (strips traversal, leading dashes, and special XML characters), `META-INF/container.xml` inside `.mxl` is generated via `xml.etree.ElementTree`, `--layout`/`--pdf-layout` are validated against `{"full", "condensed", "piano"}`, and total bar count is capped at `MAX_TOTAL_BARS = 2048`.
   - **Video Export:** Dimensions are bounded to `160..7680` px (`<= 7680x4320`), FPS to `1..120`, scrolling strip width to `120000` px, score bars to `MAX_VIDEO_BARS = 2048`, and icon assets to `4096` px; `x264` presets are checked against `VALID_X264_PRESETS`; probe subprocesses (`sips`, `ffprobe`, `ffmpeg` encoder check) enforce 15 s timeouts; and all media paths are normalized with `os.path.abspath()`.
2. **Sheet Music Audit:** Verify `unbalanced == 0` across all MusicXML part-measures, confirm `.mxl` contains well-formed `META-INF/container.xml`, verify `page_size_inches` matches the requested custom page size, and visually inspect `*_page1.png` for unclipped instrument labels, clean Unicode accidentals, and readable spacing.
3. **Video Audit:** Run `ffprobe` on the output MP4 to verify exact requested `width x height` (even integers), `fps`, `duration`, `h264` (`yuv420p`), `aac` (`48000 Hz`, stereo), `+faststart` moov placement, and file size below any requested `--max-size-mb` ceiling. Visually inspect `--preview-png` (which is saved at the exact target custom dimensions) to confirm zero notehead stretching and clean playhead alignment between the 3-staff glowing notes and the SoundCraft waveforms.
