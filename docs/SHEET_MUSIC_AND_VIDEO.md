# Sheet Music & Live-Score Video Export

Publish compiled Angelic Concerto symphonies as engraved orchestral sheet music (`MusicXML 4.0`, `.mxl`, vector `.pdf`, `.mid`) and synchronized Live-Score + ArtCraft SoundCraft MP4 videos at any pixel resolution.

---

## 1. Sheet Music Export (`angelic-concerto sheet`)

Export any compiled `score.json` into printable and editable orchestral or piano sheet music. Compatible with MuseScore, Dorico, Sibelius, Finale, Logic Pro, and Flat.io.

### Supported Layouts & Custom PDF Page Sizes
- **Layouts:** `full` (consolidated multi-part symphonic score), `condensed` (landscape concert score), and `piano` (2-staff playable piano reduction).
- **PDF Page Presets (`--page-size`):** `letter`, `a4`, `a4-landscape`, `a3`, `tabloid`, `concert`, `conductor`, `ipad`, or custom `WxH` strings in inches/mm/cm/pt (e.g., `9x12in`, `11x17`, `210x297mm`), plus `--page-width` / `--page-height`.

### CLI Examples
```bash
# Full orchestral MusicXML/MXL, landscape condensed PDF, and multi-track MIDI
angelic-concerto sheet \
  --score output/score.json \
  --out-dir output/sheet_music \
  --formats musicxml mxl pdf mid \
  --layout full \
  --pdf-layout condensed

# Playable solo piano reduction on custom concert 9x12in pages
angelic-concerto sheet \
  --score output/score.json \
  --out-dir output/sheet_music \
  --formats musicxml pdf \
  --layout piano \
  --pdf-layout piano \
  --page-size 9x12in \
  --preview-png
```

Pass `--sheet-music` to `angelic-concerto run` or `angelic-concerto agent` to generate sheet music automatically alongside the audio master.

---

## 2. Live-Score + SoundCraft Video Export (`angelic-concerto video`)

Render synchronized MP4 videos pairing a 3-staff live glowing sheet music score directly above ArtCraft SoundCraft multitrack waveforms, stereo VU meters, a 48-band FFT spectrum analyzer, and the 9-channel symphonic bus console.

Reference example: [Watch Full 7:00 Export on YouTube](https://www.youtube.com/watch?v=Ekl1jKp4d5w).

### Aspect-Safe Custom Dimensions & Fit Modes
- Pass `--mode portrait` (`1080x1920`), `--mode landscape` (`2868x1320`), or `--dimensions WxH` / preset (`1080p`, `720p`, `1440p`, `4k`, `cinema`, `reel`, `4:5`, `square`, `iphone18-ultra`) or explicit `--width` / `--height`.
- `--fit contain` (default) scales with Lanczos resampling and dark studio padding (zero distortion); `--fit cover` fills edge-to-edge via center crop; `--fit stretch` scales directly to `WxH`.
- Add `--max-size-mb <N>` to run 2-pass `libx264` compression automatically when a file exceeds platform upload limits.

### CLI Examples
```bash
# 45-second Portrait Instagram / TikTok Reel (1080x1920 @ 60 fps, starting at 5:00)
angelic-concerto video \
  --score output/score.json --stems output/stems --wav output/master_48k24b.wav \
  --out output/reel_5m00_45s.mp4 \
  --mode portrait --start 300 --duration 45 --fps 60

# Full-Song Landscape Video (2868x1320 flagship ultrawide @ 30 fps, under 200 MB)
angelic-concerto video \
  --score output/score.json --stems output/stems --wav output/master_48k24b.wav \
  --out output/full_landscape_under200mb.mp4 \
  --mode landscape --fps 30 --max-size-mb 200 \
  --preview-png output/landscape_preview.png

# Custom dimensions (1920x1080 16:9, 4k, 4:5 Instagram feed, 1:1 square, or any even WxH)
angelic-concerto video \
  --score output/score.json --stems output/stems --wav output/master_48k24b.wav \
  --out output/symphony_1080p.mp4 \
  --dimensions 1920x1080 --fit contain --fps 30
```

---

## Related Guides
- [Skill: Sheet Music & Live-Score Video Export](../skills/sheet-music-and-video-export/SKILL.md)
- [Reproducible Flagship Masterpieces](FLAGSHIP_MASTERPIECES.md)
- [Security Policy](../SECURITY.md)
- [Back to README](../README.md)
