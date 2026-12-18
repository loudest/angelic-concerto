"""
Live-Score + ArtCraft SoundCraft Video Export Engine for Angelic Concerto.

Renders synchronized MP4 videos combining:
  - A 3-staff live scrolling engraved orchestral sheet music panel (with real-time
    glowing active noteheads, pitch badges, and live key-signature updates)
  - Synchronized ArtCraft SoundCraft multitrack waveforms and stereo VU meters
  - A 48-band real-time master FFT spectrum analyzer and symphonic bus console

Supported modes & custom dimensions:
  - `auto` (default): automatically selects portrait or landscape layout to best match
    any custom `--dimensions` / `width` x `height` (defaults to portrait `1080x1920`).
  - `portrait`:  1080 x 1920 (9:16) Instagram Reels / TikTok / Shorts (default 60 fps)
  - `landscape`: 2868 x 1320 (19.55:9 flagship iPhone ultrawide) or custom WxH for
                 Facebook / YouTube full-song concert videos (default 30 fps)
  - Custom dimensions: pass `dimensions="1920x1080"`, `"1080x1350"`, `"1080x1080"`,
    `"3840x2160"`, named presets (`reel`, `iphone18-ultra`, `1080p`, `1440p`, `4k`,
    `square`, `4:5`, `cinema`), or explicit `width` / `height`, with aspect-safe
    `fit="contain"` (default studio-matched padding), `"cover"`, or `"stretch"`.

Includes built-in 2-pass `libx264` compression (`max_size_mb`) to fit platform upload limits.
"""

import bisect
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont

from .sfz_parser import MAX_SAMPLE_CHANNELS
from .sheet_music import (
    _classify_instrument,
    _key_accidental_map,
    _midi_to_pitch,
    _parse_key,
    _pitch_to_diatonic,
)
from .validator import MAX_SCORE_TOTAL_SAMPLES, MAX_SCORE_TRACKS, load_json_bounded, safe_child_path, safe_stem_filename

DEFAULT_SOUNDCRAFT_ICNS = "/Applications/Artcraft/SoundCraft.app/Contents/Resources/SoundCraft.icns"

MAX_VIDEO_DIM = 7680
MAX_VIDEO_PIXELS = 7680 * 4320
MAX_VIDEO_FPS = 120
MAX_STRIP_WIDTH = 120000
MAX_VIDEO_BARS = 2048
MAX_ICON_DIM = 4096
VALID_X264_PRESETS = {
    "ultrafast", "superfast", "veryfast", "faster", "fast",
    "medium", "slow", "slower", "veryslow",
}

STUDIO_BG_RGB = (10, 13, 20)
STUDIO_BG_HEX = "#0A0D14"

VIDEO_DIMENSION_PRESETS: Dict[str, Tuple[int, int]] = {
    "reel": (1080, 1920),
    "shorts": (1080, 1920),
    "tiktok": (1080, 1920),
    "9:16": (1080, 1920),
    "portrait": (1080, 1920),
    "iphone18-ultra": (2868, 1320),
    "iphone-pro-max": (2868, 1320),
    "ultrawide": (2868, 1320),
    "landscape": (2868, 1320),
    "1080p": (1920, 1080),
    "fhd": (1920, 1080),
    "youtube": (1920, 1080),
    "facebook": (1920, 1080),
    "16:9": (1920, 1080),
    "720p": (1280, 720),
    "hd": (1280, 720),
    "1440p": (2560, 1440),
    "2k": (2560, 1440),
    "qhd": (2560, 1440),
    "4k": (3840, 2160),
    "uhd": (3840, 2160),
    "cinema": (2560, 1080),
    "21:9": (2560, 1080),
    "square": (1080, 1080),
    "1:1": (1080, 1080),
    "instagram-feed": (1080, 1350),
    "4:5": (1080, 1350),
}


def _to_even_px(val: float) -> int:
    if not math.isfinite(float(val)):
        raise ValueError(f"Video dimension must be finite (got {val}).")
    iv = int(round(val))
    iv -= iv % 2
    if iv < 160 or iv > MAX_VIDEO_DIM:
        raise ValueError(f"Video dimension must be between 160 and {MAX_VIDEO_DIM} pixels (got {val}).")
    return iv


def parse_video_dimensions(
    dimensions: Optional[Union[str, Sequence[int]]] = None,
    width: Optional[int] = None,
    height: Optional[int] = None,
    mode: str = "auto",
) -> Tuple[str, int, int]:
    """
    Resolve `(layout_mode, out_w, out_h)` from optional `dimensions` (preset name,
    `'WxH'` string, or `(w, h)` tuple), explicit `width` / `height`, and `mode`
    (`'auto'`, `'portrait'`, or `'landscape'`).

    Always returns even pixel dimensions suitable for H.264 `yuv420p`.
    """
    mode_norm = (mode or "auto").strip().lower()
    if mode_norm not in ("auto", "portrait", "landscape"):
        raise ValueError("mode must be 'auto', 'portrait', or 'landscape'")

    dim_w: Optional[int] = None
    dim_h: Optional[int] = None
    if dimensions is not None:
        if isinstance(dimensions, (tuple, list)) and len(dimensions) == 2:
            if isinstance(dimensions[0], bool) or isinstance(dimensions[1], bool):
                raise ValueError("Video dimensions cannot be booleans.")
            dim_w, dim_h = int(dimensions[0]), int(dimensions[1])
        elif isinstance(dimensions, str):
            raw = dimensions.strip().lower()
            preset_key = raw.replace("_", "-").replace(" ", "-")
            if raw in VIDEO_DIMENSION_PRESETS:
                dim_w, dim_h = VIDEO_DIMENSION_PRESETS[raw]
            elif preset_key in VIDEO_DIMENSION_PRESETS:
                dim_w, dim_h = VIDEO_DIMENSION_PRESETS[preset_key]
            else:
                m = re.match(r"^\s*(\d{1,5})\s*[x\u00d7,:\s]\s*(\d{1,5})\s*(?:px)?\s*$", raw)
                if not m:
                    known = ", ".join(sorted({"reel", "iphone18-ultra", "1080p", "720p", "1440p", "4k", "cinema", "square", "4:5"}))
                    raise ValueError(
                        f"Invalid video dimensions '{dimensions}'. Use 'WIDTHxHEIGHT' (e.g. '1920x1080') or a preset ({known})."
                    )
                dim_w, dim_h = int(m.group(1)), int(m.group(2))
        else:
            raise ValueError(f"Unsupported dimensions value: {dimensions!r}")

    if isinstance(width, bool) or isinstance(height, bool):
        raise ValueError("Video width/height cannot be booleans.")
    req_w = int(width) if width is not None else dim_w
    req_h = int(height) if height is not None else dim_h

    if req_w is not None and (req_w < 160 or req_w > MAX_VIDEO_DIM):
        raise ValueError(f"Video width must be between 160 and {MAX_VIDEO_DIM} pixels (got {req_w}).")
    if req_h is not None and (req_h < 160 or req_h > MAX_VIDEO_DIM):
        raise ValueError(f"Video height must be between 160 and {MAX_VIDEO_DIM} pixels (got {req_h}).")

    # Select internal design canvas layout (`portrait` 1080x1920 vs `landscape` 2868x1320)
    if mode_norm == "auto":
        if req_w is not None and req_h is not None:
            target_ar = float(req_w) / float(req_h)
            err_port = abs(math.log(target_ar / (1080.0 / 1920.0)))
            err_land = abs(math.log(target_ar / (2868.0 / 1320.0)))
            resolved_mode = "portrait" if err_port <= err_land else "landscape"
        else:
            resolved_mode = "portrait"
    else:
        resolved_mode = mode_norm

    base_w, base_h = (1080, 1920) if resolved_mode == "portrait" else (2868, 1320)
    if req_w is not None and req_h is not None:
        out_w, out_h = _to_even_px(req_w), _to_even_px(req_h)
    elif req_w is not None:
        out_w = _to_even_px(req_w)
        out_h = _to_even_px(out_w * (float(base_h) / float(base_w)))
    elif req_h is not None:
        out_h = _to_even_px(req_h)
        out_w = _to_even_px(out_h * (float(base_w) / float(base_h)))
    else:
        out_w, out_h = base_w, base_h

    if out_w * out_h > MAX_VIDEO_PIXELS:
        raise ValueError(
            f"Video resolution {out_w}x{out_h} exceeds maximum allowed pixel budget ({MAX_VIDEO_PIXELS})."
        )
    return resolved_mode, out_w, out_h


def _build_scale_filter(src_w: int, src_h: int, dst_w: int, dst_h: int, fit: str) -> Optional[str]:
    if src_w == dst_w and src_h == dst_h:
        return None
    if fit == "contain":
        return (
            f"scale={dst_w}:{dst_h}:force_original_aspect_ratio=decrease:flags=lanczos,"
            f"pad={dst_w}:{dst_h}:(ow-iw)/2:(oh-ih)/2:color={STUDIO_BG_HEX}"
        )
    if fit == "cover":
        return (
            f"scale={dst_w}:{dst_h}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={dst_w}:{dst_h}"
        )
    if fit == "stretch":
        return f"scale={dst_w}:{dst_h}:flags=lanczos"
    raise ValueError("fit must be 'contain', 'cover', or 'stretch'")


def _resize_preview_image(img: Image.Image, dst_w: int, dst_h: int, fit: str) -> Image.Image:
    src_w, src_h = img.size
    if src_w == dst_w and src_h == dst_h:
        return img
    if fit == "stretch":
        return img.resize((dst_w, dst_h), Image.LANCZOS)
    if fit == "contain":
        scale = min(float(dst_w) / float(src_w), float(dst_h) / float(src_h))
        nw = max(1, int(round(src_w * scale)))
        nh = max(1, int(round(src_h * scale)))
        resized = img.resize((nw, nh), Image.LANCZOS)
        canvas = Image.new("RGB", (dst_w, dst_h), STUDIO_BG_RGB)
        canvas.paste(resized, ((dst_w - nw) // 2, (dst_h - nh) // 2))
        return canvas
    if fit == "cover":
        scale = max(float(dst_w) / float(src_w), float(dst_h) / float(src_h))
        nw = max(dst_w, int(round(src_w * scale)))
        nh = max(dst_h, int(round(src_h * scale)))
        resized = img.resize((nw, nh), Image.LANCZOS)
        x0 = (nw - dst_w) // 2
        y0 = (nh - dst_h) // 2
        return resized.crop((x0, y0, x0 + dst_w, y0 + dst_h))
    raise ValueError("fit must be 'contain', 'cover', or 'stretch'")

MOVEMENT_THEMES = [
    {"accent": (94, 204, 244), "staff_c": [(14, 152, 204), (96, 86, 212), (24, 154, 118)]},
    {"accent": (72, 214, 168), "staff_c": [(20, 164, 122), (48, 132, 208), (168, 108, 42)]},
    {"accent": (64, 224, 204), "staff_c": [(14, 168, 162), (108, 82, 218), (38, 146, 104)]},
    {"accent": (248, 178, 62), "staff_c": [(206, 118, 16), (176, 82, 42), (42, 134, 184)]},
    {"accent": (214, 92, 248), "staff_c": [(186, 46, 188), (222, 74, 86), (112, 62, 212)]},
    {"accent": (88, 198, 248), "staff_c": [(18, 148, 208), (118, 68, 214), (24, 152, 110)]},
    {"accent": (248, 196, 62), "staff_c": [(214, 124, 12), (188, 72, 168), (196, 86, 42)]},
    {"accent": (146, 214, 250), "staff_c": [(46, 142, 204), (116, 102, 202), (42, 152, 126)]},
]

BUS_STRIP_ALL = [
    ("Piano", "Solo Piano Bus",   (118, 198, 255)),
    ("Mana",  "Mana Magic Bus",   (86, 208, 168)),
    ("HiStr", "High Strings Bus", (242, 192, 68)),
    ("LoStr", "Low Strings Bus",  (204, 126, 48)),
    ("Winds", "Woodwinds Bus",    (82, 212, 172)),
    ("Brass", "Grand Brass Bus",  (254, 198, 52)),
    ("Choir", "Organ Choir Bus",  (196, 112, 246)),
    ("Perc",  "Percussion Bus",   (238, 84, 78)),
    ("MSTR",  "__MASTER__",       (108, 232, 255)),
]


def _resolve_console_bus(track: Dict[str, Any], bus_energy: Dict[str, np.ndarray]) -> Optional[str]:
    """Map a score track's bus (including custom preset bus names) to a console meter strip."""
    bname = str(track.get("bus", "High Strings Bus"))
    if bname in bus_energy:
        return bname
    b_low = bname.lower()
    f_low = str(track.get("filename", "")).lower()
    if "choir" in b_low or "choir" in f_low or "organ" in f_low:
        cand = "Organ Choir Bus"
    elif "piano" in f_low:
        cand = "Solo Piano Bus"
    elif any(k in f_low for k in ("harp", "celesta", "marimba", "vibraphone", "conga", "chime")):
        cand = "Mana Magic Bus"
    elif "keys" in b_low or "piano" in b_low:
        cand = "Solo Piano Bus"
    elif "low" in b_low and "string" in b_low:
        cand = "Low Strings Bus"
    elif "string" in b_low:
        cand = "High Strings Bus"
    elif "wind" in b_low:
        cand = "Woodwinds Bus"
    elif "brass" in b_low:
        cand = "Grand Brass Bus"
    elif "perc" in b_low:
        cand = "Percussion Bus"
    else:
        return None
    return cand if cand in bus_energy else None


def _sanitize_text(text: str) -> str:
    """Replace em dashes cleanly with simple hyphens."""
    return (text or "").replace("\u2014", " - ").replace("  -  ", " - ")


def _find_ffmpeg() -> str:
    ff = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    if not os.path.isfile(ff):
        raise FileNotFoundError("ffmpeg not found on PATH or /opt/homebrew/bin/ffmpeg")
    return ff


def _load_font(candidates: Sequence[Tuple[str, int]], size: int) -> ImageFont.ImageFont:
    for path, idx in candidates:
        if os.path.isfile(path):
            try:
                return ImageFont.truetype(path, size=size, index=idx)
            except Exception:
                continue
    return ImageFont.load_default()


def _get_fonts(scale: float = 1.0) -> Dict[str, ImageFont.ImageFont]:
    ui_cands = [
        ("/System/Library/Fonts/SFNS.ttf", 0),
        ("/System/Library/Fonts/Helvetica.ttc", 0),
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 0),
    ]
    bold_cands = [
        ("/System/Library/Fonts/Avenir Next.ttc", 2),
        ("/System/Library/Fonts/SFNS.ttf", 0),
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 0),
    ]
    mono_cands = [
        ("/System/Library/Fonts/SFNSMono.ttf", 0),
        ("/System/Library/Fonts/Menlo.ttc", 0),
        ("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 0),
    ]

    def sz(base: int) -> int:
        return max(9, int(round(base * scale)))

    return {
        "brand":    _load_font(bold_cands, sz(24)),
        "session":  _load_font(mono_cands, sz(15)),
        "pill":     _load_font(mono_cands, sz(13)),
        "mvt":      _load_font(bold_cands, sz(25)),
        "mvt_sub":  _load_font(mono_cands, sz(17)),
        "lcd":      _load_font(mono_cands, sz(30)),
        "lcd_lbl":  _load_font(ui_cands, sz(12)),
        "trk":      _load_font(ui_cands, sz(15)),
        "trk_sm":   _load_font(mono_cands, sz(11)),
        "ruler":    _load_font(mono_cands, sz(13)),
        "marker":   _load_font(ui_cands, sz(13)),
        "panel":    _load_font(mono_cands, sz(13)),
        "panel_xs": _load_font(mono_cands, sz(11)),
        "score_t":  _load_font(bold_cands, sz(15)),
        "score_s":  _load_font(ui_cands, sz(12)),
        "score_m":  _load_font(mono_cands, sz(13)),
        "acc":      _load_font(ui_cands, sz(16)),
        "note_tag": _load_font(mono_cands, sz(12)),
        "info_t":   _load_font(bold_cands, sz(19)),
        "info_b":   _load_font(ui_cands, sz(14)),
        "foot_t":   _load_font(bold_cands, sz(25)),
        "foot_s":   _load_font(ui_cands, sz(16)),
    }


def _extract_soundcraft_icon(tmp_dir: str, icon_path: Optional[str] = None) -> Optional[str]:
    if icon_path:
        abs_icon = os.path.abspath(icon_path)
        if os.path.isfile(abs_icon):
            return abs_icon
    if os.path.isfile(DEFAULT_SOUNDCRAFT_ICNS) and shutil.which("sips"):
        out_png = os.path.abspath(os.path.join(tmp_dir, "soundcraft_icon.png"))
        try:
            subprocess.run(
                ["sips", "-s", "format", "png", DEFAULT_SOUNDCRAFT_ICNS, "--out", out_png, "-Z", "96"],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15,
            )
            if os.path.isfile(out_png):
                return out_png
        except Exception:
            pass
    return None


def _db_to_norm(db: float, floor: float = -56.0, ceil: float = -1.0) -> float:
    return float(np.clip((db - floor) / (ceil - floor), 0.0, 1.0))


def _smooth_env(vals: np.ndarray, atk: float = 0.52, rel: float = 0.20) -> np.ndarray:
    out = np.empty_like(vals, dtype=np.float32)
    cur = 0.0
    for i, v in enumerate(vals):
        vf = float(v)
        cur += (vf - cur) * (atk if vf > cur else rel)
        out[i] = cur
    return out


def _peak_hold(vals: np.ndarray, hold_frames: int = 12, fall_rate: float = 0.020) -> np.ndarray:
    out = np.empty_like(vals, dtype=np.float32)
    pk = 0.0
    hold = 0
    for i, v in enumerate(vals):
        vf = float(v)
        if vf >= pk:
            pk = vf
            hold = hold_frames
        else:
            if hold > 0:
                hold -= 1
            else:
                pk = max(vf, pk - fall_rate)
        out[i] = pk
    return out


def _meter_color(frac: float) -> Tuple[int, int, int]:
    if frac < 0.68:
        return (52, 224, 152)
    if frac < 0.88:
        return (248, 204, 72)
    return (248, 92, 86)


def _key_fifths_at(sec: float, key_changes: List[Dict[str, Any]], default_key: str = "D minor") -> Tuple[int, str]:
    kl = default_key
    for kc in key_changes:
        if float(kc.get("sec", 0.0)) <= sec + 0.05:
            kl = kc.get("key", kl)
    return _parse_key(kl)[0], kl


def _format_pitch(midi: int, fifths: int) -> str:
    step, alter, octave = _midi_to_pitch(midi, fifths)
    acc = "#" if alter > 0 else ("b" if alter < 0 else "")
    return f"{step}{acc}{octave}"


def _draw_clef(draw: ImageDraw.ImageDraw, cx: float, y_bottom: float, step_px: float, clef: str) -> None:
    ink = (26, 30, 40)
    if clef == "bass":
        y_f = y_bottom - 6.0 * step_px
        r = max(4, int(round(step_px * 0.6)))
        draw.ellipse([cx - 10 - r, y_f - r, cx - 10 + r, y_f + r], fill=ink)
        pts = [
            (
                cx - 10 + 2.4 * step_px * math.sin((k / 24.0) * math.pi * 0.94),
                y_f - 1.8 * step_px * math.sin((k / 24.0) * math.pi * 0.56) + 5.5 * step_px * ((k / 24.0) ** 1.65),
            )
            for k in range(25)
        ]
        draw.line(pts, fill=ink, width=4, joint="curve")
        draw.ellipse([cx + 13, y_f - 10, cx + 18, y_f - 5], fill=ink)
        draw.ellipse([cx + 13, y_f + 4, cx + 18, y_f + 9], fill=ink)
    else:
        y_g = y_bottom - 2.0 * step_px
        draw.line([(cx + 1, y_bottom - 10.2 * step_px), (cx - 4, y_bottom + 2.0 * step_px)], fill=ink, width=3)
        draw.ellipse([cx - 10, y_bottom + 1.4 * step_px, cx - 1, y_bottom + 2.4 * step_px], fill=ink)
        top_pts = [
            (cx + 1 + 1.15 * step_px * math.sin((k / 18.0) * math.pi), (y_bottom - 10.2 * step_px) + 5.0 * step_px * (k / 18.0))
            for k in range(19)
        ]
        draw.line(top_pts, fill=ink, width=3, joint="curve")
        sp_pts = []
        for k in range(29):
            v = k / 28.0
            ang = v * 2.05 * math.pi + 0.3
            rad = (0.62 + 1.15 * v) * step_px
            sp_pts.append((cx + rad * math.sin(ang), y_g - rad * math.cos(ang) * 1.15))
        draw.line(sp_pts, fill=ink, width=3, joint="curve")


def _draw_key_sig(
    draw: ImageDraw.ImageDraw, x_start: float, y_bottom: float, step_px: float,
    clef: str, fifths: int, font_acc: ImageFont.ImageFont,
) -> None:
    if fifths == 0:
        return
    if clef == "bass":
        sharp_pos = [6, 3, 7, 4, 1, 5, 2]
        flat_pos = [2, 5, 1, 4, 0, 3, -1]
    else:
        sharp_pos = [8, 5, 9, 6, 3, 7, 4]
        flat_pos = [4, 7, 3, 6, 2, 5, 1]
    sym = "\u266f" if fifths > 0 else "\u266d"
    positions = sharp_pos[:min(7, fifths)] if fifths > 0 else flat_pos[:min(7, -fifths)]
    x = x_start
    for p in positions:
        y = y_bottom - p * step_px
        draw.text((x, y - 11), sym, fill=(28, 32, 44), font=font_acc)
        x += 11


def _draw_note(
    draw: ImageDraw.ImageDraw,
    x: float, dur_px: int, y_note: float, y_bottom: float, step_px: float,
    diat_off: int, is_hollow: bool, has_stem: bool, n_flags: int,
    color: Tuple[int, int, int],
    glow_color: Optional[Tuple[int, int, int]] = None,
    acc_sym: str = "",
    font_acc: Optional[ImageFont.ImageFont] = None,
) -> None:
    rx, ry = 7, 5
    if glow_color is not None:
        draw.ellipse([x - rx - 6, y_note - ry - 6, x + rx + 6, y_note + ry + 6], fill=glow_color)
        if dur_px > 26:
            draw.rounded_rectangle([x, y_note - 3, x + min(dur_px, 155), y_note + 3], radius=3, fill=glow_color)
    elif dur_px > 48:
        draw.rounded_rectangle([x + 6, y_note - 2, x + min(dur_px - 4, 240), y_note + 2], radius=2, fill=(224, 218, 206))

    if diat_off <= -2:
        for lp in range(-2, diat_off - 1, -2):
            ly = y_bottom - lp * step_px
            draw.line([(x - 11, ly), (x + 11, ly)], fill=(70, 72, 80), width=2)
    elif diat_off >= 10:
        for lp in range(10, diat_off + 1, 2):
            ly = y_bottom - lp * step_px
            draw.line([(x - 11, ly), (x + 11, ly)], fill=(70, 72, 80), width=2)

    if acc_sym and font_acc is not None:
        draw.text((x - 19, y_note - 10), acc_sym, fill=color, font=font_acc)

    if is_hollow:
        draw.ellipse([x - rx, y_note - ry, x + rx, y_note + ry], fill=(252, 249, 242), outline=color, width=3)
    else:
        draw.ellipse([x - rx, y_note - ry, x + rx, y_note + ry], fill=color)

    if has_stem:
        stem_up = diat_off < 4
        sx = x + rx - 1 if stem_up else x - rx + 1
        sy1 = y_note - 38 if stem_up else y_note + 38
        draw.line([(sx, y_note), (sx, sy1)], fill=color, width=2)
        for fi in range(n_flags):
            fy = (sy1 + fi * 9) if stem_up else (sy1 - fi * 9)
            fy_end = (fy + 14) if stem_up else (fy - 14)
            draw.line([(sx, fy), (sx + 10, fy_end)], fill=color, width=2)


def _select_featured_tracks(
    spec: Dict[str, Any], stem_dir: str, start_sec: float, dur_sec: float, max_tracks: int,
) -> List[Dict[str, Any]]:
    """Select the top `max_tracks` most musically active stems in `[start_sec, start_sec + dur_sec]`."""
    sr = int(spec.get("sample_rate", 48000))
    s0 = int(round(start_sec * sr))
    s1 = int(round((start_sec + dur_sec) * sr))
    scored = []
    for idx, t in enumerate(spec.get("tracks", [])):
        fname = safe_stem_filename(t["filename"])
        fpath = safe_child_path(stem_dir, fname, allow_abs_within_base=False)
        if not os.path.isfile(fpath):
            continue
        info = sf.info(fpath)
        if info.frames <= 0 or info.frames > MAX_SCORE_TOTAL_SAMPLES or not (1 <= info.channels <= MAX_SAMPLE_CHANNELS):
            continue
        a = max(0, min(info.frames - 1, s0))
        b = max(a + 1, min(info.frames, s1))
        aud, _ = sf.read(fpath, start=a, stop=b, dtype="float32")
        rms = float(np.sqrt(np.mean(aud ** 2) + 1e-12))
        # Slightly boost solo/lead/rhythm visibility so spotlight instruments are featured
        role_boost = {"solo": 1.45, "lead": 1.35, "rhythm": 1.15, "percussion": 1.10}.get(t.get("role", ""), 1.0)
        scored.append((rms * role_boost, idx, t))
    scored.sort(key=lambda x: -x[0])
    chosen = sorted(scored[:max_tracks], key=lambda x: x[1])
    out = []
    bus_abbr = {
        "Solo Piano Bus": "Piano", "Mana Magic Bus": "Mana", "High Strings Bus": "HiStr",
        "Low Strings Bus": "LoStr", "Woodwinds Bus": "Winds", "Grand Brass Bus": "Brass",
        "Organ Choir Bus": "Choir", "Percussion Bus": "Perc",
    }
    for _, _, t in chosen:
        raw_col = t.get("color") or [160, 200, 240]
        if isinstance(raw_col, (list, tuple)) and len(raw_col) >= 3:
            rgb = tuple(max(0, min(255, int(raw_col[i]))) for i in range(3))
        else:
            rgb = (160, 200, 240)
        out.append({
            "filename": t["filename"],
            "label": _sanitize_text(t.get("display_name", t["filename"].replace(".wav", "")))[:25],
            "bus_short": bus_abbr.get(t.get("bus", ""), "Orch"),
            "color": rgb,
        })
    return out


def _assign_staff_for_track(t: Dict[str, Any], midi: int) -> Optional[int]:
    """Assign a note `(track, midi)` to Staff 0 (Melody), Staff 1 (Harmony/Arps), or Staff 2 (Bass/Cello)."""
    info = _classify_instrument(t)
    if info["is_perc"]:
        return None
    gid = info["group_id"]
    role = t.get("role", "ensemble")
    if gid == "piano":
        if midi < 55:
            return 2
        if role == "solo" and midi >= 68:
            return 0
        return 1
    if gid in ("vln1", "solo_vln", "flute", "piccolo", "oboe", "cor_anglais", "trumpet"):
        return 0
    if gid in ("harp", "marimba", "vibraphone", "celesta", "horn", "clarinet", "choir_f", "vln2"):
        return 1
    return 2


def compress_video_to_limit(
    src_mp4: str,
    out_mp4: str,
    max_size_mb: float = 200.0,
    audio_bitrate_k: int = 256,
    preset: str = "fast",
) -> Dict[str, Any]:
    """
    2-pass `libx264` VBR compression guaranteeing the finished MP4 stays safely
    below `max_size_mb` (using a 92% safety budget to clear decimal/binary MB caps).
    """
    if preset not in VALID_X264_PRESETS:
        raise ValueError(f"Unsupported x264 preset '{preset}'; expected one of {sorted(VALID_X264_PRESETS)}.")
    if not math.isfinite(float(max_size_mb)) or float(max_size_mb) <= 0.0:
        raise ValueError(f"max_size_mb must be positive and finite (got {max_size_mb}).")
    if not (32 <= int(audio_bitrate_k) <= 512):
        raise ValueError(f"audio_bitrate_k must be in [32, 512] (got {audio_bitrate_k}).")
    if not isinstance(src_mp4, str) or "\x00" in src_mp4 or not isinstance(out_mp4, str) or "\x00" in out_mp4:
        raise ValueError("Video paths must be valid strings without NUL bytes.")
    abs_src = os.path.abspath(src_mp4)
    abs_out = os.path.abspath(out_mp4)
    ff = _find_ffmpeg()
    ffprobe = shutil.which("ffprobe") or os.path.join(os.path.dirname(ff), "ffprobe")
    dur_raw = subprocess.check_output(
        [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", abs_src],
        text=True, timeout=30,
    ).strip()
    dur = max(0.5, float(dur_raw))
    target_bytes = max_size_mb * 1_000_000.0 * 0.92
    total_kbps = (target_bytes * 8.0) / (dur * 1000.0)
    vid_kbps = max(400, int(round(total_kbps - audio_bitrate_k - 28)))
    max_kbps = int(round(vid_kbps * 1.45))
    buf_kbps = int(round(vid_kbps * 2.0))

    with tempfile.TemporaryDirectory() as tmp:
        passlog = os.path.abspath(os.path.join(tmp, "x264_2pass"))
        common = [
            "-c:v", "libx264", "-preset", preset, "-profile:v", "high", "-level", "5.1",
            "-pix_fmt", "yuv420p", "-b:v", f"{vid_kbps}k", "-maxrate", f"{max_kbps}k",
            "-bufsize", f"{buf_kbps}k", "-passlogfile", passlog,
        ]
        subprocess.run([ff, "-y", "-protocol_whitelist", "file", "-i", abs_src] + common + ["-pass", "1", "-an", "-f", "null", os.devnull], check=True)
        subprocess.run(
            [ff, "-y", "-protocol_whitelist", "file", "-i", abs_src] + common + [
                "-pass", "2", "-c:a", "aac", "-b:a", f"{audio_bitrate_k}k",
                "-ar", "48000", "-ac", "2", "-movflags", "+faststart", abs_out,
            ],
            check=True,
        )

    size_bytes = os.path.getsize(abs_out)
    return {
        "path": abs_out,
        "size_bytes": size_bytes,
        "size_mb": round(size_bytes / 1_000_000.0, 2),
        "video_kbps": vid_kbps,
        "audio_kbps": audio_bitrate_k,
        "duration_sec": dur,
    }


def _supports_videotoolbox(ffmpeg_bin: str) -> bool:
    try:
        res = subprocess.run(
            [ffmpeg_bin, "-hide_banner", "-encoders"],
            capture_output=True, text=True, check=False, timeout=15,
        )
        if "h264_videotoolbox" not in res.stdout:
            return False
        probe = subprocess.run(
            [ffmpeg_bin, "-f", "lavfi", "-i", "color=c=black:s=320x180:d=0.05", "-r", "30",
             "-c:v", "h264_videotoolbox", "-b:v", "1M", "-f", "null", os.devnull],
            capture_output=True, check=False, timeout=15,
        )
        return probe.returncode == 0
    except Exception:
        return False


def export_score_video(
    score_json_path: str,
    stem_dir: str,
    master_wav_path: str,
    out_mp4: str,
    mode: str = "auto",
    start_sec: float = 0.0,
    duration_sec: Optional[float] = None,
    fps: Optional[int] = None,
    width: Optional[int] = None,
    height: Optional[int] = None,
    dimensions: Optional[Union[str, Sequence[int]]] = None,
    fit: str = "contain",
    max_size_mb: Optional[float] = None,
    icon_path: Optional[str] = None,
    preview_png: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Render a synchronized ArtCraft SoundCraft + Live 3-Staff Sheet Music MP4 video.

    Args:
        score_json_path: Compiled `score.json`.
        stem_dir: Directory containing rendered WAV stems.
        master_wav_path: Master stereo 48 kHz WAV file.
        out_mp4: Destination `.mp4` path.
        mode: `"auto"` (picks portrait/landscape to match custom dimensions, or portrait by default),
              `"portrait"` (1080x1920 9:16 Reels), or `"landscape"` (2868x1320 flagship ultrawide).
        start_sec: Clip start offset in seconds (default 0.0).
        duration_sec: Clip length in seconds (default: full remaining song duration).
        fps: Video frame rate (default: 60 for portrait, 30 for landscape).
        width / height: Optional custom pixel dimensions (even integers; providing only one scales proportionally).
        dimensions: Optional custom dimensions string (`"1920x1080"`, `"1080x1350"`), `(w, h)` tuple,
                    or preset name (`"reel"`, `"iphone18-ultra"`, `"1080p"`, `"4k"`, `"square"`, `"4:5"`, `"cinema"`).
        fit: Scaling behavior when target aspect ratio differs from the base studio canvas:
             `"contain"` (default, zero distortion with seamless dark studio padding),
             `"cover"` (fill frame via center crop), or `"stretch"`.
        max_size_mb: Optional target maximum MP4 size in MB (triggers 2-pass libx264 compression).
        icon_path: Optional PNG icon path for the SoundCraft header.
        preview_png: Optional path to also save a midpoint verification frame at the exact output dimensions.
    """
    t0_wall = time.time()
    fit_norm = (fit or "contain").strip().lower()
    if fit_norm not in ("contain", "cover", "stretch"):
        raise ValueError("fit must be 'contain', 'cover', or 'stretch'")

    resolved_mode, out_w, out_h = parse_video_dimensions(
        dimensions=dimensions, width=width, height=height, mode=mode,
    )

    spec = load_json_bounded(score_json_path)
    if not isinstance(spec, dict):
        raise ValueError(f"Score JSON must be an object: {score_json_path}")

    sr = int(spec.get("sample_rate", 48000))
    if not (8000 <= sr <= 384000):
        raise ValueError(f"Invalid sample_rate in score: {sr}")
    if len(spec.get("tracks", [])) > MAX_SCORE_TRACKS:
        raise ValueError(f"Score exceeds maximum track count ({MAX_SCORE_TRACKS}).")
    song_total_sec = float(spec.get("total_seconds", spec.get("total_samples", sr * 4) / float(sr)))
    if not math.isfinite(song_total_sec) or song_total_sec <= 0.0:
        raise ValueError(f"Invalid total_seconds in score: {song_total_sec}")
    if not math.isfinite(float(start_sec)):
        raise ValueError(f"start_sec must be finite (got {start_sec}).")
    if duration_sec is not None and not math.isfinite(float(duration_sec)):
        raise ValueError(f"duration_sec must be finite (got {duration_sec}).")
    start_s = max(0.0, min(max(0.0, song_total_sec - 0.5), float(start_sec)))
    dur_s = min(song_total_sec - start_s, float(duration_sec)) if duration_sec else (song_total_sec - start_s)
    dur_s = max(0.5, dur_s)

    fps_i = int(fps or (60 if resolved_mode == "portrait" else 30))
    if not (1 <= fps_i <= MAX_VIDEO_FPS):
        raise ValueError(f"Video fps must be in [1, {MAX_VIDEO_FPS}] (got {fps_i}).")
    total_frames = max(1, int(round(dur_s * fps_i)))

    is_port = (resolved_mode == "portrait")
    base_w, base_h = (1080, 1920) if is_port else (2868, 1320)

    # Build clean internal coordinate space at native design resolution, then scale with `fit` if custom WxH
    W, H = base_w, base_h
    fonts = _get_fonts(1.0)

    segments = spec.get("segments") or [{
        "name": _sanitize_text(spec.get("title", "Movement I")),
        "start_bar": 0, "num_bars": max(1, int(round(song_total_sec / 2.0))),
        "bpm": 120.0, "key": "C major", "start_sec": 0.0, "end_sec": song_total_sec,
    }]
    key_changes = sorted(spec.get("key_changes") or [], key=lambda k: float(k.get("sec", 0.0)))
    default_key = segments[0].get("key") or "D minor"
    title_clean = _sanitize_text(spec.get("title", "Angelic Concerto Symphony"))

    # Layout coordinates
    if is_port:
        WIN_X0, WIN_X1 = 18, 1062
        HDR_X0, HDR_X1 = 28, 304
        ARR_X0, ARR_X1 = 306, 1052
        PX_PER_SEC = 86.0
        PLAYHEAD_OFFSET_PX = 216
        SCORE_HDR_Y0, SCORE_HDR_Y1 = 286, 324
        SCORE_Y0, SCORE_Y1 = 324, 856
        SCORE_CLEF_W = 86
        RULER_Y0, RULER_Y1 = 864, 916
        TRACKS_Y0, ROW_H, MAX_TRACKS = 918, 60, 9
        CONSOLE_Y0, CONSOLE_Y1 = 1470, 1654
        staff_defs = [
            {"title": "MELODY", "subtitle": "Soloists / Lead", "clef": "treble", "ref_diat": _pitch_to_diatonic("E", 4), "y_bottom": 152, "step_px": 9.0},
            {"title": "HARMONY", "subtitle": "Harp / Piano / Horns", "clef": "treble", "ref_diat": _pitch_to_diatonic("E", 4), "y_bottom": 318, "step_px": 9.0},
            {"title": "BASS", "subtitle": "Cello / Bass / Organ", "clef": "bass", "ref_diat": _pitch_to_diatonic("G", 2), "y_bottom": 476, "step_px": 9.0},
        ]
    else:
        WIN_X0, WIN_X1 = 16, 2852
        HDR_X0, HDR_X1 = 28, 320
        ARR_X0, ARR_X1 = 322, 2238
        PX_PER_SEC = 108.0
        PLAYHEAD_OFFSET_PX = 420
        SCORE_HDR_Y0, SCORE_HDR_Y1 = 154, 190
        SCORE_Y0, SCORE_Y1 = 190, 664
        SCORE_CLEF_W = 98
        RULER_Y0, RULER_Y1 = 674, 724
        TRACKS_Y0, ROW_H, MAX_TRACKS = 726, 51, 11
        RACK_X0, RACK_X1 = 2254, 2840
        SPEC_Y0, SPEC_Y1 = 154, 514
        BUS_Y0, BUS_Y1 = 528, 1002
        INFO_Y0, INFO_Y1 = 1016, 1287
        staff_defs = [
            {"title": "MELODY & SOLOISTS", "subtitle": "Lead / Solo Voices", "clef": "treble", "ref_diat": _pitch_to_diatonic("E", 4), "y_bottom": 134, "step_px": 8.2},
            {"title": "HARP, PIANO & HORNS", "subtitle": "Harmony & Arpeggios", "clef": "treble", "ref_diat": _pitch_to_diatonic("E", 4), "y_bottom": 284, "step_px": 8.2},
            {"title": "CELLO, ORGAN & BASS", "subtitle": "Low Strings & Bass", "clef": "bass", "ref_diat": _pitch_to_diatonic("G", 2), "y_bottom": 424, "step_px": 8.2},
        ]

    ARR_W = ARR_X1 - ARR_X0
    PLAYHEAD_X = ARR_X0 + PLAYHEAD_OFFSET_PX
    SCORE_H = SCORE_Y1 - SCORE_Y0

    track_meta = _select_featured_tracks(spec, stem_dir, start_s, dur_s, MAX_TRACKS)
    num_tracks = len(track_meta)
    TRACKS_Y1 = TRACKS_Y0 + max(1, num_tracks) * ROW_H

    # Precompute scrolling canvas window
    pad_before = 5.0
    pad_after = 18.0
    strip_t0 = start_s - pad_before
    strip_t1 = start_s + dur_s + pad_after
    strip_w = max(ARR_W + 64, int(round((strip_t1 - strip_t0) * PX_PER_SEC)))
    if strip_w > MAX_STRIP_WIDTH:
        raise ValueError(
            f"Scrolling score canvas width ({strip_w}px) exceeds maximum allowed ({MAX_STRIP_WIDTH}px); "
            "export a shorter clip using --start / --duration."
        )

    s_win0 = int(round(start_s * sr))
    n_win_samp = int(round(dur_s * sr))

    # 1. Master audio telemetry + 48-band FFT
    m_info = sf.info(master_wav_path)
    if m_info.frames <= 0 or m_info.frames > MAX_SCORE_TOTAL_SAMPLES:
        raise ValueError(f"Master WAV frame count out of bounds ({m_info.frames}): {master_wav_path}")
    if not (1 <= m_info.channels <= MAX_SAMPLE_CHANNELS):
        raise ValueError(f"Master WAV channel count out of bounds ({m_info.channels}): {master_wav_path}")
    m_aud, _ = sf.read(master_wav_path, start=min(s_win0, max(0, m_info.frames - 1)), stop=min(m_info.frames, s_win0 + n_win_samp), dtype="float32")
    if m_aud.ndim == 1:
        m_aud = np.stack([m_aud, m_aud], axis=1)
    elif m_aud.shape[1] > 2:
        m_aud = m_aud[:, :2]
    if len(m_aud) < n_win_samp:
        m_aud = np.pad(m_aud, ((0, n_win_samp - len(m_aud)), (0, 0)))
    else:
        m_aud = m_aud[:n_win_samp]

    spf = sr / float(fps_i)
    m_rms_l = np.zeros(total_frames, dtype=np.float32)
    m_rms_r = np.zeros(total_frames, dtype=np.float32)
    m_pk_l = np.zeros(total_frames, dtype=np.float32)
    m_pk_r = np.zeros(total_frames, dtype=np.float32)

    n_fft = 4096
    hann = np.hanning(n_fft).astype(np.float32)
    freqs = np.fft.rfftfreq(n_fft, d=1.0 / sr)
    edges = np.geomspace(32.0, 15500.0, 49)
    band_bins = []
    for bi in range(48):
        idx = np.where((freqs >= edges[bi]) & (freqs < edges[bi + 1]))[0]
        if len(idx) == 0:
            idx = np.array([int(np.argmin(np.abs(freqs - 0.5 * (edges[bi] + edges[bi + 1]))))])
        band_bins.append(idx)

    spec_raw = np.zeros((total_frames, 48), dtype=np.float32)
    mono_m = 0.5 * (m_aud[:, 0] + m_aud[:, 1])
    for fi in range(total_frames):
        a = int(round(fi * spf))
        b = min(len(m_aud), a + max(1, int(round(spf * 1.25))))
        seg_a = m_aud[a:b]
        if len(seg_a) > 0:
            m_rms_l[fi] = _db_to_norm(20.0 * math.log10(float(np.sqrt(np.mean(seg_a[:, 0] ** 2))) + 1e-9), -48.0, -4.0)
            m_rms_r[fi] = _db_to_norm(20.0 * math.log10(float(np.sqrt(np.mean(seg_a[:, 1] ** 2))) + 1e-9), -48.0, -4.0)
            m_pk_l[fi] = _db_to_norm(20.0 * math.log10(float(np.max(np.abs(seg_a[:, 0]))) + 1e-9), -48.0, -0.5)
            m_pk_r[fi] = _db_to_norm(20.0 * math.log10(float(np.max(np.abs(seg_a[:, 1]))) + 1e-9), -48.0, -0.5)
        c0 = max(0, a - n_fft // 2)
        chunk = mono_m[c0:c0 + n_fft]
        if len(chunk) < n_fft:
            chunk = np.pad(chunk, (0, n_fft - len(chunk)))
        mag = np.abs(np.fft.rfft(chunk * hann)) / (n_fft * 0.25)
        for bi, idx in enumerate(band_bins):
            tilt = 1.0 + 0.045 * bi
            spec_raw[fi, bi] = _db_to_norm(20.0 * math.log10(float(np.sqrt(np.mean(mag[idx] ** 2)) * tilt) + 1e-9), -64.0, -10.0)

    m_rms_l = _smooth_env(m_rms_l)
    m_rms_r = _smooth_env(m_rms_r)
    m_pk_l = _peak_hold(m_pk_l)
    m_pk_r = _peak_hold(m_pk_r)
    spec_smooth = np.zeros_like(spec_raw)
    spec_peaks = np.zeros_like(spec_raw)
    for bi in range(48):
        spec_smooth[:, bi] = _smooth_env(spec_raw[:, bi], 0.56, 0.20)
        spec_peaks[:, bi] = _peak_hold(spec_smooth[:, bi], 12, 0.020)

    # 2. Bus console telemetry across all stems
    bus_strip = BUS_STRIP_ALL[1:] if is_port else BUS_STRIP_ALL
    bus_energy = {b[1]: np.zeros(total_frames, dtype=np.float32) for b in bus_strip if b[1] != "__MASTER__"}
    for t in spec.get("tracks", []):
        bname = _resolve_console_bus(t, bus_energy)
        if bname is None:
            continue
        p = safe_child_path(stem_dir, safe_stem_filename(t["filename"]), allow_abs_within_base=False)
        if not os.path.isfile(p):
            continue
        si_f = sf.info(p)
        if si_f.frames <= 0 or si_f.frames > MAX_SCORE_TOTAL_SAMPLES or not (1 <= si_f.channels <= MAX_SAMPLE_CHANNELS):
            continue
        aud, _ = sf.read(p, start=min(s_win0, max(0, si_f.frames - 1)), stop=min(si_f.frames, s_win0 + n_win_samp), dtype="float32")
        if aud.ndim == 1:
            aud = np.stack([aud, aud], axis=1)
        elif aud.shape[1] > 2:
            aud = aud[:, :2]
        if len(aud) < n_win_samp:
            aud = np.pad(aud, ((0, n_win_samp - len(aud)), (0, 0)))
        else:
            aud = aud[:n_win_samp]
        raw_fdb = float(t.get("fader_db", 0.0))
        safe_fdb = max(-96.0, min(24.0, raw_fdb)) if math.isfinite(raw_fdb) else 0.0
        f_sq = (10.0 ** (safe_fdb / 20.0)) ** 2
        for fi in range(total_frames):
            a = int(round(fi * spf))
            b = min(len(aud), a + max(1, int(round(spf))))
            if b > a:
                bus_energy[bname][fi] += float(np.mean(aud[a:b] ** 2)) * f_sq

    bus_vu, bus_pk = {}, {}
    for short, bname, _ in bus_strip:
        if bname == "__MASTER__":
            comb = 0.5 * (m_rms_l + m_rms_r)
            bus_vu[short] = comb
            bus_pk[short] = np.maximum(m_pk_l, m_pk_r)
        else:
            db = 10.0 * np.log10(bus_energy[bname] + 1e-12)
            norm = np.clip((db - (-54.0)) / ((-10.0) - (-54.0)), 0.0, 1.0).astype(np.float32)
            sm = _smooth_env(norm)
            bus_vu[short] = sm
            bus_pk[short] = _peak_hold(sm)

    # 3. Pre-render 3-staff engraved scrolling score canvas
    score_img = Image.new("RGB", (strip_w, SCORE_H), (252, 249, 242))
    sdraw = ImageDraw.Draw(score_img)
    for st in staff_defs:
        for ln in range(5):
            ly = st["y_bottom"] - ln * 2.0 * st["step_px"]
            sdraw.line([(0, ly), (strip_w, ly)], fill=(96, 98, 108), width=2)

    top_sy = staff_defs[0]["y_bottom"] - 8.0 * staff_defs[0]["step_px"]
    bot_sy = staff_defs[-1]["y_bottom"]
    seg_starts = [float(s["start_sec"]) for s in segments]

    def bpm_at(sec: float) -> float:
        idx = max(0, bisect.bisect_right(seg_starts, sec) - 1)
        return float(segments[idx]["bpm"])

    total_seg_bars = 0
    for seg_i, seg in enumerate(segments):
        bpm = float(seg["bpm"])
        if not math.isfinite(bpm) or bpm <= 0.0:
            raise ValueError(f"Invalid segment BPM in score: {bpm}")
        nb = int(seg["num_bars"])
        if nb < 0 or (total_seg_bars + nb) > MAX_VIDEO_BARS:
            raise ValueError(f"Score exceeds maximum allowed bar count ({MAX_VIDEO_BARS}) for video export.")
        total_seg_bars += nb
        bar_sec = 240.0 / bpm
        for bi in range(nb):
            t_bar = float(seg["start_sec"]) + bi * bar_sec
            if strip_t0 - 1.0 <= t_bar <= strip_t1 + 1.0:
                x = int(round((t_bar - strip_t0) * PX_PER_SEC))
                if 0 <= x < strip_w:
                    bar_num = int(seg["start_bar"]) + bi + 1
                    if bi == 0:
                        if seg_i > 0:
                            sdraw.line([(x - 5, top_sy), (x - 5, bot_sy)], fill=(38, 42, 54), width=2)
                        sdraw.line([(x, top_sy), (x, bot_sy)], fill=(196, 114, 16), width=3)
                        fnw, _ = _key_fifths_at(t_bar + 0.1, key_changes, default_key)
                        for st in staff_defs:
                            _draw_key_sig(sdraw, x + 8, st["y_bottom"], st["step_px"], st["clef"], fnw, fonts["acc"])
                        sdraw.text((x + 8, 6), f"{_sanitize_text(seg['name'])} ({int(bpm)} BPM, {seg.get('key', '')})", fill=(154, 78, 14), font=fonts["score_m"])
                    else:
                        sdraw.line([(x, top_sy), (x, bot_sy)], fill=(164, 162, 156), width=1)
                        sdraw.text((x + 5, 8), str(bar_num), fill=(122, 120, 118), font=fonts["score_m"])

    score_notes: List[Dict[str, Any]] = []
    per_staff_raw: Dict[int, List[Tuple[float, float, int, int]]] = {0: [], 1: [], 2: []}
    for t in spec.get("tracks", []):
        for n in t.get("notes", []):
            s0_n, s1_n, midi, vel = int(n[0]), int(n[1]), int(n[2]), int(n[3])
            t0_s, t1_s = s0_n / float(sr), s1_n / float(sr)
            if t1_s < strip_t0 or t0_s > strip_t1:
                continue
            st_i = _assign_staff_for_track(t, midi)
            if st_i is not None:
                per_staff_raw[st_i].append((t0_s, t1_s, midi, vel))

    for st_idx, st in enumerate(staff_defs):
        evs = sorted(per_staff_raw[st_idx], key=lambda e: (e[0], e[2]))
        deduped = []
        for ev in evs:
            if any(abs(ev[0] - d[0]) < 0.055 and ev[2] == d[2] for d in deduped[-14:]):
                continue
            deduped.append(ev)
        yb, sp, ref_d = st["y_bottom"], st["step_px"], st["ref_diat"]
        for t0_s, t1_s, midi, vel in deduped:
            fifths, _ = _key_fifths_at(t0_s, key_changes, default_key)
            step, alter, octave = _midi_to_pitch(midi, fifths)
            diat_off = _pitch_to_diatonic(step, octave) - ref_d
            if diat_off < -4:
                diat_off += ((-4 - diat_off + 6) // 7) * 7
            elif diat_off > 11:
                diat_off -= ((diat_off - 11 + 6) // 7) * 7
            y_note = yb - diat_off * sp
            x_note = int(round((t0_s - strip_t0) * PX_PER_SEC))
            dur_n = max(0.08, t1_s - t0_s)
            dur_px = int(round(dur_n * PX_PER_SEC))
            dur_beats = dur_n * (bpm_at(t0_s) / 60.0)
            is_hollow = dur_beats >= 1.75
            has_stem = dur_beats < 3.45
            n_flags = 0 if dur_beats >= 0.80 else (1 if dur_beats >= 0.42 else 2)
            key_acc = _key_accidental_map(fifths)
            acc_sym = {1: "\u266f", -1: "\u266d", 0: "\u266e"}.get(alter, "") if alter != key_acc[step] else ""
            _draw_note(sdraw, x_note, dur_px, y_note, yb, sp, diat_off, is_hollow, has_stem, n_flags, (32, 36, 48), None, acc_sym, fonts["acc"])
            score_notes.append({
                "st_idx": st_idx, "t0": t0_s, "t1": min(t1_s, t0_s + 3.2),
                "x_strip": x_note, "dur_px": dur_px, "y_note": y_note, "y_bottom": yb,
                "step_px": sp, "diat_off": diat_off, "is_hollow": is_hollow, "has_stem": has_stem,
                "n_flags": n_flags, "acc_sym": acc_sym, "pitch_name": _format_pitch(midi, fifths), "midi": midi,
            })

    score_notes.sort(key=lambda n: n["t0"])
    note_t0s = [n["t0"] for n in score_notes]
    score_canvas = np.array(score_img, dtype=np.uint8)

    # Pre-render fixed clef overlays for all keys (-6..+6)
    used_fifths = {_key_fifths_at(0.0, key_changes, default_key)[0]} | {_parse_key(kc.get("key"))[0] for kc in key_changes}
    clef_overlays = {}
    for fv in used_fifths:
        cimg = Image.new("RGB", (SCORE_CLEF_W, SCORE_H), (247, 243, 234))
        cdraw = ImageDraw.Draw(cimg)
        cdraw.line([(SCORE_CLEF_W - 1, 0), (SCORE_CLEF_W - 1, SCORE_H)], fill=(216, 210, 196), width=2)
        for st in staff_defs:
            for ln in range(5):
                ly = st["y_bottom"] - ln * 2.0 * st["step_px"]
                cdraw.line([(0, ly), (SCORE_CLEF_W - 1, ly)], fill=(96, 98, 108), width=2)
            _draw_clef(cdraw, 28, st["y_bottom"], st["step_px"], st["clef"])
            _draw_key_sig(cdraw, 52, st["y_bottom"], st["step_px"], st["clef"], fv, fonts["acc"])
        clef_overlays[fv] = np.array(cimg, dtype=np.uint8)

    # 4. Pre-render SoundCraft multitrack waveforms & per-track VU telemetry
    strip_h = max(1, num_tracks) * ROW_H
    wf_canvas = np.zeros((strip_h, strip_w, 3), dtype=np.uint8)
    wf_canvas[:, :] = (16, 20, 29)
    track_vu_l = np.zeros((num_tracks, total_frames), dtype=np.float32)
    track_vu_r = np.zeros((num_tracks, total_frames), dtype=np.float32)
    track_pk = np.zeros((num_tracks, total_frames), dtype=np.float32)

    s_strip0 = max(0, int(round(strip_t0 * sr)))
    s_strip1 = int(round(strip_t1 * sr))
    for ti, tm in enumerate(track_meta):
        rgb = tm["color"]
        p = safe_child_path(stem_dir, safe_stem_filename(tm["filename"]), allow_abs_within_base=False)
        si_f = sf.info(p)
        if si_f.frames <= 0 or si_f.frames > MAX_SCORE_TOTAL_SAMPLES or not (1 <= si_f.channels <= MAX_SAMPLE_CHANNELS):
            continue
        rd_start = max(0, min(si_f.frames - 1, s_strip0))
        rd_stop = max(rd_start + 1, min(si_f.frames, s_strip1))
        aud, _ = sf.read(p, start=rd_start, stop=rd_stop, dtype="float32")
        if aud.ndim == 1:
            aud = np.stack([aud, aud], axis=1)
        elif aud.shape[1] > 2:
            aud = aud[:, :2]
        disp_peak = max(0.05, float(np.percentile(np.abs(aud), 99.8)))

        y0, y1 = ti * ROW_H, (ti + 1) * ROW_H
        clip_y0, clip_y1 = y0 + 3, y1 - 3
        mid_y = (clip_y0 + clip_y1) // 2
        half_h = (clip_y1 - clip_y0) // 2 - 2

        bg_clip = np.array([int(16 + rgb[0] * 0.14), int(20 + rgb[1] * 0.14), int(29 + rgb[2] * 0.14)], dtype=np.uint8)
        top_bar = np.array([int(rgb[0] * 0.78), int(rgb[1] * 0.78), int(rgb[2] * 0.78)], dtype=np.uint8)
        wf_col = np.array([min(255, int(rgb[0] * 0.96 + 18)), min(255, int(rgb[1] * 0.96 + 18)), min(255, int(rgb[2] * 0.96 + 18))], dtype=np.uint8)
        core_col = np.array([min(255, int(rgb[0] * 0.65 + 90)), min(255, int(rgb[1] * 0.65 + 90)), min(255, int(rgb[2] * 0.65 + 90))], dtype=np.uint8)

        x_aud0 = max(0, int(round((rd_start / float(sr) - strip_t0) * PX_PER_SEC)))
        x_aud1 = min(strip_w, int(round((rd_stop / float(sr) - strip_t0) * PX_PER_SEC)))
        aw = max(1, x_aud1 - x_aud0)
        wf_canvas[clip_y0:clip_y1, x_aud0:x_aud1] = (wf_canvas[clip_y0:clip_y1, x_aud0:x_aud1].astype(np.float32) * 0.35 + bg_clip.astype(np.float32) * 0.65).astype(np.uint8)
        wf_canvas[clip_y0:clip_y0 + 2, x_aud0:x_aud1] = top_bar
        wf_canvas[y1 - 1:y1, :] = (11, 14, 20)

        mono = 0.5 * (aud[:, 0] + aud[:, 1])
        spp_i = max(1, len(mono) // aw)
        cols = min(aw, len(mono) // spp_i)
        if cols > 0:
            trm = mono[:cols * spp_i].reshape(cols, spp_i)
            pk_arr = np.clip(np.max(np.abs(trm), axis=1) / disp_peak, 0.0, 1.0)
            rms_arr = np.clip(np.sqrt(np.mean(trm ** 2, axis=1)) / (disp_peak * 0.72), 0.0, 1.0)
            for px_i in np.where(pk_arr >= 0.015)[0]:
                xg = x_aud0 + int(px_i)
                hp = max(1, int(round((float(pk_arr[px_i]) ** 0.82) * half_h)))
                hr = max(1, int(round((float(rms_arr[px_i]) ** 0.85) * half_h * 0.78)))
                wf_canvas[mid_y - hp:mid_y + hp + 1, xg] = wf_col
                wf_canvas[mid_y - hr:mid_y + hr + 1, xg] = core_col

        # Per-frame VU levels
        win_a, _ = sf.read(p, start=min(s_win0, max(0, si_f.frames - 1)), stop=min(si_f.frames, s_win0 + n_win_samp), dtype="float32")
        if win_a.ndim == 1:
            win_a = np.stack([win_a, win_a], axis=1)
        if len(win_a) < n_win_samp:
            win_a = np.pad(win_a, ((0, n_win_samp - len(win_a)), (0, 0)))
        raw_l = np.zeros(total_frames, dtype=np.float32)
        raw_r = np.zeros(total_frames, dtype=np.float32)
        for fi in range(total_frames):
            a = int(round(fi * spf))
            b = min(len(win_a), a + max(1, int(round(spf * 1.4))))
            if b > a:
                raw_l[fi] = _db_to_norm(20.0 * math.log10(float(np.sqrt(np.mean(win_a[a:b, 0] ** 2))) + 1e-9), -54.0, -8.0)
                raw_r[fi] = _db_to_norm(20.0 * math.log10(float(np.sqrt(np.mean(win_a[a:b, 1] ** 2))) + 1e-9), -54.0, -8.0)
        track_vu_l[ti] = _smooth_env(raw_l)
        track_vu_r[ti] = _smooth_env(raw_r)
        track_pk[ti] = _peak_hold(np.maximum(track_vu_l[ti], track_vu_r[ti]))

    # 5. Ruler strip
    ruler_h = RULER_Y1 - RULER_Y0
    ruler_img = Image.new("RGB", (strip_w, ruler_h), (20, 25, 36))
    rdraw = ImageDraw.Draw(ruler_img)
    rdraw.line([(0, 24), (strip_w, 24)], fill=(38, 47, 66), width=1)
    total_seg_bars = 0
    for seg_i, seg in enumerate(segments):
        bpm = float(seg["bpm"])
        if not math.isfinite(bpm) or bpm <= 0.0:
            raise ValueError(f"Invalid segment BPM in score: {bpm}")
        nb = int(seg["num_bars"])
        if nb < 0 or (total_seg_bars + nb) > MAX_VIDEO_BARS:
            raise ValueError(f"Score exceeds maximum allowed bar count ({MAX_VIDEO_BARS}) for video export.")
        total_seg_bars += nb
        bar_sec = 240.0 / bpm
        for bi in range(nb):
            t_bar = float(seg["start_sec"]) + bi * bar_sec
            if strip_t0 - 2.0 <= t_bar <= strip_t1 + 2.0:
                x = int(round((t_bar - strip_t0) * PX_PER_SEC))
                if 0 <= x < strip_w:
                    rdraw.line([(x, 26), (x, ruler_h - 1)], fill=(96, 114, 144), width=1)
                    rdraw.text((x + 5, 28), str(int(seg["start_bar"]) + bi + 1), fill=(166, 182, 210), font=fonts["ruler"])
        xm = int(round((float(seg["start_sec"]) - strip_t0) * PX_PER_SEC))
        if 0 <= xm < strip_w:
            bcol = MOVEMENT_THEMES[seg_i % len(MOVEMENT_THEMES)]["accent"]
            lbl = _sanitize_text(seg["name"])[:30]
            mb = rdraw.textbbox((0, 0), lbl, font=fonts["marker"])
            rdraw.polygon([(xm, 3), (xm + 10, 11), (xm, 19)], fill=bcol)
            rdraw.rounded_rectangle([xm + 12, 2, xm + 30 + (mb[2] - mb[0]), 21], radius=4, fill=(30, 38, 56), outline=bcol, width=1)
            rdraw.text((xm + 20, 3), lbl, fill=(244, 248, 255), font=fonts["marker"])
    ruler_canvas = np.array(ruler_img, dtype=np.uint8)

    # 6. Build Static Studio Backdrop
    with tempfile.TemporaryDirectory() as tmp_icon_dir:
        ic_png = _extract_soundcraft_icon(tmp_icon_dir, icon_path)
        bg_img = Image.new("RGB", (W, H), (10, 13, 20))
        bdraw = ImageDraw.Draw(bg_img)

        if is_port:
            bdraw.rounded_rectangle([WIN_X0, 72, WIN_X1, 1666], radius=22, fill=(18, 22, 32), outline=(44, 54, 74), width=2)
            bdraw.rounded_rectangle([WIN_X0 + 2, 74, WIN_X1 - 2, 132], radius=20, fill=(24, 30, 43))
            bdraw.rectangle([WIN_X0 + 2, 112, WIN_X1 - 2, 132], fill=(24, 30, 43))
            for cx, col in [(46, (255, 95, 86)), (68, (255, 189, 46)), (90, (39, 201, 63))]:
                bdraw.ellipse([cx - 6, 97, cx + 6, 109], fill=col)
            if ic_png:
                with Image.open(ic_png) as raw_ic:
                    if raw_ic.width > MAX_ICON_DIM or raw_ic.height > MAX_ICON_DIM:
                        raise ValueError(f"Icon image exceeds max dimensions ({MAX_ICON_DIM}px): {raw_ic.size}")
                    ic = raw_ic.convert("RGBA").resize((36, 36), Image.LANCZOS)
                bg_img.paste(ic, (112, 85), ic)
            bdraw.text((158, 88), "ArtCraft SoundCraft", fill=(242, 246, 255), font=fonts["brand"])
            bdraw.rounded_rectangle([814, 87, 1046, 119], radius=14, fill=(18, 42, 40), outline=(46, 198, 152), width=1)
            bdraw.ellipse([828, 98, 838, 108], fill=(54, 232, 164))
            bdraw.text((846, 95), "48kHz · LIVE SCORE", fill=(162, 245, 214), font=fonts["pill"])
            bdraw.rounded_rectangle([28, 140, 1052, 194], radius=12, fill=(22, 28, 42), outline=(42, 54, 78), width=1)
            bdraw.rounded_rectangle([28, 202, 1052, 276], radius=12, fill=(15, 19, 28), outline=(40, 50, 70), width=1)
            bdraw.rounded_rectangle([100, 218, 158, 260], radius=8, fill=(22, 74, 56), outline=(56, 232, 164), width=2)
            bdraw.polygon([(121, 228), (121, 250), (141, 239)], fill=(104, 255, 192))
            bdraw.rounded_rectangle([288, 210, 774, 268], radius=10, fill=(9, 13, 20), outline=(42, 62, 88), width=1)
            bdraw.text((304, 214), "TIMECODE", fill=(86, 128, 162), font=fonts["lcd_lbl"])
            bdraw.text((502, 214), "BAR · BEAT", fill=(86, 128, 162), font=fonts["lcd_lbl"])
            bdraw.text((662, 214), "TEMPO", fill=(86, 128, 162), font=fonts["lcd_lbl"])
            bdraw.rounded_rectangle([788, 210, 1038, 268], radius=10, fill=(11, 15, 23), outline=(40, 52, 72), width=1)
            bdraw.text((800, 214), "MASTER OUT", fill=(118, 154, 192), font=fonts["lcd_lbl"])
            bdraw.rounded_rectangle([28, CONSOLE_Y0, 628, CONSOLE_Y1], radius=12, fill=(13, 17, 25), outline=(40, 52, 74), width=1)
            bdraw.text((44, CONSOLE_Y0 + 10), "MASTER SPECTRUM (48-BAND FFT)", fill=(132, 168, 208), font=fonts["panel"])
            bdraw.rounded_rectangle([642, CONSOLE_Y0, 1052, CONSOLE_Y1], radius=12, fill=(13, 17, 25), outline=(40, 52, 74), width=1)
            bdraw.text((658, CONSOLE_Y0 + 10), "SYMPHONIC BUS CONSOLE", fill=(132, 168, 208), font=fonts["panel"])
            for bi, (short, _, col) in enumerate(bus_strip):
                bx = 660 + bi * 47
                bdraw.rectangle([bx, CONSOLE_Y0 + 38, bx + 28, CONSOLE_Y1 - 34], fill=(18, 23, 34), outline=(32, 40, 56), width=1)
                bdraw.rectangle([bx, CONSOLE_Y0 + 38, bx + 28, CONSOLE_Y0 + 42], fill=col)
                bdraw.text((bx + 2, CONSOLE_Y1 - 24), short[:4], fill=(178, 192, 218), font=fonts["panel_xs"])
            tb = bdraw.textbbox((0, 0), title_clean[:46], font=fonts["foot_t"])
            bdraw.text(((W - (tb[2] - tb[0])) // 2, 1682), title_clean[:46], fill=(240, 245, 255), font=fonts["foot_t"])
            sub_f = "Live Sheet Music + ArtCraft SoundCraft"
            sb = bdraw.textbbox((0, 0), sub_f, font=fonts["foot_s"])
            bdraw.text(((W - (sb[2] - sb[0])) // 2, 1720), sub_f, fill=(136, 158, 194), font=fonts["foot_s"])
        else:
            bdraw.rounded_rectangle([WIN_X0, 12, WIN_X1, 1304], radius=18, fill=(17, 21, 31), outline=(44, 54, 74), width=2)
            bdraw.rounded_rectangle([WIN_X0 + 2, 14, WIN_X1 - 2, 68], radius=16, fill=(23, 29, 42))
            bdraw.rectangle([WIN_X0 + 2, 50, WIN_X1 - 2, 68], fill=(23, 29, 42))
            for cx, col in [(44, (255, 95, 86)), (66, (255, 189, 46)), (88, (39, 201, 63))]:
                bdraw.ellipse([cx - 6, 35, cx + 6, 47], fill=col)
            if ic_png:
                with Image.open(ic_png) as raw_ic:
                    if raw_ic.width > MAX_ICON_DIM or raw_ic.height > MAX_ICON_DIM:
                        raise ValueError(f"Icon image exceeds max dimensions ({MAX_ICON_DIM}px): {raw_ic.size}")
                    ic = raw_ic.convert("RGBA").resize((36, 36), Image.LANCZOS)
                bg_img.paste(ic, (110, 23), ic)
            bdraw.text((156, 25), "ArtCraft SoundCraft", fill=(244, 248, 255), font=fonts["brand"])
            bdraw.text((414, 33), title_clean[:36], fill=(142, 160, 192), font=fonts["session"])
            bdraw.rounded_rectangle([840, 25, 2530, 57], radius=8, fill=(13, 17, 26), outline=(42, 54, 76), width=1)
            bdraw.rounded_rectangle([2548, 25, 2838, 57], radius=14, fill=(18, 42, 40), outline=(46, 198, 152), width=1)
            bdraw.ellipse([2562, 36, 2572, 46], fill=(54, 232, 164))
            bdraw.text((2580, 33), "48kHz · 24b · LIVE SCORE", fill=(162, 245, 214), font=fonts["pill"])
            bdraw.rounded_rectangle([28, 76, 1090, 144], radius=12, fill=(21, 27, 40), outline=(44, 58, 82), width=1)
            bdraw.rounded_rectangle([1106, 76, 2238, 144], radius=12, fill=(15, 19, 28), outline=(40, 50, 70), width=1)
            bdraw.rounded_rectangle([1178, 90, 1238, 130], radius=8, fill=(22, 74, 56), outline=(56, 232, 164), width=2)
            bdraw.polygon([(1200, 99), (1200, 121), (1220, 110)], fill=(104, 255, 192))
            bdraw.rounded_rectangle([1368, 83, 2224, 137], radius=10, fill=(9, 13, 20), outline=(42, 62, 88), width=1)
            bdraw.text((1388, 86), "TIMECODE", fill=(86, 128, 162), font=fonts["lcd_lbl"])
            bdraw.text((1604, 86), "BAR · BEAT", fill=(86, 128, 162), font=fonts["lcd_lbl"])
            bdraw.text((1804, 86), "TEMPO", fill=(86, 128, 162), font=fonts["lcd_lbl"])
            bdraw.text((1968, 86), "ACTIVE KEY", fill=(86, 128, 162), font=fonts["lcd_lbl"])
            bdraw.rounded_rectangle([RACK_X0, 76, RACK_X1, 144], radius=12, fill=(13, 17, 25), outline=(40, 52, 74), width=1)
            bdraw.text((RACK_X0 + 16, 82), "MASTER STEREO OUTPUT", fill=(124, 160, 198), font=fonts["lcd_lbl"])
            bdraw.rounded_rectangle([RACK_X0, SPEC_Y0, RACK_X1, SPEC_Y1], radius=12, fill=(13, 17, 25), outline=(40, 52, 74), width=1)
            bdraw.text((RACK_X0 + 18, SPEC_Y0 + 14), "MASTER SPECTRUM (48-BAND FFT)", fill=(136, 172, 212), font=fonts["panel"])
            bdraw.rounded_rectangle([RACK_X0, BUS_Y0, RACK_X1, BUS_Y1], radius=12, fill=(13, 17, 25), outline=(40, 52, 74), width=1)
            bdraw.text((RACK_X0 + 18, BUS_Y0 + 14), "9-CHANNEL SYMPHONIC BUS CONSOLE", fill=(136, 172, 212), font=fonts["panel"])
            for bi, (short, _, col) in enumerate(bus_strip):
                bx = RACK_X0 + 22 + bi * 61
                bdraw.rectangle([bx, BUS_Y0 + 48, bx + 42, BUS_Y1 - 40], fill=(18, 23, 34), outline=(34, 43, 60), width=1)
                bdraw.rectangle([bx, BUS_Y0 + 48, bx + 42, BUS_Y0 + 54], fill=col)
                bdraw.text((bx + 6, BUS_Y1 - 30), short, fill=(188, 202, 226), font=fonts["panel_xs"])
            bdraw.rounded_rectangle([RACK_X0, INFO_Y0, RACK_X1, INFO_Y1], radius=12, fill=(13, 17, 25), outline=(40, 52, 74), width=1)
            bdraw.text((RACK_X0 + 18, INFO_Y0 + 20), title_clean[:38], fill=(244, 248, 255), font=fonts["info_t"])
            bdraw.text((RACK_X0 + 18, INFO_Y0 + 58), "Angelic Concerto x ArtCraft SoundCraft", fill=(136, 168, 210), font=fonts["info_b"])
            bdraw.text((RACK_X0 + 18, INFO_Y0 + 88), f"{len(spec.get('tracks', []))} Real Studio Stems | 48 kHz / 24-bit", fill=(168, 190, 218), font=fonts["panel"])

        # Shared score header, left staff cards, and multitrack header rows
        bdraw.rectangle([HDR_X0, SCORE_HDR_Y0, ARR_X1, SCORE_HDR_Y1], fill=(23, 30, 44))
        bdraw.text((40, SCORE_HDR_Y0 + 10), "LIVE 3-STAFF ENGRAVED ORCHESTRAL SCORE", fill=(244, 214, 124), font=fonts["panel"])
        bdraw.rectangle([HDR_X0, SCORE_Y0, HDR_X1, SCORE_Y1], fill=(242, 237, 226))
        for idx, st in enumerate(staff_defs):
            cy = SCORE_Y0 + st["y_bottom"] - 4.0 * st["step_px"]
            bdraw.text((HDR_X0 + 18, cy - 28), st["title"], fill=(26, 30, 40), font=fonts["score_t"])
            bdraw.text((HDR_X0 + 18, cy - 6), st["subtitle"], fill=(96, 98, 110), font=fonts["score_s"])

        bdraw.rectangle([HDR_X0, RULER_Y0, HDR_X1, RULER_Y1], fill=(22, 28, 40))
        bdraw.text((40, RULER_Y0 + 10), "SOUNDCRAFT STEMS", fill=(152, 174, 208), font=fonts["panel"])
        for ti, tm in enumerate(track_meta):
            y0 = TRACKS_Y0 + ti * ROW_H
            y1 = y0 + ROW_H
            col = tm["color"]
            bdraw.rectangle([HDR_X0, y0, HDR_X1, y1 - 1], fill=(23, 28, 39) if ti % 2 == 0 else (20, 25, 35))
            bdraw.rectangle([HDR_X0, y0 + 2, HDR_X0 + 7, y1 - 3], fill=col)
            bdraw.text((HDR_X0 + 15, y0 + 6), tm["label"][:24], fill=(234, 240, 250), font=fonts["trk"])
            bdraw.rounded_rectangle([HDR_X0 + 15, y0 + 28, HDR_X0 + 68, y0 + 45], radius=4, fill=(16, 20, 30), outline=(44, 56, 76), width=1)
            bdraw.text((HDR_X0 + 21, y0 + 30), tm["bus_short"], fill=col, font=fonts["trk_sm"])

        base_arr = np.array(bg_img, dtype=np.uint8)

    def time_to_bar(sec: float):
        for seg_i, seg in enumerate(segments):
            if sec < float(seg["end_sec"]) - 1e-6 or seg_i == len(segments) - 1:
                rel = max(0.0, sec - float(seg["start_sec"]))
                beats = rel * (float(seg["bpm"]) / 60.0)
                return seg_i, int(seg["start_bar"]) + int(beats // 4.0) + 1, int(beats % 4.0) + 1, int((beats % 1.0) * 4.0) + 1, seg
        seg = segments[-1]
        return len(segments) - 1, int(seg["start_bar"]) + int(seg["num_bars"]), 1, 1, seg

    def render_frame(fi: int) -> np.ndarray:
        t_song = start_s + fi / float(fps_i)
        seg_i, bar_num, beat_num, sub_num, seg = time_to_bar(t_song)
        theme = MOVEMENT_THEMES[seg_i % len(MOVEMENT_THEMES)]
        accent = theme["accent"]
        fifths_now, key_now = _key_fifths_at(t_song, key_changes, default_key)

        frame = base_arr.copy()
        x_src = int(round((t_song - strip_t0) * PX_PER_SEC)) - PLAYHEAD_OFFSET_PX
        x_src = max(0, min(wf_canvas.shape[1] - ARR_W, x_src))

        score_view = score_canvas[:, x_src:x_src + ARR_W].copy()
        score_view[:, 0:SCORE_CLEF_W] = clef_overlays.get(fifths_now, next(iter(clef_overlays.values())))

        frame[RULER_Y0:RULER_Y1, ARR_X0:ARR_X1] = ruler_canvas[:, x_src:x_src + ARR_W]
        if num_tracks > 0:
            frame[TRACKS_Y0:TRACKS_Y1, ARR_X0:ARR_X1] = wf_canvas[:, x_src:x_src + ARR_W]
            frame[TRACKS_Y0:TRACKS_Y1, ARR_X0:PLAYHEAD_X] = (frame[TRACKS_Y0:TRACKS_Y1, ARR_X0:PLAYHEAD_X].astype(np.float32) * 0.85).astype(np.uint8)

        # Track VU meters
        vu_x0, vu_x1 = HDR_X0 + 78, HDR_X1 - 10
        vu_w = vu_x1 - vu_x0
        for ti in range(num_tracks):
            y0 = TRACKS_Y0 + ti * ROW_H
            vl, vr, vp = float(track_vu_l[ti, fi]), float(track_vu_r[ti, fi]), float(track_pk[ti, fi])
            wl, wr = int(round(vl * vu_w)), int(round(vr * vu_w))
            if wl > 0:
                frame[y0 + 30:y0 + 36, vu_x0:vu_x0 + wl] = _meter_color(vl)
            if wr > 0:
                frame[y0 + 38:y0 + 44, vu_x0:vu_x0 + wr] = _meter_color(vr)
            if vp > 0.04:
                px_pk = min(vu_x1 - 2, vu_x0 + int(round(vp * vu_w)))
                frame[y0 + 30:y0 + 44, px_pk:px_pk + 2] = (238, 245, 255)

        # Active note glow via O(log N) lookup
        lo_i = bisect.bisect_left(note_t0s, t_song - 3.3)
        hi_i = bisect.bisect_right(note_t0s, t_song)
        active_by_staff: Dict[int, List[Dict[str, Any]]] = {0: [], 1: [], 2: []}
        score_pil = Image.fromarray(score_view)
        sdraw_f = ImageDraw.Draw(score_pil)
        for ni in range(lo_i, hi_i):
            n = score_notes[ni]
            if n["t0"] <= t_song <= n["t1"]:
                active_by_staff[n["st_idx"]].append(n)
                lx = n["x_strip"] - x_src
                if SCORE_CLEF_W + 4 <= lx <= ARR_W - 8:
                    act_c = theme["staff_c"][n["st_idx"]]
                    glow_c = (min(255, int(act_c[0] * 0.42 + 154)), min(255, int(act_c[1] * 0.42 + 154)), min(255, int(act_c[2] * 0.42 + 154)))
                    _draw_note(sdraw_f, lx, n["dur_px"], n["y_note"], n["y_bottom"], n["step_px"], n["diat_off"], n["is_hollow"], n["has_stem"], n["n_flags"], act_c, glow_c, n["acc_sym"], fonts["acc"])
        frame[SCORE_Y0:SCORE_Y1, ARR_X0:ARR_X1] = np.array(score_pil, dtype=np.uint8)

        # Spectrum & Bus console meters
        if is_port:
            spec_yb, spec_mh = CONSOLE_Y1 - 28, 114
            for bi in range(48):
                bh = int(round(float(spec_smooth[fi, bi]) * spec_mh))
                bx0 = 42 + bi * 12
                if bh > 0:
                    frame[spec_yb - bh:spec_yb, bx0:bx0 + 9] = accent
            by_t, by_b = CONSOLE_Y0 + 44, CONSOLE_Y1 - 36
            for bi, (short, _, col) in enumerate(bus_strip):
                bx = 660 + bi * 47
                bh = int(round(float(bus_vu[short][fi]) * (by_b - by_t)))
                if bh > 0:
                    frame[by_b - bh:by_b, bx + 4:bx + 24] = col
            mx0, mx1 = 816, 1026
            mw = mx1 - mx0
            frame[236:244, mx0:mx0 + int(float(m_rms_l[fi]) * mw)] = _meter_color(float(m_rms_l[fi]))
            frame[252:260, mx0:mx0 + int(float(m_rms_r[fi]) * mw)] = _meter_color(float(m_rms_r[fi]))
        else:
            px0, px1 = 840, 2530
            prog_x = px0 + int(round((t_song / max(0.1, song_total_sec)) * (px1 - px0)))
            if prog_x > px0:
                frame[52:56, px0:min(px1, prog_x)] = accent
            spec_yb, spec_mh = SPEC_Y1 - 34, 278
            for bi in range(48):
                bh = int(round(float(spec_smooth[fi, bi]) * spec_mh))
                ix0 = int(RACK_X0 + 18 + bi * 11.5)
                if bh > 0:
                    frame[spec_yb - bh:spec_yb, ix0:ix0 + 8] = accent
            by_t, by_b = BUS_Y0 + 58, BUS_Y1 - 44
            for bi, (short, _, col) in enumerate(bus_strip):
                bx = RACK_X0 + 22 + bi * 61
                bh = int(round(float(bus_vu[short][fi]) * (by_b - by_t)))
                if bh > 0:
                    frame[by_b - bh:by_b, bx + 6:bx + 36] = col
            mx0, mx1 = RACK_X0 + 36, RACK_X1 - 18
            mw = mx1 - mx0
            frame[103:112, mx0:mx0 + int(float(m_rms_l[fi]) * mw)] = _meter_color(float(m_rms_l[fi]))
            frame[121:130, mx0:mx0 + int(float(m_rms_r[fi]) * mw)] = _meter_color(float(m_rms_r[fi]))

        # Playhead beam across Score + Ruler + Stems
        frame[SCORE_Y0:SCORE_Y1, PLAYHEAD_X:PLAYHEAD_X + 2] = accent
        frame[RULER_Y0:TRACKS_Y1, PLAYHEAD_X:PLAYHEAD_X + 2] = (248, 252, 255)

        # Dirty-rect PIL text: Movement Banner + LCD + Live Pitch Pills
        mins, secs = int(t_song // 60), t_song % 60.0
        tc_txt = f"{mins:02d}:{secs:05.2f}"
        bar_txt = f"{bar_num:03d}.{beat_num}.{sub_num}"
        if is_port:
            top_c = Image.fromarray(frame[140:276, 28:1052])
            td = ImageDraw.Draw(top_c)
            td.rounded_rectangle([0, 0, 1023, 54], radius=12, fill=(22, 28, 42), outline=accent, width=1)
            td.text((24, 12), _sanitize_text(seg["name"])[:38], fill=(244, 248, 255), font=fonts["mvt"])
            td.text((276, 89), tc_txt, fill=(102, 246, 206), font=fonts["lcd"])
            td.text((474, 89), bar_txt, fill=(244, 212, 118), font=fonts["lcd"])
            td.text((634, 89), f"{int(seg['bpm'])}", fill=(238, 244, 255), font=fonts["lcd"])
            frame[140:276, 28:1052] = np.array(top_c, dtype=np.uint8)
        else:
            top_c = Image.fromarray(frame[76:144, 28:2238])
            td = ImageDraw.Draw(top_c)
            td.rounded_rectangle([0, 0, 1062, 67], radius=12, fill=(21, 27, 40), outline=accent, width=1)
            td.text((34, 18), _sanitize_text(seg["name"])[:44], fill=(244, 248, 255), font=fonts["mvt"])
            td.text((1360, 24), tc_txt, fill=(102, 246, 206), font=fonts["lcd"])
            td.text((1576, 24), bar_txt, fill=(244, 212, 118), font=fonts["lcd"])
            td.text((1776, 24), f"{int(seg['bpm']):3d}", fill=(238, 244, 255), font=fonts["lcd"])
            td.text((1940, 28), key_now, fill=accent, font=fonts["mvt_sub"])
            frame[76:144, 28:2238] = np.array(top_c, dtype=np.uint8)

        left_c = Image.fromarray(frame[SCORE_Y0:SCORE_Y1, HDR_X0:HDR_X1])
        ld = ImageDraw.Draw(left_c)
        for st_idx, st in enumerate(staff_defs):
            cy = st["y_bottom"] - 4.0 * st["step_px"]
            pill_c = theme["staff_c"][st_idx]
            ld.rectangle([0, cy - 36, 7, cy + 36], fill=pill_c)
            seen = []
            for e in sorted(active_by_staff[st_idx], key=lambda x: -x["midi"]):
                if e["pitch_name"] not in seen:
                    seen.append(e["pitch_name"])
            if seen:
                txt = " ".join(seen[:3])
                ld.rounded_rectangle([18, cy + 14, min(HDR_X1 - HDR_X0 - 12, 210), cy + 38], radius=6, fill=pill_c)
                ld.text((25, cy + 18), txt, fill=(255, 255, 255), font=fonts["note_tag"])
        frame[SCORE_Y0:SCORE_Y1, HDR_X0:HDR_X1] = np.array(left_c, dtype=np.uint8)

        return frame

    # 7. Pipe raw frames to ffmpeg + mux exact studio WAV slice
    ff = _find_ffmpeg()
    if not isinstance(out_mp4, str) or "\x00" in out_mp4 or not isinstance(master_wav_path, str) or "\x00" in master_wav_path:
        raise ValueError("Video and master WAV paths must be valid strings without NUL bytes.")
    abs_out_mp4 = os.path.abspath(out_mp4)
    abs_master_wav = os.path.abspath(master_wav_path)
    os.makedirs(os.path.dirname(abs_out_mp4), exist_ok=True)
    if max_size_mb is not None:
        if not math.isfinite(float(max_size_mb)) or float(max_size_mb) <= 0.0:
            raise ValueError(f"max_size_mb must be positive and finite (got {max_size_mb}).")
    need_compress = (max_size_mb is not None and float(max_size_mb) > 0.0)
    raw_target = abs_out_mp4
    tmp_dir_obj = None
    try:
        if need_compress:
            tmp_dir_obj = tempfile.TemporaryDirectory()
            raw_target = os.path.abspath(os.path.join(tmp_dir_obj.name, "stage1.mp4"))

        use_vt = (not is_port) and (out_w <= 4096 and out_h <= 4096) and _supports_videotoolbox(ff)
        h264_level = "5.2" if (out_w * out_h * fps_i > 250_000_000 or out_w > 3840 or out_h > 2160) else "5.1"
        v_enc = (
            ["-c:v", "h264_videotoolbox", "-profile:v", "high", "-level", h264_level, "-b:v", "7500k", "-maxrate", "12000k", "-bufsize", "16000k"]
            if use_vt
            else ["-c:v", "libx264", "-profile:v", "high", "-level", h264_level, "-crf", "18", "-preset", "fast"]
        )
        scale_expr = _build_scale_filter(W, H, out_w, out_h, fit_norm)
        vf_args = ["-vf", scale_expr] if scale_expr else []
        af_args = []
        if start_s > 0.01 or (start_s + dur_s) < (song_total_sec - 0.05):
            fade_out = min(0.85, dur_s * 0.25)
            af_args = ["-af", f"afade=t=in:st=0:d=0.04,afade=t=out:st={max(0.0, dur_s - fade_out):.2f}:d={fade_out:.2f}"]

        cmd = [
            ff, "-y",
            "-protocol_whitelist", "pipe,fd",
            "-f", "rawvideo", "-vcodec", "rawvideo", "-s", f"{W}x{H}", "-pix_fmt", "rgb24", "-r", str(fps_i), "-i", "-",
            "-protocol_whitelist", "file",
            "-ss", f"{start_s:.3f}", "-t", f"{dur_s:.3f}", "-i", abs_master_wav,
            "-map", "0:v:0", "-map", "1:a:0",
        ] + vf_args + af_args + v_enc + [
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-ac", "2",
            "-movflags", "+faststart", "-shortest", raw_target,
        ]

        mid_fi = total_frames // 2
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
        try:
            for fi in range(total_frames):
                fr = render_frame(fi)
                if preview_png and fi == mid_fi:
                    os.makedirs(os.path.dirname(os.path.abspath(preview_png)), exist_ok=True)
                    _resize_preview_image(Image.fromarray(fr), out_w, out_h, fit_norm).save(preview_png)
                proc.stdin.write(fr.tobytes())
        finally:
            if proc.stdin:
                try:
                    proc.stdin.close()
                except Exception:
                    pass
            try:
                rc = proc.wait(timeout=120)
            except subprocess.TimeoutExpired:
                proc.terminate()
                try:
                    rc = proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    rc = proc.wait(timeout=5)

        if rc != 0:
            raise RuntimeError(f"ffmpeg video export failed with exit code {rc}")

        comp_info = None
        if need_compress:
            if os.path.getsize(raw_target) > float(max_size_mb) * 1_000_000.0:
                comp_info = compress_video_to_limit(raw_target, abs_out_mp4, max_size_mb=float(max_size_mb))
            else:
                shutil.move(raw_target, abs_out_mp4)
    finally:
        if tmp_dir_obj is not None:
            tmp_dir_obj.cleanup()

    size_bytes = os.path.getsize(abs_out_mp4)
    print(f"Exported {resolved_mode} live-score video ({out_w}x{out_h}, fit={fit_norm} @ {fps_i}fps, {dur_s:.1f}s, {size_bytes / 1_000_000.0:.2f} MB) -> {abs_out_mp4}")
    return {
        "path": abs_out_mp4,
        "mode": resolved_mode,
        "width": out_w,
        "height": out_h,
        "fit": fit_norm,
        "fps": fps_i,
        "start_sec": start_s,
        "duration_sec": dur_s,
        "frames": total_frames,
        "engraved_notes": len(score_notes),
        "size_bytes": size_bytes,
        "size_mb": round(size_bytes / 1_000_000.0, 2),
        "compressed": comp_info is not None,
        "elapsed_sec": round(time.time() - t0_wall, 2),
        "preview_png": os.path.abspath(preview_png) if preview_png else None,
    }
