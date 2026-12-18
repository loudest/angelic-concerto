"""Autonomous CLI harness for Angelic Concerto."""

import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys

from .agent import AngelicMaestroAgent
from .qc import analyze_master
from .renderer import render_score
from .sheet_music import export_sheet_music
from .soundcraft_bridge import build_and_bounce_session, encode_mp3, open_session_in_soundcraft
from .symphony_size import scale_score_for_symphony_size
from .validator import load_json_bounded, safe_child_path
from .video_export import export_score_video

_BUNDLED_PRESET_NAME_RE = re.compile(r"^[A-Za-z0-9_-]+(?:\.py)?$")


def _repo_root() -> str:
    return os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def _load_preset_module(preset_name_or_path: str, allow_external: bool = False):
    if not isinstance(preset_name_or_path, str) or not preset_name_or_path.strip() or "\x00" in preset_name_or_path:
        raise ValueError(f"Invalid preset specifier: {preset_name_or_path!r}")
    presets_dir = os.path.realpath(os.path.join(_repo_root(), "presets"))
    raw = preset_name_or_path.strip()

    if _BUNDLED_PRESET_NAME_RE.fullmatch(raw):
        name = raw[:-3] if raw.endswith(".py") else raw
        path = safe_child_path(presets_dir, f"{name}.py", allow_abs_within_base=False)
    else:
        resolved = os.path.realpath(raw)
        in_presets = False
        try:
            in_presets = os.path.commonpath([presets_dir, resolved]) == presets_dir
        except ValueError:
            in_presets = False
        if not in_presets and not allow_external:
            raise PermissionError(
                f"Refusing to execute external Python preset outside '{presets_dir}': {raw!r}. "
                "Pass --allow-external-preset to explicitly opt in."
            )
        path = resolved

    if not path.lower().endswith(".py"):
        raise ValueError(f"Preset path must be a .py Python file: {path!r}")
    if not os.path.isfile(path):
        raise FileNotFoundError(f"Preset not found: {path}")
    spec = importlib.util.spec_from_file_location("angelic_preset", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Unable to load preset module: {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="angelic-concerto",
        description="Autonomous AI orchestration harness for generating realistic concert grand symphonies.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_bld = sub.add_parser("build-engine", help="Compile the native Rust, Go, and/or C++20 multi-desk SFZ DSP engine.")
    p_bld.add_argument("--backend", default="auto", choices=["auto", "rust", "go", "cpp", "all"], help="Native DSP engine backend to compile (default: auto builds available toolchains; runtime prefers rust > go > cpp).")

    p_setup = sub.add_parser("setup-sso", help="Download Sonatina Symphonic Orchestra (CC/open WAV/SFZ library).")
    p_setup.add_argument("--dir", default=None, help="Target sample directory (default: ./samples/sso).")

    p_comp = sub.add_parser("compose", help="Generate a score JSON from a compositional preset.")
    p_comp.add_argument("--preset", default="chronicles_of_the_mana_tree", help="Preset name or path to Python script.")
    p_comp.add_argument("--allow-external-preset", action="store_true", help="Explicitly allow executing a preset Python script located outside presets/.")
    p_comp.add_argument("--out", required=True, help="Output score JSON path.")
    p_comp.add_argument("--symphony-size", default=None, help="Orchestra size: small (35), medium (65), large (100), x-large (200), or integer 16..200.")

    p_ren = sub.add_parser("render", help="Render all orchestral stems via the native Rust/Go/C++20 SFZ engine + 5-tier hall IR.")
    p_ren.add_argument("--score", required=True, help="Input score JSON path.")
    p_ren.add_argument("--out-dir", required=True, help="Output directory for 48 kHz / 24-bit WAV stems.")
    p_ren.add_argument("--sso-dir", default=None, help="Path to Sonatina Symphonic Orchestra directory.")
    p_ren.add_argument("--only", nargs="*", default=None, help="Optional subset of stem filenames to re-render.")
    p_ren.add_argument("--workers", type=int, default=8, help="Parallel CPU render threads.")
    p_ren.add_argument("--backend", default=None, choices=["auto", "rust", "go", "cpp"], help="Native DSP engine backend override (auto prefers rust > go > cpp; or set ANGELIC_ENGINE_BACKEND).")
    p_ren.add_argument("--symphony-size", default=None, help="Optional orchestra size scaling override: small (35), medium (65), large (100), x-large (200), or integer 16..200.")

    p_mix = sub.add_parser("mix", help="Assemble multi-bus console in ArtCraft SoundCraft and bounce 48k/24b master.")
    p_mix.add_argument("--score", required=True, help="Input score JSON path.")
    p_mix.add_argument("--stems", required=True, help="Directory of rendered WAV stems.")
    p_mix.add_argument("--session", required=True, help="Output .scraft session path.")
    p_mix.add_argument("--wav", required=True, help="Output master WAV path.")
    p_mix.add_argument("--mp3", default=None, help="Optional 320 kbps MP3 output path.")
    p_mix.add_argument("--soundcraft-bin", default=None, help="Override SoundCraft executable path.")
    p_mix.add_argument("--open", action="store_true", help="Open the resulting .scraft session in SoundCraft GUI.")

    p_qc = sub.add_parser("qc", help="Run acoustic/mastering verification and generate waveform/spectrogram PNG.")
    p_qc.add_argument("--wav", required=True, help="Master WAV path.")
    p_qc.add_argument("--score", default=None, help="Optional score JSON for movement boundaries.")
    p_qc.add_argument("--png", default=None, help="Optional PNG output path.")

    p_sh = sub.add_parser("sheet", help="Export a score JSON as orchestral sheet music (MusicXML, MXL, PDF, MIDI).")
    p_sh.add_argument("--score", required=True, help="Input score JSON path.")
    p_sh.add_argument("--out-dir", required=True, help="Output directory for exported sheet music files.")
    p_sh.add_argument("--prefix", default=None, help="Optional output filename prefix.")
    p_sh.add_argument("--formats", nargs="+", default=["musicxml", "mxl", "pdf", "mid"], choices=["musicxml", "mxl", "pdf", "mid"], help="Output sheet music formats.")
    p_sh.add_argument("--layout", default="full", choices=["full", "condensed", "piano"], help="MusicXML/MXL score layout (default: full orchestral score).")
    p_sh.add_argument("--pdf-layout", default="condensed", choices=["full", "condensed", "piano"], help="Engraved PDF score layout (default: condensed concert score).")
    p_sh.add_argument("--page-size", default=None, help="Optional custom PDF page size preset (letter, a4, a4-landscape, a3, tabloid, concert, conductor, ipad) or WxH (e.g. 11x17, 9x12in, 210x297mm).")
    p_sh.add_argument("--page-width", type=float, default=None, help="Optional custom PDF page width in inches.")
    p_sh.add_argument("--page-height", type=float, default=None, help="Optional custom PDF page height in inches.")
    p_sh.add_argument("--preview-png", action="store_true", help="Also save page 1 of the engraved PDF as a PNG preview.")

    p_vid = sub.add_parser("video", help="Export a synchronized Live-Score + ArtCraft SoundCraft MP4 video (portrait, landscape, or custom dimensions).")
    p_vid.add_argument("--score", required=True, help="Input score JSON path.")
    p_vid.add_argument("--stems", required=True, help="Directory of rendered WAV stems.")
    p_vid.add_argument("--wav", required=True, help="Master stereo 48 kHz WAV path.")
    p_vid.add_argument("--out", required=True, help="Output MP4 video path.")
    p_vid.add_argument("--mode", default="auto", choices=["auto", "portrait", "landscape"], help="Video layout mode (default: auto matches custom dimensions, or portrait 1080x1920; landscape 2868x1320).")
    p_vid.add_argument("--dimensions", "--size", dest="dimensions", default=None, help="Custom output dimensions WxH (e.g. 1920x1080, 1080x1350, 1080x1080, 3840x2160) or preset (reel, iphone18-ultra, 1080p, 1440p, 4k, cinema, square, 4:5).")
    p_vid.add_argument("--start", type=float, default=0.0, help="Clip start time in seconds (default: 0.0).")
    p_vid.add_argument("--duration", type=float, default=None, help="Clip length in seconds (default: full remaining duration).")
    p_vid.add_argument("--fps", type=int, default=None, help="Frame rate override (default: 60 portrait, 30 landscape).")
    p_vid.add_argument("--width", type=int, default=None, help="Optional custom output video width (even integer; alone scales height proportionally).")
    p_vid.add_argument("--height", type=int, default=None, help="Optional custom output video height (even integer; alone scales width proportionally).")
    p_vid.add_argument("--fit", default="contain", choices=["contain", "cover", "stretch"], help="Aspect-ratio fit for custom dimensions (default: contain with dark studio padding; cover crops; stretch fills).")
    p_vid.add_argument("--max-size-mb", type=float, default=None, help="Optional max MP4 size in MB (runs 2-pass libx264 compression if exceeded).")
    p_vid.add_argument("--icon", default=None, help="Optional PNG icon path for the DAW header.")
    p_vid.add_argument("--preview-png", default=None, help="Optional path to save a midpoint verification PNG frame at exact output dimensions.")

    p_run = sub.add_parser("run", help="Run the full autonomous end-to-end pipeline: compose -> render -> mix -> qc -> mp3.")
    p_run.add_argument("--preset", default="chronicles_of_the_mana_tree", help="Preset name or script path.")
    p_run.add_argument("--allow-external-preset", action="store_true", help="Explicitly allow executing a preset Python script located outside presets/.")
    p_run.add_argument("--out-dir", default="output/chronicles_of_the_mana_tree", help="Output workspace directory.")
    p_run.add_argument("--sso-dir", default=None, help="Path to Sonatina Symphonic Orchestra directory.")
    p_run.add_argument("--backend", default=None, choices=["auto", "rust", "go", "cpp"], help="Native DSP engine backend override (auto prefers rust > go > cpp).")
    p_run.add_argument("--symphony-size", default=None, help="Orchestra size: small (35), medium (65), large (100), x-large (200), or integer 16..200.")
    p_run.add_argument("--sheet-music", action="store_true", help="Also export MusicXML, MXL, PDF, and MIDI sheet music.")
    p_run.add_argument("--open", action="store_true", help="Open finished .scraft in ArtCraft SoundCraft.")

    p_ag = sub.add_parser("agent", help="Run the Autonomous AI Maestro Agent from a natural-language brief.")
    p_ag.add_argument("brief", help="Natural-language musical brief (e.g., '5-minute nostalgic Chrono Trigger snow village symphony').")
    p_ag.add_argument("--provider", default="local", choices=["local", "gemini", "openai", "anthropic", "lmstudio"], help="LLM backend provider (default: local offline planner).")
    p_ag.add_argument("--model", default=None, help="Optional model override for the chosen provider.")
    p_ag.add_argument("--base-url", default=None, help="Optional base URL for OpenAI-compatible/LM Studio endpoints.")
    p_ag.add_argument("--out-dir", default="output/maestro_session", help="Output directory for blueprint, score, stems, master & QC.")
    p_ag.add_argument("--sso-dir", default=None, help="Path to Sonatina Symphonic Orchestra directory.")
    p_ag.add_argument("--soundcraft-bin", default=None, help="Override ArtCraft SoundCraft binary path.")
    p_ag.add_argument("--backend", default=None, choices=["auto", "rust", "go", "cpp"], help="Native DSP engine backend override (auto prefers rust > go > cpp).")
    p_ag.add_argument("--symphony-size", default=None, help="Orchestra size: small (35), medium (65), large (100), x-large (200), or integer 16..200.")
    p_ag.add_argument("--plan-only", action="store_true", help="Stop after planning, validating, and compiling score.json.")
    p_ag.add_argument("--skip-mix", action="store_true", help="Render stems but skip ArtCraft SoundCraft mixing.")
    p_ag.add_argument("--sheet-music", action="store_true", help="Export MusicXML, MXL, PDF, and MIDI sheet music alongside the score.")
    p_ag.add_argument("--max-qc-passes", type=int, default=2, help="Maximum closed-loop QC auto-polish iterations.")
    p_ag.add_argument("--open", action="store_true", help="Open finished .scraft in ArtCraft SoundCraft.")

    args = parser.parse_args(argv)

    if args.command == "build-engine":
        subprocess.run(["bash", os.path.join(_repo_root(), "engine", "build_engine.sh"), "--backend", args.backend], check=True)
    elif args.command == "setup-sso":
        cmd = ["bash", os.path.join(_repo_root(), "scripts", "setup_samples.sh")]
        if args.dir:
            cmd.append(args.dir)
        subprocess.run(cmd, check=True)
    elif args.command == "compose":
        mod = _load_preset_module(args.preset, allow_external=args.allow_external_preset)
        spec = mod.compose(args.out)
        if args.symphony_size is not None:
            spec = scale_score_for_symphony_size(spec, args.symphony_size)
            with open(args.out, "w", encoding="utf-8") as f:
                json.dump(spec, f)
    elif args.command == "render":
        render_score(
            args.score,
            out_dir=args.out_dir,
            sso_dir=args.sso_dir,
            only_tracks=args.only,
            max_workers=args.workers,
            backend=args.backend,
            symphony_size=args.symphony_size,
        )
    elif args.command == "mix":
        build_and_bounce_session(
            args.score, args.stems, args.session, args.wav,
            soundcraft_bin=args.soundcraft_bin,
            clear_cached_audio_files=True,
        )
        if args.mp3:
            spec_obj = load_json_bounded(args.score)
            spec_meta = spec_obj.get("metadata") if isinstance(spec_obj, dict) else None
            encode_mp3(args.wav, args.mp3, metadata=spec_meta)
        if args.open:
            open_session_in_soundcraft(args.session)
    elif args.command == "qc":
        analyze_master(args.wav, score_json_path=args.score, out_png=args.png)
    elif args.command == "sheet":
        export_sheet_music(
            args.score,
            out_dir=args.out_dir,
            prefix=args.prefix,
            formats=args.formats,
            layout=args.layout,
            pdf_layout=args.pdf_layout,
            preview_png=args.preview_png,
            page_size=args.page_size,
            page_width=args.page_width,
            page_height=args.page_height,
        )
    elif args.command == "video":
        export_score_video(
            score_json_path=args.score,
            stem_dir=args.stems,
            master_wav_path=args.wav,
            out_mp4=args.out,
            mode=args.mode,
            start_sec=args.start,
            duration_sec=args.duration,
            fps=args.fps,
            width=args.width,
            height=args.height,
            dimensions=args.dimensions,
            fit=args.fit,
            max_size_mb=args.max_size_mb,
            icon_path=args.icon,
            preview_png=args.preview_png,
        )
    elif args.command == "run":
        out = os.path.abspath(args.out_dir)
        os.makedirs(out, exist_ok=True)
        score_p = os.path.join(out, "score.json")
        stems_p = os.path.join(out, "stems")
        scraft_p = os.path.join(out, "master.scraft")
        wav_p = os.path.join(out, "master_48k24b.wav")
        mp3_p = os.path.join(out, "master_320k.mp3")
        png_p = os.path.join(out, "master_qc.png")
        mod = _load_preset_module(args.preset, allow_external=args.allow_external_preset)
        spec = mod.compose(score_p)
        if args.symphony_size is not None:
            spec = scale_score_for_symphony_size(spec, args.symphony_size)
            with open(score_p, "w", encoding="utf-8") as f:
                json.dump(spec, f)
        if args.sheet_music:
            export_sheet_music(score_p, out_dir=os.path.join(out, "sheet_music"))
        render_score(score_p, out_dir=stems_p, sso_dir=args.sso_dir, backend=args.backend)
        build_and_bounce_session(score_p, stems_p, scraft_p, wav_p, clear_cached_audio_files=True)
        analyze_master(wav_p, score_json_path=score_p, out_png=png_p)
        encode_mp3(wav_p, mp3_p, metadata=spec.get("metadata"))
        if args.open:
            open_session_in_soundcraft(scraft_p)
    elif args.command == "agent":
        maestro = AngelicMaestroAgent(
            provider=args.provider,
            model=args.model,
            base_url=args.base_url,
            sso_dir=args.sso_dir,
            soundcraft_bin=args.soundcraft_bin,
            engine_backend=args.backend,
            symphony_size=args.symphony_size,
        )
        report = maestro.run(
            brief=args.brief,
            out_dir=args.out_dir,
            render_audio=not args.plan_only,
            mix_soundcraft=not (args.plan_only or args.skip_mix),
            open_gui=args.open,
            max_qc_passes=args.max_qc_passes,
            export_sheet=args.sheet_music,
            symphony_size=args.symphony_size,
        )
        sz = report.get("symphony_size") or {}
        sz_lbl = f", {sz.get('musicians', 200)}-piece {sz.get('tier', 'x-large')}" if sz else ""
        print(f"Maestro completed '{report['title']}' ({report['duration_sec']:.1f}s, {report['track_count']} stems{sz_lbl}) -> {args.out_dir}")


if __name__ == "__main__":
    main()
