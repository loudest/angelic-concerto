"""Automated unit & integration tests for the Angelic Concerto harness."""

import json
import math
import os
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
from unittest import mock
import numpy as np
import soundfile as sf

from angelic_concerto.acoustics import apply_hall_convolution, build_concert_hall_irs
from angelic_concerto.agent import AngelicMaestroAgent, load_skill_context
from angelic_concerto.blueprint_compiler import compile_blueprint_to_score
from angelic_concerto.cli import main as cli_main
from angelic_concerto.composer import (
    ConductorMap,
    OrchTrack,
    VALID_ROLES,
    audit_score_collisions,
    place_expressive_melody,
    voice_lead_chord,
    write_score_project,
)
from angelic_concerto.qc import analyze_master, analyze_stem_separation
from angelic_concerto.renderer import (
    ENGINE_BACKEND_PRIORITY,
    _find_native_lib,
    get_engine_backend_info,
    get_native_lib,
    render_one_track,
)
from angelic_concerto.sfz_parser import parse_note, parse_sfz
from angelic_concerto.sheet_music import (
    MEASURE_DIVS,
    export_midi,
    export_musicxml,
    export_sheet_music,
    export_sheet_pdf,
    parse_pdf_page_size,
)
from angelic_concerto.symphony_size import (
    MAX_SYMPHONY_SIZE,
    MIN_SYMPHONY_SIZE,
    SYMPHONY_SIZE_PRESETS,
    build_symphony_profile,
    parse_symphony_size,
    scale_score_for_symphony_size,
)
from angelic_concerto.validator import evaluate_qc_gates, validate_blueprint, validate_score_payload
from angelic_concerto.video_export import (
    compress_video_to_limit,
    export_score_video,
    parse_video_dimensions,
)


class TestAngelicConcertoHarness(unittest.TestCase):
    def test_parse_note_scientific_pitch(self):
        self.assertEqual(parse_note("c4"), 60)
        self.assertEqual(parse_note("a4"), 69)
        self.assertEqual(parse_note("e2"), 40)
        self.assertEqual(parse_note("c#5"), 73)
        self.assertEqual(parse_note("021"), 21)

    def test_conductor_map_exact_duration(self):
        segs = [
            ("Intro", 0, 4, 80.0, 20.0),    # 12.0s
            ("Allegro", 4, 8, 120.0, 5.0),  # 16.0s
            ("Coda", 12, 2, 60.0, 15.0),    # 8.0s
        ]
        cm = ConductorMap(segs, sample_rate=48000)
        self.assertAlmostEqual(cm.total_seconds, 36.0, places=6)
        self.assertEqual(cm.total_samples, 36 * 48000)
        self.assertAlmostEqual(cm.beat_to_sec(16.0), 12.0, places=3)

    def test_sfz_parser_and_native_cpp_render_and_qc(self):
        """End-to-end integration test: synthetic SFZ + WAV -> C++20 multi-desk render -> 5-tier IR -> QC."""
        lib = get_native_lib(backend="cpp")
        self.assertGreaterEqual(lib.engine_cpp_standard(), 202002)
        cinfo = get_engine_backend_info(backend="cpp")
        self.assertEqual(cinfo["backend"], "cpp20")
        self.assertEqual(cinfo["backend_id"], 1)
        with tempfile.TemporaryDirectory() as tmp:
            sr = 48000
            t = np.arange(sr, dtype=np.float32) / float(sr)
            tone = 0.45 * np.sin(2.0 * math.pi * 440.0 * t).astype(np.float32)
            env = np.minimum(1.0, t / 0.02) * np.exp(-1.5 * t)
            stereo = np.stack([tone * env, tone * env], axis=1)
            wav_sample = os.path.join(tmp, "a4.wav")
            sf.write(wav_sample, stereo, sr, subtype="PCM_16")

            inc_path = os.path.join(tmp, "regions.sfz")
            with open(inc_path, "w") as f:
                f.write("<region> sample=a4.wav lokey=a3 hikey=a5 pitch_keycenter=a4\n")

            sfz_path = os.path.join(tmp, "test_inst.sfz")
            with open(sfz_path, "w") as f:
                f.write(
                    "#define $ATK 0.01\n"
                    "<control> set_cc1=110\n"
                    "<group> ampeg_attack=$ATK ampeg_release=0.25 cutoff=4500\n"
                    '#include "regions.sfz"\n'
                )

            regs, dcc1 = parse_sfz(sfz_path)
            self.assertEqual(len(regs), 1)
            self.assertEqual(dcc1, 110.0)
            self.assertEqual(regs[0]["pitch_keycenter"], 69)

            cm = ConductorMap([("Test Mvt", 0, 2, 120.0, 0.0)], sample_rate=sr)  # 4.0s
            tr = OrchTrack(
                cm, "test_stem.wav", [sfz_path], (48, 84),
                desks=3, pan=-0.2, pan_spread=0.15, vib_depth=12.0, hall_tier="front_strings", target_db=-3.0,
            )
            tr.note(69, 0.0, 1.5, 110)
            tr.note(72, 1.5, 1.5, 105)
            tr.swell(0.0, 4.0, 60, 120, 80)

            irs = build_concert_hall_irs(sr)
            self.assertIn("stage_spotlight", irs)
            self.assertIn("cathedral_loft", irs)

            out_dir = os.path.join(tmp, "stems")
            os.makedirs(out_dir, exist_ok=True)
            fname, peak_db, rms_db, _ = render_one_track(tr.to_dict(), cm.total_samples, sr, out_dir, irs, tmp)
            self.assertEqual(fname, "test_stem.wav")
            self.assertAlmostEqual(peak_db, -3.0, delta=0.25)
            self.assertGreater(rms_db, -35.0)

            stem_path = os.path.join(out_dir, fname)
            qc_png = os.path.join(tmp, "qc.png")
            stats = analyze_master(stem_path, out_png=qc_png)
            self.assertAlmostEqual(stats["duration_sec"], 4.0, places=3)
            self.assertEqual(stats["clips"], 0)
            self.assertFalse(stats["has_nan"])
            self.assertTrue(os.path.isfile(qc_png))

    def test_rust_go_cpp20_backend_priority_and_audio_parity(self):
        """Verify Rust > Go > C++20 auto priority, env selection, and 3-way audio parity."""
        self.assertEqual(ENGINE_BACKEND_PRIORITY, ("rust", "go", "cpp"))

        try:
            rinfo = get_engine_backend_info(backend="rust")
            ginfo = get_engine_backend_info(backend="go")
            cinfo = get_engine_backend_info(backend="cpp")
        except FileNotFoundError:
            self.skipTest("Not all three native backends (Rust, Go, C++20) are built on this machine")

        self.assertEqual((rinfo["backend"], rinfo["backend_id"]), ("rust", 2))
        self.assertEqual((ginfo["backend"], ginfo["backend_id"]), ("go", 3))
        self.assertEqual((cinfo["backend"], cinfo["backend_id"]), ("cpp20", 1))
        self.assertGreaterEqual(cinfo["cpp_standard"], 202002)

        # Verify auto preference order: Rust > Go > C++20
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("ANGELIC_ENGINE_BACKEND", None)
            auto_info = get_engine_backend_info(backend="auto")
            self.assertEqual(auto_info["backend"], "rust")

        # Simulate Rust absent -> auto must choose Go over C++20
        real_isfile = os.path.isfile
        with mock.patch("angelic_concerto.renderer.os.path.isfile", side_effect=lambda p: False if "rust" in p else real_isfile(p)):
            self.assertIn("liborchestra_engine_go", os.path.basename(_find_native_lib("auto")))

        # Simulate Rust & Go absent -> auto must fall back to C++20
        with mock.patch("angelic_concerto.renderer.os.path.isfile", side_effect=lambda p: False if ("rust" in p or "_go." in p) else real_isfile(p)):
            self.assertIn("liborchestra_engine_cpp", os.path.basename(_find_native_lib("auto")))

        # Verify env var & alias overrides
        with mock.patch.dict(os.environ, {"ANGELIC_ENGINE_BACKEND": "golang"}):
            env_info = get_engine_backend_info()
            self.assertEqual(env_info["backend"], "go")
            self.assertEqual(env_info["backend_id"], 3)

        with self.assertRaises(ValueError):
            get_native_lib(backend="fortran")

        # Verify 3-way audio parity: Rust vs Go vs C++20
        with tempfile.TemporaryDirectory() as tmp:
            sr = 48000
            t = np.arange(sr, dtype=np.float32) / float(sr)
            tone = 0.45 * np.sin(2.0 * math.pi * 440.0 * t).astype(np.float32)
            env = np.minimum(1.0, t / 0.02) * np.exp(-1.2 * t)
            stereo = np.stack([tone * env, tone * env * 0.96], axis=1)
            wav_sample = os.path.join(tmp, "a4.wav")
            sf.write(wav_sample, stereo, sr, subtype="PCM_16")

            sfz_path = os.path.join(tmp, "test_parity.sfz")
            with open(sfz_path, "w") as f:
                f.write(
                    "<control> set_cc1=105\n"
                    "<group> ampeg_attack=0.012 ampeg_release=0.22 cutoff=5200 fil_type=lpf_2p\n"
                    "<region> sample=a4.wav lokey=a3 hikey=a5 pitch_keycenter=a4 loop_mode=loop_continuous\n"
                )

            cm = ConductorMap([("Parity Mvt", 0, 2, 120.0, 0.0)], sample_rate=sr)
            tr = OrchTrack(
                cm, "parity_stem.wav", [sfz_path], (48, 84),
                desks=3, pan=-0.18, pan_spread=0.14, vib_depth=11.0, hall_tier="front_strings", target_db=-4.0,
            )
            tr.note(69, 0.0, 1.4, 108)
            tr.note(72, 1.5, 1.4, 96)
            tr.swell(0.0, 4.0, 64, 122, 82)

            irs = build_concert_hall_irs(sr)
            rendered = {}
            for be in ("rust", "go", "cpp"):
                bdir = os.path.join(tmp, f"{be}_out")
                os.makedirs(bdir, exist_ok=True)
                _, pk, rms, _ = render_one_track(tr.to_dict(), cm.total_samples, sr, bdir, irs, tmp, backend=be)
                wav_arr, _ = sf.read(os.path.join(bdir, "parity_stem.wav"), dtype="float32")
                rendered[be] = (wav_arr, pk, rms)

            ref_wav, ref_pk, ref_rms = rendered["rust"]
            for other in ("go", "cpp"):
                wav_o, pk_o, rms_o = rendered[other]
                self.assertEqual(ref_wav.shape, wav_o.shape)
                self.assertAlmostEqual(ref_pk, pk_o, delta=0.01)
                self.assertAlmostEqual(ref_rms, rms_o, delta=0.01)
                diff = np.abs(ref_wav - wav_o)
                max_diff = float(np.max(diff))
                rms_diff = float(np.sqrt(np.mean(diff ** 2)))
                self.assertLess(max_diff, 1e-4, f"Rust vs {other} max sample diff too high: {max_diff}")
                self.assertLess(rms_diff, 1e-5, f"Rust vs {other} RMS diff too high: {rms_diff}")

    def test_chronicles_preset_generation(self):
        """Verify flagship 7:00.000 Chronicles of the Mana Tree preset generates 38 valid tracks."""
        import importlib.util
        repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        preset_path = os.path.join(repo_root, "presets", "chronicles_of_the_mana_tree.py")
        spec = importlib.util.spec_from_file_location("chronicles_preset", preset_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        with tempfile.TemporaryDirectory() as tmp:
            out_json = os.path.join(tmp, "chronicles.json")
            payload = mod.compose(out_json)
            self.assertTrue(os.path.isfile(out_json))
            self.assertEqual(payload["total_samples"], 420 * 48000)
            self.assertEqual(len(payload["tracks"]), 38)
            self.assertTrue(all(len(t["notes"]) > 0 for t in payload["tracks"]))
            with open(out_json) as f:
                reloaded = json.load(f)
            self.assertEqual(len(reloaded["segments"]), 8)

    def test_aeterna_fantasia_ff200_preset_generation(self):
        """Verify 4:00.000 Aeterna Fantasia 200-Piece FF Symphony preset generates 36 valid tracks."""
        import importlib.util
        repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        preset_path = os.path.join(repo_root, "presets", "aeterna_fantasia_ff200.py")
        spec = importlib.util.spec_from_file_location("aeterna_preset", preset_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        with tempfile.TemporaryDirectory() as tmp:
            out_json = os.path.join(tmp, "aeterna.json")
            payload = mod.compose(out_json)
            self.assertTrue(os.path.isfile(out_json))
            self.assertEqual(payload["total_samples"], 240 * 48000)
            self.assertEqual(len(payload["tracks"]), 36)
            self.assertEqual(len(payload["bus_configs"]), 7)
            self.assertTrue(all(len(t["notes"]) > 0 for t in payload["tracks"]))

    def test_blueprint_validation_and_compilation(self):
        """Verify declarative blueprint validation rejects bad inputs and compiles valid blueprints cleanly."""
        bad_bp = {
            "title": "",
            "movements": [
                {"name": "Bad", "bars": 1, "bpm": 300, "style": "dubstep", "chords": ["Z9"], "melody": [[0.0, 120, -1.0]]}
            ],
        }
        errs = validate_blueprint(bad_bp)
        self.assertGreaterEqual(len(errs), 5)

        good_bp = {
            "title": "Echoes of the Starlight Spire",
            "album": "Test Suite",
            "genre": "Orchestral Soundtrack",
            "conductor_notes": "Three contrasting movements resolving into a serene concert-hall decay.",
            "movements": [
                {
                    "name": "I. Winter Prelude",
                    "bars": 4,
                    "bpm": 80,
                    "rubato_ms": 18,
                    "key": "D minor",
                    "transpose": 0,
                    "style": "pastoral",
                    "dynamics": 68,
                    "chords": ["i", "IV_dor", "bVI", "bVII"],
                    "melody": [[0.0, 74, 1.5], [1.5, 76, 0.5], [2.0, 77, 2.0]],
                },
                {
                    "name": "II. Storm of Destiny",
                    "bars": 4,
                    "bpm": 120,
                    "rubato_ms": 4,
                    "key": "E minor",
                    "transpose": 2,
                    "style": "battle",
                    "dynamics": 120,
                    "chords": ["i", "bII", "bVI", "V7"],
                },
                {
                    "name": "III. Quiet Dawn",
                    "bars": 4,
                    "bpm": 60,
                    "rubato_ms": 20,
                    "key": "D major",
                    "transpose": 0,
                    "style": "epilogue",
                    "dynamics": 64,
                    "chords": ["IMaj", "bVI", "bVII", "IMaj"],
                },
            ],
        }
        self.assertEqual(validate_blueprint(good_bp), [])

        with tempfile.TemporaryDirectory() as tmp:
            out_json = os.path.join(tmp, "compiled_score.json")
            score = compile_blueprint_to_score(good_bp, out_json)
            self.assertEqual(validate_score_payload(score), [])
            # 4 bars @ 80 BPM (12s) + 4 bars @ 120 BPM (8s) + 4 bars @ 60 BPM (16s) = 36.0s
            self.assertAlmostEqual(score["total_seconds"], 36.0, places=5)
            self.assertEqual(len(score["tracks"]), 27)
            self.assertGreater(sum(len(t["notes"]) for t in score["tracks"]), 200)

    def test_qc_gate_evaluator(self):
        """Verify evaluate_qc_gates passes clean concert masters and flags/corrects failing headroom & mud."""
        clean_qc = {
            "clips": 0,
            "has_nan": False,
            "tail_peak_db": -96.4,
            "crest_db": 13.8,
            "sections": [{"name": "I. Dawn", "corr": 0.42, "bands": {"low": 24.0}}],
        }
        clean_bounce = {"true_peak_db": -1.63, "lufs": -12.30}
        passed, findings, deltas = evaluate_qc_gates(clean_qc, clean_bounce)
        self.assertTrue(passed)
        self.assertEqual(findings, [])
        self.assertEqual(deltas, {})

        hot_qc = {
            "clips": 4,
            "has_nan": False,
            "tail_peak_db": -70.0,
            "crest_db": 8.4,
            "sections": [{"name": "V. Storm", "corr": 0.35, "bands": {"low": 51.2}}],
        }
        hot_bounce = {"true_peak_db": -0.35, "lufs": -9.40}
        passed2, findings2, deltas2 = evaluate_qc_gates(hot_qc, hot_bounce)
        self.assertFalse(passed2)
        self.assertTrue(any("FAIL:" in f for f in findings2))
        self.assertLess(deltas2.get("__all__", 0.0), 0.0)
        self.assertLess(deltas2.get("Low Strings Bus", 0.0), 0.0)
        self.assertLess(deltas2.get("Organ Choir Bus", 0.0), 0.0)

    def test_maestro_agent_local_plan_only_and_skill_loading(self):
        """Verify AngelicMaestroAgent loads all 6 skills + rules and completes deterministic plan-only run."""
        ctx = load_skill_context()
        for expected in (
            "Core Rules",
            "Skill: concert-orchestrator",
            "Skill: autonomous-maestro-agent",
            "Skill: jrpg-symphonic-composer",
            "Skill: acoustic-hall-engineer",
            "Skill: symphonic-mastering-qc",
            "Skill: sheet-music-and-video-export",
        ):
            self.assertIn(expected, ctx)

        with tempfile.TemporaryDirectory() as tmp:
            agent = AngelicMaestroAgent(provider="local")
            report = agent.run(
                brief="7-minute Chrono Trigger x Secret of Mana enchanted forest symphony",
                out_dir=tmp,
                render_audio=False,
            )
            self.assertEqual(report["provider"], "local")
            self.assertEqual(report["track_count"], 27)
            self.assertNotIn("Compose An Original", report["title"])
            self.assertAlmostEqual(report["duration_sec"], 420.0, places=3)
            for fname in ("blueprint.json", "score.json", "agent_session_report.json", "MAESTRO_NOTES.md"):
                self.assertTrue(os.path.isfile(os.path.join(tmp, fname)), f"Missing {fname}")

    def test_maestro_agent_closed_loop_qc_auto_polish_mocked(self):
        """Verify closed-loop QC critic triggers Pass 2 auto-polish with bus_deltas and fresh cache clear."""
        bounce_calls = []

        def fake_bounce(score_path, stems_dir, scraft_path, wav_path, soundcraft_bin=None, clear_cached_audio_files=False):
            bounce_calls.append({"clear_cached": clear_cached_audio_files, "score_path": score_path})
            with open(wav_path, "wb") as f:
                f.write(b"RIFF")
            if len(bounce_calls) == 1:
                return {"bounce": {"lufs": -9.8, "peak_db": -0.2, "true_peak_db": -0.3}, "health": {"healthy": True}}
            return {"bounce": {"lufs": -12.2, "peak_db": -1.7, "true_peak_db": -1.6}, "health": {"healthy": True}}

        qc_calls = [0]

        def fake_qc(wav_path, score_json_path=None, out_png=None):
            qc_calls[0] += 1
            if qc_calls[0] == 1:
                return {
                    "clips": 2, "has_nan": False, "tail_peak_db": -80.0, "crest_db": 9.0,
                    "sections": [{"name": "Climax", "corr": 0.4, "bands": {"low": 48.0}}],
                }
            return {
                "clips": 0, "has_nan": False, "tail_peak_db": -92.0, "crest_db": 13.4,
                "sections": [{"name": "Climax", "corr": 0.44, "bands": {"low": 28.0}}],
            }

        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch("angelic_concerto.agent.render_score") as m_ren, \
                 mock.patch("angelic_concerto.agent.build_and_bounce_session", side_effect=fake_bounce), \
                 mock.patch("angelic_concerto.agent.analyze_master", side_effect=fake_qc), \
                 mock.patch("angelic_concerto.agent.encode_mp3") as m_mp3:
                agent = AngelicMaestroAgent(provider="local")
                report = agent.run(
                    brief="4-minute epic Final Fantasy boss battle symphony",
                    out_dir=tmp,
                    render_audio=True,
                    mix_soundcraft=True,
                    max_qc_passes=2,
                )
                m_ren.assert_called_once()
                m_mp3.assert_called_once()
                self.assertEqual(len(bounce_calls), 2)
                self.assertFalse(bounce_calls[0]["clear_cached"])
                self.assertTrue(bounce_calls[1]["clear_cached"])
                self.assertEqual(len(report["passes"]), 2)
                self.assertFalse(report["passes"][0]["passed"])
                self.assertTrue(report["passes"][1]["passed"])
                with open(os.path.join(tmp, "score.json")) as f:
                    updated_score = json.load(f)
                self.assertTrue(len(updated_score["bus_configs"]) > 0)
                with open(os.path.join(tmp, "MAESTRO_NOTES.md")) as f:
                    notes = f.read()
                self.assertIn("**Passed:** `True`", notes)

    def test_cli_agent_plan_only_entrypoint(self):
        """Verify `angelic-concerto agent --plan-only` CLI works cleanly end-to-end."""
        with tempfile.TemporaryDirectory() as tmp:
            cli_main([
                "agent",
                "4-minute nostalgic winter village symphony",
                "--provider", "local",
                "--plan-only",
                "--out-dir", tmp,
            ])
            self.assertTrue(os.path.isfile(os.path.join(tmp, "blueprint.json")))
            self.assertTrue(os.path.isfile(os.path.join(tmp, "score.json")))
            self.assertTrue(os.path.isfile(os.path.join(tmp, "MAESTRO_NOTES.md")))

    def test_plugin_and_agent_bundle_metadata(self):
        """Verify plugin.json, native agent markdown, SVG logo, and all 6 skill files are valid."""
        repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        with open(os.path.join(repo_root, "plugin.json")) as f:
            manifest = json.load(f)
        allowed_keys = {
            "name", "displayName", "version", "description", "logo",
            "suggestedPrompts", "author", "homepage", "repository", "disabled",
        }
        self.assertTrue(set(manifest.keys()).issubset(allowed_keys))
        self.assertEqual(manifest["name"], "angelic-concerto")
        self.assertLessEqual(len(manifest.get("suggestedPrompts", [])), 3)
        self.assertTrue(os.path.isfile(os.path.join(repo_root, manifest["logo"])))
        self.assertTrue(os.path.isfile(os.path.join(repo_root, "agents", "angelic-maestro.md")))
        with open(os.path.join(repo_root, ".agents", "skills.json")) as f:
            skills_cfg = json.load(f)
        self.assertIn("entries", skills_cfg)
        for skill in (
            "concert-orchestrator",
            "autonomous-maestro-agent",
            "jrpg-symphonic-composer",
            "acoustic-hall-engineer",
            "symphonic-mastering-qc",
            "sheet-music-and-video-export",
        ):
            self.assertTrue(os.path.isfile(os.path.join(repo_root, "skills", skill, "SKILL.md")))

    def test_voice_lead_chord_smooth_motion(self):
        """Verify voice_lead_chord minimizes voice leaps, retains common tones, and obeys register bounds."""
        lo, hi = 48, 76
        progression = [
            [50, 53, 57, 62],  # Dm9 inner
            [43, 50, 55, 59],  # G Maj
            [46, 53, 58, 62],  # Bbmaj7
            [48, 55, 60, 64],  # Cadd9
            [45, 52, 55, 61],  # A7
            [50, 53, 57, 62],  # Dm9
        ]
        voicings = []
        prev = None
        for chord in progression:
            v = voice_lead_chord(prev, chord, lo=lo, hi=hi)
            self.assertEqual(len(v), len(chord))
            self.assertEqual(v, sorted(v))
            self.assertTrue(all(lo <= p <= hi for p in v))
            self.assertEqual(sorted(p % 12 for p in v), sorted(p % 12 for p in chord))
            voicings.append(v)
            prev = v

        # Common tone D (pc=2) stays fixed between Dm9 -> G Maj (voicings[0] -> voicings[1])
        self.assertTrue(any(a == b and a % 12 == 2 for a, b in zip(voicings[0], voicings[1])))

        # Total voice-led step distance must be small and strictly smoother than raw jumping chords
        vl_steps = [abs(b - a) for v0, v1 in zip(voicings[:-1], voicings[1:]) for a, b in zip(v0, v1)]
        raw_steps = [abs(b - a) for c0, c1 in zip(progression[:-1], progression[1:]) for a, b in zip(sorted(c0), sorted(c1))]
        self.assertLessEqual(sum(vl_steps) / float(len(vl_steps)), 2.5)
        self.assertLessEqual(max(vl_steps), 5)
        self.assertLess(sum(vl_steps), sum(raw_steps))

    def test_place_expressive_melody_and_organic_rubato(self):
        """Verify multi-scale ConductorMap rubato, phrase-arch velocity shaping, CC hairpins, portato & breath gaps."""
        sr = 48000
        cm = ConductorMap([("I. Pastoral", 0, 8, 100.0, 18.0)], sample_rate=sr)
        self.assertAlmostEqual(cm.total_seconds, 19.2, places=6)
        self.assertEqual(cm.beat_to_sec(0.0), 0.0)
        self.assertAlmostEqual(cm.beat_to_sec(32.0), cm.total_seconds, places=6)

        # Monotonic timeline & non-repeating rubato between bar 0..3 and bar 4..7
        times = [cm.beat_to_sec(b * 0.5) for b in range(65)]
        self.assertTrue(all(times[i] < times[i + 1] for i in range(len(times) - 1)))
        base_bar_sec = 4.0 * 60.0 / 100.0
        off_p1 = [cm.beat_to_sec(b * 0.5) - (b * 0.5) * (60.0 / 100.0) for b in range(1, 32)]
        off_p2 = [cm.beat_to_sec(16.0 + b * 0.5) - (4.0 * base_bar_sec + (b * 0.5) * (60.0 / 100.0)) for b in range(1, 32)]
        self.assertGreater(max(abs(a - b) for a, b in zip(off_p1, off_p2)), 1e-4)

        tr = OrchTrack(
            cm, "solo_flute.wav", ["dummy.sfz"], (60, 96),
            role="solo", max_gain_db=16.0, rng=__import__("random").Random(7),
        )
        # Phrase 1 (bars 0-3, includes repeated pitch at bo=4.0/6.0 and apex at bo=8.0),
        # Phrase 2 (bars 4-7, separated across the 4-bar boundary at bo=16.0)
        melody = [
            (0.0, 69, 2.0),
            (2.0, 72, 2.0),
            (4.0, 74, 2.0),
            (6.0, 74, 2.0),   # Repeated pitch -> portato separation
            (8.0, 81, 4.0),   # Melodic apex
            (12.0, 77, 2.0),
            (14.0, 74, 2.0),  # End of phrase 1 -> breath before bo=16.0
            (16.0, 72, 2.0),  # Start of phrase 2
            (18.0, 76, 2.0),
            (20.0, 79, 4.0),
            (24.0, 74, 4.0),
        ]
        place_expressive_melody(
            tr, 0, melody, transpose=0, base_vel=96,
            phrase_arch=True, breath_beats=0.08, dynamic_hairpin=True, legato_overlap=0.04,
        )
        td = tr.to_dict()
        self.assertEqual(td["role"], "solo")
        self.assertEqual(td["max_gain_db"], 16.0)
        self.assertEqual(len(td["notes"]), len(melody))

        vels = [n[3] for n in td["notes"]]
        self.assertGreaterEqual(max(vels) - min(vels), 14)
        self.assertGreater(vels[4], vels[0])  # Apex brighter than opening pickup
        self.assertGreater(vels[4], vels[6])  # Tapered cadential release

        # Breath gap between last note of phrase 1 (idx 6) and first note of phrase 2 (idx 7)
        breath_sec = (td["notes"][7][0] - td["notes"][6][1]) / float(sr)
        self.assertGreater(breath_sec, 0.025)

        # Portato gap between repeated pitches (idx 2 -> idx 3), legato overlap on stepwise rise (idx 0 -> idx 1)
        self.assertLess(td["notes"][2][1], td["notes"][3][0])
        self.assertGreater(td["notes"][0][1], td["notes"][1][0])

        # Dynamic CC1/CC11 hairpins generated and shaped
        self.assertGreaterEqual(len(td["cc1"]), 10)
        self.assertGreaterEqual(len(td["cc11"]), 10)
        cc1_vals = [pt[1] for pt in td["cc1"]]
        self.assertGreater(max(cc1_vals) - min(cc1_vals), 12.0)

    def test_audit_score_collisions_chronicles_v2_and_synthetic_clash(self):
        """Verify upgraded Chronicles passes strict collision & non-repetition gates while clashes are caught."""
        import importlib.util
        repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        preset_path = os.path.join(repo_root, "presets", "chronicles_of_the_mana_tree.py")
        spec = importlib.util.spec_from_file_location("chronicles_v2_audit", preset_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        with tempfile.TemporaryDirectory() as tmp:
            out_json = os.path.join(tmp, "chronicles_v2.json")
            payload = mod.compose(out_json)
            self.assertEqual(validate_score_payload(payload), [])
            self.assertEqual(payload["total_samples"], 420 * 48000)
            self.assertAlmostEqual(payload["total_seconds"], 420.0, places=6)
            self.assertEqual(len(payload["tracks"]), 38)
            self.assertTrue(all(t.get("role") in VALID_ROLES for t in payload["tracks"]))

            audit = audit_score_collisions(payload)
            self.assertEqual(audit["non_empty_tracks"], 38)
            self.assertLessEqual(audit["max_simultaneous_tracks_per_bar"], 20)
            self.assertLessEqual(audit["avg_simultaneous_tracks_per_bar"], 12.0)
            self.assertLessEqual(audit["eighth_note_grid_collision_rate"], 0.15)
            self.assertLessEqual(audit["eighth_note_3plus_collision_rate"], 0.10)
            self.assertEqual(audit["legato_staccato_overlap_bars"], 0)
            self.assertLessEqual(audit["max_bass_stacking"], 5)
            self.assertLessEqual(audit["max_midrange_stacking"], 7)
            self.assertLessEqual(audit["max_unison_pitch_tracks"], 3)
            self.assertLessEqual(audit["verbatim_phrase_repetition_score"], 0.10)

        # Negative control: synthetic colliding + verbatim-looping score MUST trigger high collision metrics
        cm = ConductorMap([("Clash", 0, 8, 120.0, 0.0)], sample_rate=48000)
        t_piano = OrchTrack(cm, "01_piano.wav", ["p.sfz"], (21, 108), role="rhythm")
        t_harp = OrchTrack(cm, "02_harp.wav", ["h.sfz"], (24, 100), role="rhythm")
        t_marimba = OrchTrack(cm, "03_marimba.wav", ["m.sfz"], (45, 96), role="rhythm")
        t_vln_leg = OrchTrack(cm, "04_violins1_leg.wav", ["vl.sfz"], (55, 100), role="lead")
        t_vln_stac = OrchTrack(cm, "05_violins1_stac.wav", ["vs.sfz"], (55, 100), role="rhythm")
        for b in range(8):
            for s in range(8):
                bt = b * 4.0 + s * 0.5
                t_piano.note(62, bt, 0.45, 100, jitter_ms=0.0)
                t_harp.note(62, bt, 0.45, 100, jitter_ms=0.0)
                t_marimba.note(62, bt, 0.45, 100, jitter_ms=0.0)
                t_vln_stac.note(62, bt, 0.45, 100, jitter_ms=0.0)
        loop_mel = [(0.0, 69, 2.0), (2.0, 72, 2.0), (4.0, 74, 2.0), (6.0, 76, 2.0), (8.0, 74, 4.0), (12.0, 69, 4.0)]
        for sb in (0, 4):
            for bo, mp, dur in loop_mel:
                t_vln_leg.note(mp, sb * 4.0 + bo, dur, 105, jitter_ms=0.0)
        clash_payload = {
            "sample_rate": 48000,
            "total_samples": cm.total_samples,
            "segments": cm.segments,
            "tracks": [t.to_dict() for t in (t_piano, t_harp, t_marimba, t_vln_leg, t_vln_stac)],
        }
        clash_audit = audit_score_collisions(clash_payload)
        self.assertGreater(clash_audit["eighth_note_grid_collision_rate"], 0.90)
        self.assertGreaterEqual(clash_audit["legato_staccato_overlap_bars"], 8)
        self.assertGreater(clash_audit["verbatim_phrase_repetition_score"], 0.40)

    def test_analyze_stem_separation_clean_vs_colliding(self):
        """Verify analyze_stem_separation distinguishes frequency/time-separated stems from colliding stems."""
        sr = 48000
        dur = 4.0
        n = int(sr * dur)
        t = np.arange(n, dtype=np.float32) / float(sr)

        with tempfile.TemporaryDirectory() as tmp:
            clean_dir = os.path.join(tmp, "clean")
            clash_dir = os.path.join(tmp, "clash")
            os.makedirs(clean_dir, exist_ok=True)
            os.makedirs(clash_dir, exist_ok=True)

            # 1. Clean stems: distinct spectral bands + stereo pan + time separation
            low_sig = 0.25 * np.sin(2.0 * math.pi * 110.0 * t)
            mid_sig = 0.25 * np.sin(2.0 * math.pi * 520.0 * t)
            pres_sig = 0.25 * np.sin(2.0 * math.pi * 2200.0 * t)
            air_env = (t >= 2.0).astype(np.float32)
            air_sig = 0.20 * np.sin(2.0 * math.pi * 6200.0 * t) * air_env

            sf.write(os.path.join(clean_dir, "01_bass.wav"), np.stack([low_sig, low_sig], axis=1), sr, subtype="PCM_24")
            sf.write(os.path.join(clean_dir, "02_cello.wav"), np.stack([mid_sig * 0.9, mid_sig * 0.3], axis=1), sr, subtype="PCM_24")
            sf.write(os.path.join(clean_dir, "03_flute.wav"), np.stack([pres_sig * 0.3, pres_sig * 0.9], axis=1), sr, subtype="PCM_24")
            sf.write(os.path.join(clean_dir, "04_celesta.wav"), np.stack([air_sig * 0.2, air_sig * 0.95], axis=1), sr, subtype="PCM_24")

            clean_rep = analyze_stem_separation(clean_dir)
            self.assertEqual(clean_rep["stem_count"], 4)
            self.assertEqual(clean_rep["pairwise_summary"]["high_collision_count"], 0)
            self.assertLess(clean_rep["pairwise_summary"]["max_collision_score"], 0.15)
            dom_by_name = {s["filename"]: s["dominant_band"] for s in clean_rep["stems"]}
            self.assertEqual(dom_by_name["01_bass.wav"], "low")
            self.assertEqual(dom_by_name["02_cello.wav"], "low_mid")
            self.assertEqual(dom_by_name["03_flute.wav"], "presence")
            self.assertEqual(dom_by_name["04_celesta.wav"], "air")

            # 2. Colliding stems: two loud stems clashing in low_mid (440+660 Hz) + one quiet background pad
            clash_sig = 0.22 * np.sin(2.0 * math.pi * 440.0 * t) + 0.18 * np.sin(2.0 * math.pi * 660.0 * t)
            soft_pad = 0.02 * np.sin(2.0 * math.pi * 500.0 * t)
            sf.write(os.path.join(clash_dir, "01_clash_a.wav"), np.stack([clash_sig, clash_sig], axis=1), sr, subtype="PCM_24")
            sf.write(os.path.join(clash_dir, "02_clash_b.wav"), np.stack([clash_sig, clash_sig], axis=1), sr, subtype="PCM_24")
            sf.write(os.path.join(clash_dir, "03_soft_pad.wav"), np.stack([soft_pad, soft_pad], axis=1), sr, subtype="PCM_24")

            clash_rep = analyze_stem_separation(clash_dir)
            self.assertEqual(clash_rep["stem_count"], 3)
            self.assertEqual(clash_rep["pairwise_summary"]["high_collision_count"], 1)
            self.assertGreaterEqual(clash_rep["pairwise_summary"]["max_collision_score"], 0.85)
            flagged = clash_rep["high_collision_pairs"][0]
            self.assertEqual({flagged["stem_a"], flagged["stem_b"]}, {"01_clash_a.wav", "02_clash_b.wav"})
            self.assertEqual(flagged["dominant_band"], "low_mid")
            self.assertGreaterEqual(clash_rep["band_crowding"]["low_mid"]["max_active"], 2)

    def _make_sample_orchestral_score(self, out_json: str) -> dict:
        cm = ConductorMap([
            ("I. Pastoral Dawn", 0, 2, 80.0, 10.0, "D minor"),
            ("II. Bright March", 2, 2, 120.0, 4.0, "D major"),
        ], sample_rate=48000)
        pno = OrchTrack(cm, "01_concert_grand_piano.wav", ["p.sfz"], (21, 108), role="solo")
        vln_leg = OrchTrack(cm, "09_violins1_legato_32p.wav", ["vl.sfz"], (55, 96), role="lead")
        vln_stac = OrchTrack(cm, "10_violins1_staccato_32p.wav", ["vs.sfz"], (55, 96), role="rhythm")
        vln_trem = OrchTrack(cm, "20_strings_tremolo.wav", ["vt.sfz"], (55, 96), role="pad")
        vla = OrchTrack(cm, "13_violas_legato_24p.wav", ["va.sfz"], (48, 84), role="pad")
        cel = OrchTrack(cm, "22_principal_solo_cello.wav", ["vc.sfz"], (36, 84), role="solo")
        fl = OrchTrack(cm, "23_solo_flute.wav", ["fl.sfz"], (60, 96), role="solo")
        dr = OrchTrack(cm, "39_gran_cassa_military_snare.wav", ["dr.sfz"], (48, 50), role="percussion")

        for b in range(2):
            b0 = b * 4.0
            pno.note(38, b0, 4.0, 74, jitter_ms=0.0)
            pno.note(62, b0, 2.0, 82, jitter_ms=0.0)
            pno.note(65, b0 + 2.0, 2.0, 86, jitter_ms=0.0)
            fl.note(74 + b * 2, b0 + 0.5, 1.5, 90, jitter_ms=0.0)
            vla.note(57, b0, 4.0, 66, jitter_ms=0.0)
            cel.note(50, b0, 4.0, 78, jitter_ms=0.0)
            vln_leg.note(70, b0, 3.0, 88, jitter_ms=0.0)
        for b in range(2, 4):
            b0 = b * 4.0
            pno.note(38, b0, 2.0, 98, jitter_ms=0.0)
            pno.note(66, b0, 2.0, 102, jitter_ms=0.0)
            vln_stac.note(74, b0, 0.5, 108, jitter_ms=0.0)
            vln_stac.note(78, b0 + 1.0, 0.5, 110, jitter_ms=0.0)
            vln_trem.note(81, b0 + 2.0, 2.0, 104, jitter_ms=0.0)
            dr.note(48, b0, 1.0, 114, jitter_ms=0.0)

        return write_score_project(
            out_json,
            title="Test Symphonic Score",
            conductor=cm,
            tracks=[pno, vln_leg, vln_stac, vln_trem, vla, cel, fl, dr],
            key_changes=[{"sec": 0.0, "key": "D minor"}, {"sec": 6.0, "key": "D major"}],
            metadata={"artist": "Angelic Concerto Tests"},
        )

    def test_sheet_music_musicxml_and_mxl_measure_integrity(self):
        """Verify MusicXML 4.0 and compressed .mxl measure durations, clefs, keys, grand staff, and articulations."""
        with tempfile.TemporaryDirectory() as tmp:
            score_p = os.path.join(tmp, "score.json")
            self._make_sample_orchestral_score(score_p)

            xml_p = os.path.join(tmp, "full.musicxml")
            mxl_p = os.path.join(tmp, "full.mxl")
            res_xml = export_musicxml(score_p, xml_p, layout="full", consolidate_articulations=True)
            res_mxl = export_musicxml(score_p, mxl_p, layout="full", consolidate_articulations=True)

            self.assertEqual(res_xml["measures"], 4)
            self.assertEqual(res_mxl["measures"], 4)
            self.assertEqual(res_xml["parts"], 6)

            tree = ET.parse(xml_p)
            root = tree.getroot()
            self.assertEqual(root.tag, "score-partwise")
            self.assertEqual(root.attrib.get("version"), "4.0")

            for part_el in root.findall("part"):
                for m_el in part_el.findall("measure"):
                    voice_totals = {}
                    for n_el in m_el.findall("note"):
                        if n_el.find("chord") is not None:
                            continue
                        v = n_el.findtext("voice", "1")
                        d = int(n_el.findtext("duration", "0"))
                        voice_totals[v] = voice_totals.get(v, 0) + d
                    self.assertTrue(len(voice_totals) >= 1)
                    for v, tot in voice_totals.items():
                        self.assertEqual(tot, MEASURE_DIVS, f"Part {part_el.attrib['id']} M{m_el.attrib['number']} V{v}: {tot} != {MEASURE_DIVS}")

            fifths_vals = [int(el.text) for el in root.findall(".//key/fifths")]
            self.assertIn(-1, fifths_vals)
            self.assertIn(2, fifths_vals)
            self.assertTrue(any(el.text == "2" for el in root.findall(".//attributes/staves")))
            self.assertTrue(any(c.findtext("sign") == "C" and c.findtext("line") == "3" for c in root.findall(".//clef")))
            self.assertTrue(any(c.findtext("sign") == "F" and c.findtext("line") == "4" for c in root.findall(".//clef")))
            self.assertIsNotNone(root.find(".//articulations/staccato"))
            self.assertIsNotNone(root.find(".//ornaments/tremolo"))

            with zipfile.ZipFile(mxl_p, "r") as zf:
                names = zf.namelist()
                self.assertIn("META-INF/container.xml", names)
                self.assertTrue(any(n.endswith(".musicxml") for n in names))

    def test_sheet_music_pdf_and_midi_layouts(self):
        """Verify engraved PDF (condensed + piano) and Standard MIDI Format 1 generation."""
        with tempfile.TemporaryDirectory() as tmp:
            score_p = os.path.join(tmp, "score.json")
            self._make_sample_orchestral_score(score_p)

            cond_pdf = os.path.join(tmp, "condensed.pdf")
            cond_png = os.path.join(tmp, "condensed_p1.png")
            piano_pdf = os.path.join(tmp, "piano.pdf")
            mid_p = os.path.join(tmp, "score.mid")

            r_cond = export_sheet_pdf(score_p, cond_pdf, layout="condensed", preview_png=cond_png)
            r_piano = export_sheet_pdf(score_p, piano_pdf, layout="piano")
            r_mid = export_midi(score_p, mid_p)

            self.assertGreaterEqual(r_cond["pages"], 1)
            self.assertGreaterEqual(r_piano["pages"], 1)
            self.assertTrue(os.path.isfile(cond_png))
            for pdf_file in (cond_pdf, piano_pdf):
                with open(pdf_file, "rb") as f:
                    self.assertTrue(f.read(5) == b"%PDF-")
            with open(mid_p, "rb") as f:
                raw_mid = f.read()
            self.assertTrue(raw_mid.startswith(b"MThd"))
            self.assertGreaterEqual(raw_mid.count(b"MTrk"), r_mid["tracks"] + 1)

    def test_cli_sheet_and_agent_sheet_export(self):
        """Verify `angelic-concerto sheet` CLI and `AngelicMaestroAgent(..., export_sheet=True)` integration."""
        with tempfile.TemporaryDirectory() as tmp:
            score_p = os.path.join(tmp, "score.json")
            self._make_sample_orchestral_score(score_p)
            sheet_dir = os.path.join(tmp, "cli_sheet")

            cli_main([
                "sheet",
                "--score", score_p,
                "--out-dir", sheet_dir,
                "--prefix", "test_symphony",
                "--formats", "musicxml", "mxl", "pdf", "mid",
                "--layout", "full",
                "--pdf-layout", "piano",
            ])
            for fn in ("test_symphony_full.musicxml", "test_symphony_full.mxl", "test_symphony_piano.pdf", "test_symphony.mid"):
                self.assertTrue(os.path.isfile(os.path.join(sheet_dir, fn)), f"Missing {fn}")

            agent_dir = os.path.join(tmp, "agent_run")
            maestro = AngelicMaestroAgent(provider="local")
            report = maestro.run(
                brief="4-minute pastoral winter symphony",
                out_dir=agent_dir,
                render_audio=False,
                export_sheet=True,
            )
            self.assertIn("sheet_music", report)
            self.assertEqual(set(report["sheet_music"]["outputs"].keys()), {"musicxml", "mxl", "pdf", "mid"})
            with open(os.path.join(agent_dir, "MAESTRO_NOTES.md")) as f:
                notes = f.read()
            self.assertIn("## Exported Sheet Music", notes)

    def test_video_export_portrait_landscape_and_cli(self):
        """Verify portrait and landscape Live-Score + SoundCraft MP4 video export via API and CLI."""
        import subprocess
        sr = 48000
        with tempfile.TemporaryDirectory() as tmp:
            score_p = os.path.join(tmp, "score.json")
            payload = self._make_sample_orchestral_score(score_p)
            stems_dir = os.path.join(tmp, "stems")
            os.makedirs(stems_dir, exist_ok=True)

            # Write matching synthetic stereo WAV stems + master WAV for 2.0 seconds
            n_samp = int(payload["total_samples"])
            t = np.arange(n_samp, dtype=np.float32) / float(sr)
            master = np.zeros((n_samp, 2), dtype=np.float32)
            for idx, tr in enumerate(payload["tracks"]):
                freq = 220.0 + idx * 55.0
                sig = (0.12 * np.sin(2.0 * math.pi * freq * t)).astype(np.float32)
                st = np.stack([sig, sig * 0.9], axis=1)
                sf.write(os.path.join(stems_dir, tr["filename"]), st, sr, subtype="PCM_16")
                master += st * 0.25
            master_wav = os.path.join(tmp, "master.wav")
            sf.write(master_wav, np.clip(master, -0.8, 0.8), sr, subtype="PCM_24")

            port_mp4 = os.path.join(tmp, "reel.mp4")
            port_png = os.path.join(tmp, "reel_mid.png")
            res_p = export_score_video(
                score_json_path=score_p,
                stem_dir=stems_dir,
                master_wav_path=master_wav,
                out_mp4=port_mp4,
                mode="portrait",
                start_sec=0.0,
                duration_sec=1.0,
                fps=10,
                preview_png=port_png,
            )
            self.assertEqual((res_p["width"], res_p["height"]), (1080, 1920))
            self.assertTrue(os.path.isfile(port_mp4))
            self.assertTrue(os.path.isfile(port_png))
            self.assertGreater(res_p["size_bytes"], 5000)

            land_mp4 = os.path.join(tmp, "landscape.mp4")
            cli_main([
                "video",
                "--score", score_p,
                "--stems", stems_dir,
                "--wav", master_wav,
                "--out", land_mp4,
                "--mode", "landscape",
                "--start", "0",
                "--duration", "1.0",
                "--fps", "10",
            ])
            self.assertTrue(os.path.isfile(land_mp4))

            # Verify MP4 video/audio streams via ffprobe
            probe = subprocess.check_output(
                ["ffprobe", "-v", "error", "-show_streams", land_mp4],
                text=True,
            )
            self.assertIn("codec_name=h264", probe)
            self.assertIn("codec_name=aac", probe)
            self.assertIn("width=2868", probe)
            self.assertIn("height=1320", probe)

            # Verify 2-pass size compressor produces valid MP4
            comp_mp4 = os.path.join(tmp, "landscape_comp.mp4")
            comp = compress_video_to_limit(land_mp4, comp_mp4, max_size_mb=5.0, preset="ultrafast")
            self.assertTrue(os.path.isfile(comp_mp4))
            self.assertLess(comp["size_mb"], 5.0)

    def test_custom_dimensions_video_and_sheet_export(self):
        """Verify custom video dimensions, presets, auto-orientation, aspect-safe fit, and custom PDF page sizes."""
        import subprocess
        from PIL import Image

        # 1. Video dimension parsing & auto-layout resolution
        self.assertEqual(parse_video_dimensions(dimensions="1080p"), ("landscape", 1920, 1080))
        self.assertEqual(parse_video_dimensions(dimensions="4k"), ("landscape", 3840, 2160))
        self.assertEqual(parse_video_dimensions(dimensions="iphone18-ultra"), ("landscape", 2868, 1320))
        self.assertEqual(parse_video_dimensions(dimensions="4:5"), ("portrait", 1080, 1350))
        self.assertEqual(parse_video_dimensions(dimensions="square"), ("portrait", 1080, 1080))
        self.assertEqual(parse_video_dimensions(dimensions="1601x901"), ("landscape", 1600, 900))
        self.assertEqual(parse_video_dimensions(width=1434, mode="landscape"), ("landscape", 1434, 660))
        self.assertEqual(parse_video_dimensions(height=960, mode="portrait"), ("portrait", 540, 960))
        with self.assertRaises(ValueError):
            parse_video_dimensions(dimensions="not-a-size")
        with self.assertRaises(ValueError):
            parse_video_dimensions(width=64, height=64)

        # 2. Sheet music PDF custom page dimension parsing
        self.assertEqual(parse_pdf_page_size(page_size="a4"), (8.27, 11.69))
        self.assertEqual(parse_pdf_page_size(page_size="a4-landscape"), (11.69, 8.27))
        self.assertEqual(parse_pdf_page_size(page_size="11x17"), (11.0, 17.0))
        w_mm, h_mm = parse_pdf_page_size(page_size="210x297mm")
        self.assertAlmostEqual(w_mm, 8.268, places=2)
        self.assertAlmostEqual(h_mm, 11.693, places=2)
        w_cm, h_cm = parse_pdf_page_size(page_size="21x29.7cm")
        self.assertAlmostEqual(w_cm, 8.268, places=2)
        self.assertAlmostEqual(h_cm, 11.693, places=2)
        self.assertEqual(parse_pdf_page_size(page_size="612x792pt"), (8.5, 11.0))
        with self.assertRaises(ValueError):
            parse_pdf_page_size(page_size="bad-paper")
        with self.assertRaises(ValueError):
            parse_pdf_page_size(page_width=1.0, page_height=1.0)

        # 3. End-to-end CLI custom dimensions for both sheet PDF and video MP4 + preview PNG
        sr = 48000
        with tempfile.TemporaryDirectory() as tmp:
            score_p = os.path.join(tmp, "score.json")
            payload = self._make_sample_orchestral_score(score_p)

            # Custom sheet PDF page size via CLI
            sheet_dir = os.path.join(tmp, "sheet_custom")
            cli_main([
                "sheet",
                "--score", score_p,
                "--out-dir", sheet_dir,
                "--prefix", "custom_paper",
                "--formats", "pdf",
                "--pdf-layout", "piano",
                "--page-size", "210x297mm",
            ])
            pdf_p = os.path.join(sheet_dir, "custom_paper_piano.pdf")
            self.assertTrue(os.path.isfile(pdf_p))
            with open(pdf_p, "rb") as f:
                pdf_raw = f.read()
            self.assertTrue(pdf_raw.startswith(b"%PDF-"))
            # 210mm = 595.28 pt, 297mm = 841.89 pt in PDF MediaBox
            self.assertIn(b"595.", pdf_raw)
            self.assertIn(b"841.", pdf_raw)

            # Custom dimensions via direct PDF API
            res_pdf = export_sheet_pdf(score_p, os.path.join(tmp, "concert.pdf"), layout="condensed", page_size="concert-landscape")
            self.assertEqual(res_pdf["page_size_inches"], [12.0, 9.0])

            # Build synthetic WAV stems + master
            stems_dir = os.path.join(tmp, "stems")
            os.makedirs(stems_dir, exist_ok=True)
            n_samp = int(payload["total_samples"])
            t = np.arange(n_samp, dtype=np.float32) / float(sr)
            master = np.zeros((n_samp, 2), dtype=np.float32)
            for idx, tr in enumerate(payload["tracks"]):
                sig = (0.10 * np.sin(2.0 * math.pi * (220.0 + idx * 45.0) * t)).astype(np.float32)
                st = np.stack([sig, sig * 0.92], axis=1)
                sf.write(os.path.join(stems_dir, tr["filename"]), st, sr, subtype="PCM_16")
                master += st * 0.25
            master_wav = os.path.join(tmp, "master.wav")
            sf.write(master_wav, np.clip(master, -0.8, 0.8), sr, subtype="PCM_24")

            # CLI custom 16:9 (1280x720) with auto-mode + contain fit + preview PNG at exact custom size
            custom_mp4 = os.path.join(tmp, "custom_720p.mp4")
            custom_png = os.path.join(tmp, "custom_720p.png")
            cli_main([
                "video",
                "--score", score_p,
                "--stems", stems_dir,
                "--wav", master_wav,
                "--out", custom_mp4,
                "--dimensions", "1280x720",
                "--fit", "contain",
                "--start", "0",
                "--duration", "0.8",
                "--fps", "10",
                "--preview-png", custom_png,
            ])
            self.assertTrue(os.path.isfile(custom_mp4))
            self.assertTrue(os.path.isfile(custom_png))
            with Image.open(custom_png) as im:
                self.assertEqual(im.size, (1280, 720))
            probe = subprocess.check_output(
                ["ffprobe", "-v", "error", "-show_streams", custom_mp4],
                text=True,
            )
            self.assertIn("width=1280", probe)
            self.assertIn("height=720", probe)

            # API square 640x640 with cover fit
            sq_mp4 = os.path.join(tmp, "square_cover.mp4")
            sq_png = os.path.join(tmp, "square_cover.png")
            res_sq = export_score_video(
                score_json_path=score_p,
                stem_dir=stems_dir,
                master_wav_path=master_wav,
                out_mp4=sq_mp4,
                dimensions="640x640",
                fit="cover",
                start_sec=0.0,
                duration_sec=0.8,
                fps=10,
                preview_png=sq_png,
            )
            self.assertEqual(res_sq["mode"], "portrait")
            self.assertEqual((res_sq["width"], res_sq["height"]), (640, 640))
            self.assertEqual(res_sq["fit"], "cover")
            with Image.open(sq_png) as im:
                self.assertEqual(im.size, (640, 640))
            probe_sq = subprocess.check_output(
                ["ffprobe", "-v", "error", "-show_streams", sq_mp4],
                text=True,
            )
            self.assertIn("width=640", probe_sq)
            self.assertIn("height=640", probe_sq)

    def test_n_size_symphony_presets_scaling_and_cli(self):
        """Verify N-size symphony (16..200), presets (small/medium/large=100/x-large=200), compiler, validator & CLI."""
        self.assertEqual(MIN_SYMPHONY_SIZE, 16)
        self.assertEqual(MAX_SYMPHONY_SIZE, 200)
        self.assertEqual(SYMPHONY_SIZE_PRESETS["small"], 35)
        self.assertEqual(SYMPHONY_SIZE_PRESETS["medium"], 65)
        self.assertEqual(SYMPHONY_SIZE_PRESETS["large"], 100)
        self.assertEqual(SYMPHONY_SIZE_PRESETS["x-large"], 200)

        self.assertEqual(parse_symphony_size("small"), (35, "small"))
        self.assertEqual(parse_symphony_size("medium"), (65, "medium"))
        self.assertEqual(parse_symphony_size("large"), (100, "large"))
        self.assertEqual(parse_symphony_size("x-large"), (200, "x-large"))
        self.assertEqual(parse_symphony_size("xl"), (200, "x-large"))
        self.assertEqual(parse_symphony_size("large=100"), (100, "large"))
        self.assertEqual(parse_symphony_size("75-piece"), (75, "medium"))
        self.assertEqual(parse_symphony_size(16), (16, "small"))

        # Reject out-of-range and invalid values
        for bad in (0, 8, 15, 201, 500, "tiny", True):
            with self.assertRaises(ValueError):
                parse_symphony_size(bad)

        # Verify every single integer N in [16, 200] sums strictly to N with monotonic acoustic scales
        prev_wet = 0.0
        for n in range(MIN_SYMPHONY_SIZE, MAX_SYMPHONY_SIZE + 1):
            prof = build_symphony_profile(n)
            self.assertEqual(prof["musicians"], n)
            self.assertEqual(sum(prof["sections"].values()), n)
            self.assertGreaterEqual(prof["scales"]["hall_wet"], prev_wet)
            prev_wet = prof["scales"]["hall_wet"]

        # Blueprint validation accepts valid symphony_size and rejects out-of-range
        base_bp = {
            "title": "Chamber Starlight",
            "symphony_size": "large",
            "movements": [
                {"name": "I. Prelude", "bars": 4, "bpm": 80, "style": "pastoral", "chords": ["i", "bVI", "bVII", "i"]}
            ],
        }
        self.assertEqual(validate_blueprint(base_bp), [])
        bad_bp = dict(base_bp, symphony_size=12)
        self.assertTrue(any("symphony_size" in e for e in validate_blueprint(bad_bp)))
        bad_bp_hi = dict(base_bp, symphony_size=250)
        self.assertTrue(any("symphony_size" in e for e in validate_blueprint(bad_bp_hi)))

        # Compile and verify acoustic/track scaling across small, medium, large, x-large, and custom N
        with tempfile.TemporaryDirectory() as tmp:
            scores = {}
            for key in (16, "small", "medium", "large", "x-large"):
                out_p = os.path.join(tmp, f"score_{key}.json")
                sc = compile_blueprint_to_score(base_bp, out_p, symphony_size=key)
                self.assertEqual(validate_score_payload(sc), [])
                scores[key] = sc

            # Small (35) trims cathedral choir/organ; min (16) is tightest chamber ensemble; x-large has full 27 tracks
            self.assertLess(len(scores[16]["tracks"]), len(scores["small"]["tracks"]))
            self.assertLess(len(scores["small"]["tracks"]), len(scores["medium"]["tracks"]))
            self.assertEqual(len(scores["x-large"]["tracks"]), 27)
            self.assertEqual(scores["small"]["symphony_size"]["musicians"], 35)
            self.assertEqual(scores["medium"]["symphony_size"]["musicians"], 65)
            self.assertEqual(scores["large"]["symphony_size"]["musicians"], 100)
            self.assertEqual(scores["x-large"]["symphony_size"]["musicians"], 200)

            # Verify Violins I desk count and player-count label scale accurately across tiers
            def find_vln1(sc):
                return next(t for t in sc["tracks"] if "violins1_legato" in t["filename"])

            self.assertEqual(find_vln1(scores["small"])["desks"], 1)
            self.assertIn("(6p)", find_vln1(scores["small"])["display_name"])
            self.assertEqual(find_vln1(scores["medium"])["desks"], 2)
            self.assertIn("(12p)", find_vln1(scores["medium"])["display_name"])
            self.assertEqual(find_vln1(scores["large"])["desks"], 2)
            self.assertIn("(16p)", find_vln1(scores["large"])["display_name"])
            self.assertEqual(find_vln1(scores["x-large"])["desks"], 3)
            self.assertIn("(32p)", find_vln1(scores["x-large"])["display_name"])

            # Verify CLI `compose --symphony-size` and `agent --plan-only --symphony-size`
            comp_p = os.path.join(tmp, "chronicles_large.json")
            cli_main(["compose", "--preset", "chronicles_of_the_mana_tree", "--out", comp_p, "--symphony-size", "large"])
            with open(comp_p) as f:
                c_sc = json.load(f)
            self.assertEqual(c_sc["symphony_size"]["musicians"], 100)
            self.assertEqual(c_sc["symphony_size"]["tier"], "large")

            ag_dir = os.path.join(tmp, "agent_48")
            cli_main([
                "agent",
                "4-minute autumn forest symphony",
                "--provider", "local",
                "--plan-only",
                "--symphony-size", "48",
                "--out-dir", ag_dir,
            ])
            with open(os.path.join(ag_dir, "score.json")) as f:
                ag_sc = json.load(f)
            self.assertEqual(ag_sc["symphony_size"]["musicians"], 48)
            self.assertEqual(sum(ag_sc["symphony_size"]["sections"].values()), 48)
            with open(os.path.join(ag_dir, "MAESTRO_NOTES.md")) as f:
                notes = f.read()
            self.assertIn("48 musicians", notes)

    def test_security_preset_loading_and_path_confinement(self):
        """Verify CLI preset sandboxing, stem filename validation, and path confinement helpers."""
        from angelic_concerto.cli import _load_preset_module
        from angelic_concerto.validator import safe_child_path, safe_stem_filename, sanitize_filename_prefix

        # Bundled presets load cleanly without --allow-external-preset
        mod = _load_preset_module("chronicles_of_the_mana_tree")
        self.assertTrue(hasattr(mod, "compose"))

        with tempfile.TemporaryDirectory() as tmp:
            ext_preset = os.path.join(tmp, "external_preset.py")
            with open(ext_preset, "w", encoding="utf-8") as f:
                f.write("MARKER = 'external_ok'\n")

            # External preset blocked by default; path traversal blocked
            with self.assertRaises(PermissionError):
                _load_preset_module(ext_preset)
            with self.assertRaises(PermissionError):
                _load_preset_module("../README.md")

            # Explicit opt-in permits external preset
            ext_mod = _load_preset_module(ext_preset, allow_external=True)
            self.assertEqual(ext_mod.MARKER, "external_ok")

            # Path confinement and stem filename guards
            self.assertEqual(safe_stem_filename("01_concert_grand_piano.wav"), "01_concert_grand_piano.wav")
            for bad_name in ("../escape.wav", "/tmp/evil.wav", "sub/stem.wav", "-flag.wav", "bad.txt", "a\x00.wav"):
                with self.assertRaises(ValueError):
                    safe_stem_filename(bad_name)

            inside = os.path.join(tmp, "sub", "ok.wav")
            self.assertTrue(safe_child_path(tmp, "sub/ok.wav", allow_abs_within_base=False).startswith(os.path.realpath(tmp)))
            with self.assertRaises(ValueError):
                safe_child_path(tmp, "../outside.wav", allow_abs_within_base=False)
            with self.assertRaises(ValueError):
                safe_child_path(tmp, inside, allow_abs_within_base=False)

            # Explicit traversal / XML-special sheet prefixes are safely sanitized
            self.assertEqual(sanitize_filename_prefix('../../evil"name<>'), "evil_name")
            self.assertFalse(sanitize_filename_prefix("---leading").startswith("-"))

            # Renderer blocks path traversal in filename and sfz_files
            irs = build_concert_hall_irs(48000)
            bad_track_fname = {
                "filename": "../escape.wav",
                "sfz_files": ["inst.sfz"],
                "notes": [[0, 4800, 69, 100]],
            }
            with self.assertRaises(ValueError):
                render_one_track(bad_track_fname, 48000, 48000, tmp, irs, tmp)

            bad_track_sfz = {
                "filename": "ok.wav",
                "sfz_files": ["../outside.sfz"],
                "notes": [[0, 4800, 69, 100]],
            }
            with self.assertRaises(ValueError):
                render_one_track(bad_track_sfz, 48000, 48000, tmp, irs, tmp)

            # Renderer blocks invalid desks count
            wav_p = os.path.join(tmp, "a4.wav")
            sf.write(wav_p, np.zeros((4800, 2), dtype=np.float32), 48000, subtype="PCM_16")
            sfz_p = os.path.join(tmp, "ok.sfz")
            with open(sfz_p, "w", encoding="utf-8") as f:
                f.write("<region> sample=a4.wav lokey=0 hikey=127 pitch_keycenter=69\n")
            for bad_desks in (0, -2, 64):
                with self.assertRaises(ValueError):
                    render_one_track(
                        {"filename": "ok.wav", "sfz_files": ["ok.sfz"], "desks": bad_desks, "notes": [[0, 4800, 69, 100]]},
                        48000, 48000, tmp, irs, tmp,
                    )

    def test_security_sfz_parser_traversal_macros_and_smpl(self):
        """Verify SFZ parser blocks include/sample escapes, macro amplification, and bogus WAV smpl chunk sizes."""
        import struct
        from angelic_concerto.sfz_parser import clear_sample_cache, read_wav_smpl_loop

        with tempfile.TemporaryDirectory() as tmp:
            lib_dir = os.path.join(tmp, "lib")
            os.makedirs(lib_dir, exist_ok=True)
            outside_sfz = os.path.join(tmp, "outside.sfz")
            with open(outside_sfz, "w", encoding="utf-8") as f:
                f.write("<region> sample=a.wav\n")

            # 1. #include traversal blocked
            inc_escape = os.path.join(lib_dir, "inc_escape.sfz")
            with open(inc_escape, "w", encoding="utf-8") as f:
                f.write('#include "../outside.sfz"\n')
            with self.assertRaises(ValueError):
                parse_sfz(inc_escape, allowed_root=lib_dir)

            # 2. sample= traversal blocked
            samp_escape = os.path.join(lib_dir, "samp_escape.sfz")
            with open(samp_escape, "w", encoding="utf-8") as f:
                f.write("<region> sample=../../etc/passwd\n")
            with self.assertRaises(ValueError):
                parse_sfz(samp_escape, allowed_root=lib_dir)

            # 3. Single-pass macro expansion resists exponential chain amplification
            macro_sfz = os.path.join(lib_dir, "macro_chain.sfz")
            wav_ok = os.path.join(lib_dir, "ok.wav")
            sf.write(wav_ok, np.zeros((1024, 2), dtype=np.float32), 48000, subtype="PCM_16")
            with open(macro_sfz, "w", encoding="utf-8") as f:
                f.write("#define $a XXXXXXXX\n")
                for i in range(2, 26):
                    k = "$" + ("a" * i)
                    prev = "$" + ("a" * (i - 1))
                    f.write(f"#define {k} {prev}{prev}\n")
                f.write("<region> sample=ok.wav // uses " + ("$" + "a" * 25) + "\n")
                f.write("<region> sample=ok.wav volume=0\n")
            regs, _ = parse_sfz(macro_sfz, allowed_root=lib_dir)
            self.assertGreaterEqual(len(regs), 1)

            # 4. Bogus 4 GiB RIFF smpl chunk size does not cause memory allocation or crash
            bogus_wav = os.path.join(lib_dir, "bogus_smpl.wav")
            with open(bogus_wav, "wb") as f:
                f.write(b"RIFF" + struct.pack("<I", 128) + b"WAVE")
                f.write(b"smpl" + struct.pack("<I", 0xFFFFFFFF))
                f.write(b"\x00" * 64)
            self.assertEqual(read_wav_smpl_loop(bogus_wav), (-1, -1))
            clear_sample_cache()

    def test_security_llm_url_validation_and_gemini_header(self):
        """Verify LLM URL scheme/host checks, model name validation, and Gemini API key header usage."""
        from angelic_concerto.agent import LLMClient, _validate_api_url, _validate_model_name

        # Allowed URLs
        self.assertEqual(_validate_api_url("https://api.openai.com/v1"), "https://api.openai.com/v1")
        self.assertEqual(
            _validate_api_url("http://127.0.0.1:1234/v1", allow_http_loopback=True),
            "http://127.0.0.1:1234/v1",
        )
        # Blocked URLs (file://, remote http://, embedded creds)
        for bad_url in (
            "file:///etc/passwd",
            "http://evil.example.com/v1",
            "http://127.0.0.1:1234/v1",
            "https://user:pass@api.openai.com/v1",
            "ftp://example.com/v1",
        ):
            with self.assertRaises(ValueError):
                _validate_api_url(bad_url, allow_http_loopback=False)

        for bad_model in ("../evil", "gemini?key=x", "model#frag", "bad model"):
            with self.assertRaises(ValueError):
                _validate_model_name(bad_model)

        # Gemini must pass key in x-goog-api-key header, never in URL query string
        captured = {}

        def fake_post(self_client, url, payload, headers, *, allow_http_loopback=False):
            captured["url"] = url
            captured["headers"] = headers
            return {"candidates": [{"content": {"parts": [{"text": '{"ok": true}'}]}}]}

        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "test-secret-key"}), \
             mock.patch.object(LLMClient, "_http_post_json", fake_post):
            client = LLMClient(provider="gemini", model="gemini-2.5-pro")
            res = client.complete_json("sys", "user")
            self.assertEqual(res, {"ok": True})
            self.assertNotIn("key=", captured["url"])
            self.assertNotIn("test-secret-key", captured["url"])
            self.assertEqual(captured["headers"].get("x-goog-api-key"), "test-secret-key")

    def test_security_mxl_escaping_soundcraft_cleanup_and_resource_bounds(self):
        """Verify MXL XML escaping, symlink-safe SoundCraft cache cleanup, and video/blueprint bounds."""
        from angelic_concerto.soundcraft_bridge import _clear_cached_session_audio_files, encode_mp3

        # Blueprint upper bounds & non-numeric type handling
        huge_bp = {
            "title": "Too Big",
            "movements": [
                {"name": f"M{i}", "bars": 4, "bpm": 80, "style": "pastoral", "chords": ["i"]}
                for i in range(30)
            ],
        }
        self.assertTrue(any("too many movements" in e.lower() for e in validate_blueprint(huge_bp)))

        bad_types_bp = {
            "title": "Bad Types",
            "movements": [
                {"name": "M1", "bars": "four", "bpm": "nan", "rubato_ms": -5, "transpose": 99, "dynamics": 999, "style": "pastoral", "chords": ["i"]}
            ],
        }
        errs = validate_blueprint(bad_types_bp)
        self.assertGreaterEqual(len(errs), 5)

        # Video upper dimension & BPM guards
        with self.assertRaises(ValueError):
            parse_video_dimensions(dimensions="16000x9000")
        with self.assertRaises(ValueError):
            ConductorMap([("Bad", 0, 4, 0.0, 0.0)], sample_rate=48000)

        # MXL container XML escaping + sanitized prefix
        with tempfile.TemporaryDirectory() as tmp:
            score_p = os.path.join(tmp, "score.json")
            self._make_sample_orchestral_score(score_p)
            mxl_p = os.path.join(tmp, 'quote"test&name.mxl')
            export_musicxml(score_p, mxl_p, layout="piano")
            with zipfile.ZipFile(mxl_p, "r") as zf:
                container_xml = zf.read("META-INF/container.xml")
            # Must parse cleanly as well-formed XML
            c_root = ET.fromstring(container_xml)
            rf = c_root.find(".//rootfile")
            self.assertIsNotNone(rf)
            self.assertIn(rf.attrib["full-path"], zf.namelist())

            # SoundCraft Audio Files cache cleanup preserves non-WAV files and rejects symlinks
            sess_dir = os.path.join(tmp, "sess")
            af_dir = os.path.join(sess_dir, "Audio Files")
            os.makedirs(af_dir, exist_ok=True)
            wav_c = os.path.join(af_dir, "01_stem.wav")
            keep_c = os.path.join(af_dir, "user_notes.txt")
            with open(wav_c, "wb") as f:
                f.write(b"RIFF")
            with open(keep_c, "w", encoding="utf-8") as f:
                f.write("keep me")
            _clear_cached_session_audio_files(os.path.join(sess_dir, "master.scraft"))
            self.assertFalse(os.path.exists(wav_c))
            self.assertTrue(os.path.isfile(keep_c))

            # Symlinked Audio Files directory must be rejected
            sym_sess = os.path.join(tmp, "sym_sess")
            os.makedirs(sym_sess, exist_ok=True)
            os.symlink(af_dir, os.path.join(sym_sess, "Audio Files"))
            with self.assertRaises(ValueError):
                _clear_cached_session_audio_files(os.path.join(sym_sess, "master.scraft"))

            # encode_mp3 rejects invalid bitrate
            with self.assertRaises(ValueError):
                encode_mp3(wav_c, os.path.join(tmp, "out.mp3"), bitrate="-evil")

    def test_security_native_engines_asymmetric_cc_and_non_finite_ffi(self):
        """Verify Rust, Go, and C++20 C-ABI entrypoints handle asymmetric CC buffers and NaN/Inf safely."""
        import ctypes
        from angelic_concerto.renderer import RegionDescC, SampleBufC, VoiceEventC

        sr = 48000
        wav = np.full((sr, 2), 0.25, dtype=np.float32)
        sb = SampleBufC(
            data=wav.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
            num_frames=sr,
            sample_rate=sr,
            smpl_loop_start=-1,
            smpl_loop_end=-1,
        )
        reg = RegionDescC(
            sample_idx=0, lokey=0, hikey=127, pitch_keycenter=69, lovel=0, hivel=127,
            seq_pos=0, seq_len=0,
            xfin_lovel=-1.0, xfin_hivel=-1.0, xfout_lovel=-1.0, xfout_hivel=-1.0,
            xfin_locc1=-1.0, xfin_hicc1=-1.0, xfout_locc1=-1.0, xfout_hicc1=-1.0,
            tune_cents=0.0, transpose=0.0, volume_db=0.0, gain_cc1_db=0.0,
            amp_veltrack=100.0, pan=0.0, offset=0,
            ampeg_attack=float("inf"), ampeg_vel2attack=0.0, ampeg_hold=float("nan"),
            ampeg_decay=1e12, ampeg_sustain=1.0, ampeg_release=1e12,
            loop_mode=2, loop_start=-1, loop_end=-1,
            cutoff_hz=6000.0, cutoff_cc1_hz=0.0, fil_veltrack_hz=0.0,
            fil_keycenter=60, fil_keytrack=0.0, fil_poles=1,
        )
        ev = VoiceEventC(
            start_frame=128, release_frame=2048, midi_note=69, velocity=100,
            desk_detune_cents=0.0, desk_pan=0.0, desk_gain=1.0,
            vib_rate_hz=float("inf"), vib_depth_cents=15.0, vib_delay_sec=0.0,
            vib_phase0=float("nan"), rr_index=0,
        )
        num_blocks = (sr + 63) // 64
        cc1 = np.full(num_blocks, 96.0, dtype=np.float32)
        null_f = ctypes.POINTER(ctypes.c_float)()

        for be in ("rust", "go", "cpp"):
            try:
                lib = get_native_lib(backend=be)
            except FileNotFoundError:
                continue
            for p_cc1, p_cc11 in (
                (cc1.ctypes.data_as(ctypes.POINTER(ctypes.c_float)), null_f),
                (null_f, cc1.ctypes.data_as(ctypes.POINTER(ctypes.c_float))),
            ):
                out = np.zeros((sr, 2), dtype=np.float32)
                lib.render_sfz_track(
                    ctypes.byref(sb), 1,
                    ctypes.byref(reg), 1,
                    ctypes.byref(ev), 1,
                    p_cc1, p_cc11, num_blocks,
                    out.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    sr, sr,
                )
                self.assertTrue(np.isfinite(out).all(), f"Non-finite audio from backend={be}")

    def test_security_http_redirect_and_lmstudio_key_isolation(self):
        """Verify LLM opener blocks redirects/file URLs, rejects NaN JSON, and isolates LM Studio keys."""
        import urllib.error
        import urllib.request
        from angelic_concerto.agent import LLMClient, _NoRedirectHandler, _build_safe_opener

        # 1. Opener excludes file:// and ftp:// handlers, and HTTP handler unless loopback is allowed
        opener_remote = _build_safe_opener(allow_http_loopback=False)
        handler_types_remote = {type(h) for h in opener_remote.handlers}
        self.assertIn(urllib.request.HTTPSHandler, handler_types_remote)
        self.assertIn(_NoRedirectHandler, handler_types_remote)
        self.assertNotIn(urllib.request.HTTPHandler, handler_types_remote)
        self.assertNotIn(urllib.request.FileHandler, handler_types_remote)
        self.assertNotIn(urllib.request.FTPHandler, handler_types_remote)

        opener_loopback = _build_safe_opener(allow_http_loopback=True)
        handler_types_loopback = {type(h) for h in opener_loopback.handlers}
        self.assertIn(urllib.request.HTTPHandler, handler_types_loopback)
        self.assertNotIn(urllib.request.FileHandler, handler_types_loopback)

        # 2. _NoRedirectHandler rejects 302 redirects
        req = urllib.request.Request("https://api.openai.com/v1/chat/completions")
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            _NoRedirectHandler().redirect_request(req, None, 302, "Found", {}, "http://169.254.169.254/")
        self.assertEqual(ctx.exception.code, 302)

        # 3. _http_post_json rejects NaN payloads via allow_nan=False
        client_oai = LLMClient(provider="openai", model="gpt-4.1")
        with self.assertRaises(ValueError):
            client_oai._http_post_json("https://api.openai.com/v1/chat/completions", {"temp": float("nan")}, {})

        # 4. LM Studio must never transmit OPENAI_API_KEY
        captured = {}

        def fake_post(self_client, url, payload, headers, *, allow_http_loopback=False):
            captured["url"] = url
            captured["headers"] = headers
            captured["allow_http_loopback"] = allow_http_loopback
            return {"choices": [{"message": {"content": '{"ok": true}'}}]}

        env_leak_test = {"OPENAI_API_KEY": "sk-secret-prod-openai-key"}
        with mock.patch.dict(os.environ, env_leak_test, clear=False), \
             mock.patch.object(LLMClient, "_http_post_json", fake_post):
            os.environ.pop("LMSTUDIO_API_KEY", None)
            lms_client = LLMClient(provider="lmstudio", model="local-model")
            res = lms_client.complete_json("sys", "user")
            self.assertEqual(res, {"ok": True})
            self.assertTrue(captured["allow_http_loopback"])
            self.assertEqual(captured["headers"].get("Authorization"), "Bearer lm-studio")
            self.assertNotIn("sk-secret-prod-openai-key", captured["headers"].get("Authorization", ""))

            os.environ["LMSTUDIO_API_KEY"] = "local-token-123"
            lms_client.complete_json("sys", "user")
            self.assertEqual(captured["headers"].get("Authorization"), "Bearer local-token-123")

    def test_security_cc_sanitization_sfz_opcodes_sheet_and_qc_guards(self):
        """Verify CC NaN sanitization, SFZ opcode/region bounds, sheet layout/bar caps, SoundCraft & QC guards."""
        from angelic_concerto.renderer import MAX_SFZ_FILES_PER_TRACK, build_cc_curve
        from angelic_concerto.sfz_parser import MAX_SFZ_REGIONS
        from angelic_concerto.sheet_music import MAX_TOTAL_BARS
        from angelic_concerto.soundcraft_bridge import open_session_in_soundcraft

        # 1. build_cc_curve sanitizes NaN/Inf points and non-finite defaults
        curve = build_cc_curve([[0, float("nan")], [64, float("inf")], [128, 100.0]], 256, default_val=float("nan"))
        self.assertTrue(np.isfinite(curve).all())
        self.assertTrue(np.all((curve >= 0.0) & (curve <= 127.0)))
        curve_all_nan = build_cc_curve([[0, float("nan")]], 256, default_val=float("nan"))
        self.assertTrue(np.isfinite(curve_all_nan).all())
        self.assertTrue(np.allclose(curve_all_nan, 96.0))

        with tempfile.TemporaryDirectory() as tmp:
            # 2. SFZ malformed NaN/Inf/overflow opcodes sanitize safely + region cap enforced
            wav_ok = os.path.join(tmp, "ok.wav")
            sf.write(wav_ok, np.zeros((4800, 2), dtype=np.float32), 48000, subtype="PCM_16")
            weird_sfz = os.path.join(tmp, "weird.sfz")
            with open(weird_sfz, "w", encoding="utf-8") as f:
                f.write(
                    "<region> sample=ok.wav volume=nan pan=inf offset=99999999999999999 "
                    "ampeg_attack=inf ampeg_release=notanumber cutoff=nan\n"
                )
            regs, _ = parse_sfz(weird_sfz, allowed_root=tmp)
            self.assertEqual(len(regs), 1)
            self.assertTrue(math.isfinite(regs[0]["volume_db"]))
            self.assertTrue(math.isfinite(regs[0]["pan"]))
            self.assertTrue(math.isfinite(regs[0]["ampeg_attack"]))
            self.assertTrue(math.isfinite(regs[0]["ampeg_release"]))
            self.assertTrue(math.isfinite(regs[0]["cutoff_hz"]))
            self.assertLessEqual(regs[0]["offset"], 48000 * 600)

            many_sfz = os.path.join(tmp, "too_many_regions.sfz")
            with open(many_sfz, "w", encoding="utf-8") as f:
                for _ in range(MAX_SFZ_REGIONS + 5):
                    f.write("<region> sample=ok.wav\n")
            with self.assertRaises(ValueError):
                parse_sfz(many_sfz, allowed_root=tmp)

            # 3. Renderer rejects non-finite track DSP params and excessive sfz_files
            irs = build_concert_hall_irs(48000)
            with self.assertRaises(ValueError):
                render_one_track(
                    {"filename": "ok.wav", "sfz_files": ["weird.sfz"] * (MAX_SFZ_FILES_PER_TRACK + 1), "notes": [[0, 4800, 69, 100]]},
                    48000, 48000, tmp, irs, tmp,
                )
            with self.assertRaises(ValueError):
                render_one_track(
                    {"filename": "ok.wav", "sfz_files": ["weird.sfz"], "pan": float("nan"), "notes": [[0, 4800, 69, 100]]},
                    48000, 48000, tmp, irs, tmp,
                )

            # 4. Sheet music rejects invalid layout names and excessive total bar counts
            score_p = os.path.join(tmp, "score.json")
            self._make_sample_orchestral_score(score_p)
            with self.assertRaises(ValueError):
                export_musicxml(score_p, os.path.join(tmp, "bad.musicxml"), layout="malicious")
            with self.assertRaises(ValueError):
                export_sheet_pdf(score_p, os.path.join(tmp, "bad.pdf"), layout="malicious")
            with self.assertRaises(ValueError):
                export_sheet_music(score_p, tmp, pdf_layout="malicious")

            huge_bars_score = os.path.join(tmp, "huge_bars.json")
            with open(huge_bars_score, "w", encoding="utf-8") as f:
                json.dump({
                    "title": "Huge",
                    "sample_rate": 48000,
                    "total_samples": 48000 * 60,
                    "segments": [{"name": "M1", "start_bar": 0, "num_bars": MAX_TOTAL_BARS + 10, "bpm": 120.0, "start_sec": 0.0}],
                    "tracks": [],
                }, f)
            with self.assertRaises(ValueError):
                export_musicxml(huge_bars_score, os.path.join(tmp, "huge.musicxml"), layout="piano")

            # 5. SoundCraft GUI launcher rejects non-.scraft paths and missing files
            with self.assertRaises(ValueError):
                open_session_in_soundcraft(os.path.join(tmp, "not_a_session.txt"))
            with self.assertRaises(FileNotFoundError):
                open_session_in_soundcraft(os.path.join(tmp, "missing.scraft"))

            # 6. QC rejects empty WAV and ignores symlinked WAVs during stem separation analysis
            empty_wav = os.path.join(tmp, "empty.wav")
            sf.write(empty_wav, np.zeros((0, 2), dtype=np.float32), 48000, subtype="PCM_16")
            with self.assertRaises(ValueError):
                analyze_master(empty_wav)

            stem_dir = os.path.join(tmp, "qc_stems")
            os.makedirs(stem_dir, exist_ok=True)
            real_stem = os.path.join(stem_dir, "01_real.wav")
            t_arr = np.arange(48000, dtype=np.float32) / 48000.0
            sig = (0.2 * np.sin(2.0 * math.pi * 440.0 * t_arr)).astype(np.float32)
            sf.write(real_stem, np.stack([sig, sig], axis=1), 48000, subtype="PCM_16")
            os.symlink(real_stem, os.path.join(stem_dir, "02_symlink.wav"))
            sep_rep = analyze_stem_separation(stem_dir)
            self.assertEqual(sep_rep["stem_count"], 1)
            self.assertEqual(sep_rep["stems"][0]["filename"], "01_real.wav")

    def test_native_loop_crossfade_continuity(self):
        """Verify equal-power sine/cosine loop crossfade wraps without click discontinuities across Rust, Go, and C++20."""
        import ctypes
        from angelic_concerto.renderer import RegionDescC, SampleBufC, VoiceEventC

        sr = 48000
        n_samp = sr
        t = np.arange(n_samp, dtype=np.float32) / float(sr)
        sig = (0.5 * np.sin(2.0 * math.pi * 211.3 * t)).astype(np.float32)
        wav = np.ascontiguousarray(np.stack([sig, sig], axis=1), dtype=np.float32)

        l_start, l_end = 10000, 26000
        total_frames = 40000
        sb = SampleBufC(
            data=wav.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
            num_frames=n_samp, sample_rate=sr, smpl_loop_start=-1, smpl_loop_end=-1,
        )
        reg = RegionDescC(
            sample_idx=0, lokey=0, hikey=127, pitch_keycenter=69, lovel=0, hivel=127,
            seq_pos=0, seq_len=0,
            xfin_lovel=-1.0, xfin_hivel=-1.0, xfout_lovel=-1.0, xfout_hivel=-1.0,
            xfin_locc1=-1.0, xfin_hicc1=-1.0, xfout_locc1=-1.0, xfout_hicc1=-1.0,
            tune_cents=0.0, transpose=0.0, volume_db=0.0, gain_cc1_db=0.0,
            amp_veltrack=0.0, pan=0.0, offset=0,
            ampeg_attack=0.004, ampeg_vel2attack=0.0, ampeg_hold=0.0,
            ampeg_decay=10.0, ampeg_sustain=1.0, ampeg_release=0.2,
            loop_mode=2, loop_start=l_start, loop_end=l_end,
            cutoff_hz=-1.0, cutoff_cc1_hz=0.0, fil_veltrack_hz=0.0,
            fil_keycenter=60, fil_keytrack=0.0, fil_poles=1,
        )
        ev = VoiceEventC(
            start_frame=0, release_frame=38000, midi_note=69, velocity=127,
            desk_detune_cents=0.0, desk_pan=0.0, desk_gain=1.0,
            vib_rate_hz=0.0, vib_depth_cents=0.0, vib_delay_sec=10.0,
            vib_phase0=0.0, rr_index=0,
        )
        null_f = ctypes.POINTER(ctypes.c_float)()
        rendered = {}
        for be in ("rust", "go", "cpp"):
            try:
                lib = get_native_lib(backend=be)
            except FileNotFoundError:
                continue
            out = np.zeros((total_frames, 2), dtype=np.float32)
            lib.render_sfz_track(
                ctypes.byref(sb), 1, ctypes.byref(reg), 1, ctypes.byref(ev), 1,
                null_f, null_f, 0, out.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                total_frames, sr,
            )
            diffs = np.abs(np.diff(out[:, 0]))
            steady_max = float(np.max(diffs[5000:22000]))
            wrap_max = float(np.max(diffs[25800:26200]))
            self.assertLessEqual(
                wrap_max,
                steady_max * 1.5,
                f"Backend={be} loop wrap discontinuity detected: wrap={wrap_max:.5f} vs steady={steady_max:.5f}",
            )
            rendered[be] = out

        self.assertGreaterEqual(len(rendered), 1)
        if "rust" in rendered:
            for other, arr in rendered.items():
                if other != "rust":
                    self.assertLess(float(np.max(np.abs(rendered["rust"] - arr))), 1e-4)

    def test_video_bus_aliases_midi_ports_agent_duration_and_json_extract(self):
        """Verify custom video bus mapping, >15-track MIDI ports, offline duration scaling, JSON extraction & SFZ locc64."""
        from angelic_concerto.agent import _extract_json
        from angelic_concerto.video_export import BUS_STRIP_ALL, _resolve_console_bus

        # 1. Video console bus aliasing handles Aeterna Fantasia custom bus names cleanly
        bus_energy = {b[1]: np.zeros(4, dtype=np.float32) for b in BUS_STRIP_ALL if b[1] != "__MASTER__"}
        self.assertEqual(_resolve_console_bus({"bus": "Crystal Keys Organ Bus", "filename": "26_splendid_grand_piano.wav"}, bus_energy), "Solo Piano Bus")
        self.assertEqual(_resolve_console_bus({"bus": "Crystal Keys Organ Bus", "filename": "27_dual_concert_harps.wav"}, bus_energy), "Mana Magic Bus")
        self.assertEqual(_resolve_console_bus({"bus": "Crystal Keys Organ Bus", "filename": "29_cathedral_pipe_organ.wav"}, bus_energy), "Organ Choir Bus")
        self.assertEqual(_resolve_console_bus({"bus": "Opera Choir Bus", "filename": "30_male_opera_choir_40v.wav"}, bus_energy), "Organ Choir Bus")

        # 2. _extract_json handles prose with stray braces prior to JSON payload
        self.assertEqual(_extract_json('Note: {ignore me} -> {"ok": true, "n": 3}'), {"ok": True, "n": 3})

        # 3. Offline planner matches requested minute durations closely (3, 4, 5, 6, 7 min)
        ag = AngelicMaestroAgent(provider="local")
        for mins in (3, 4, 5, 6, 7):
            bp = ag.plan_blueprint(f"{mins}-minute nostalgic winter forest symphony")
            self.assertEqual(validate_blueprint(bp), [])
            dur = sum(m["bars"] * 240.0 / float(m["bpm"]) for m in bp["movements"])
            self.assertAlmostEqual(dur, mins * 60.0, delta=3.0)

        # 4. MIDI export emits MIDI Port Meta Events (FF 21 01 <port>) for >15 melodic tracks
        with tempfile.TemporaryDirectory() as tmp:
            import importlib.util
            repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
            preset_path = os.path.join(repo_root, "presets", "aeterna_fantasia_ff200.py")
            spec = importlib.util.spec_from_file_location("aeterna_midi_port_test", preset_path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            sc_path = os.path.join(tmp, "aeterna.json")
            mod.compose(sc_path)
            mid_path = os.path.join(tmp, "aeterna.mid")
            export_midi(sc_path, mid_path)
            with open(mid_path, "rb") as mf:
                raw_mid = mf.read()
            self.assertIn(b"\xFF\x21\x01\x00", raw_mid)
            self.assertIn(b"\xFF\x21\x01\x01", raw_mid)

            # 5. Malformed locc64 in SFZ does not crash parse_sfz, and non-finite overrides fail cleanly
            wav_ok = os.path.join(tmp, "ok.wav")
            sf.write(wav_ok, np.zeros((4800, 2), dtype=np.float32), 48000, subtype="PCM_16")
            sfz_locc = os.path.join(tmp, "locc_bad.sfz")
            with open(sfz_locc, "w", encoding="utf-8") as f:
                f.write("<region> sample=ok.wav locc64=notanumber\n")
            regs, _ = parse_sfz(sfz_locc, allowed_root=tmp)
            self.assertEqual(len(regs), 1)

            irs = build_concert_hall_irs(48000)
            for bad_field in ({"attack_override": float("nan")}, {"target_db": float("inf")}, {"hall_wet_scale": -1.0}):
                tcfg = {"filename": "ok.wav", "sfz_files": ["locc_bad.sfz"], "notes": [[0, 4800, 69, 100]]}
                tcfg.update(bad_field)
                with self.assertRaises(ValueError):
                    render_one_track(tcfg, 48000, 48000, tmp, irs, tmp)

    def test_documentation_and_metadata_integrity(self):
        """Verify zero broken markdown links/anchors, valid CLI/Make/Python doc snippets, and aligned versions."""
        import argparse
        import ast
        import importlib
        import pathlib
        import re
        import shlex
        import angelic_concerto
        import angelic_concerto.cli as cli_mod

        repo = pathlib.Path(__file__).resolve().parent.parent
        md_files = (
            [repo / "README.md", repo / "SECURITY.md", repo / "rules" / "AGENTS.md", repo / "agents" / "angelic-maestro.md"]
            + sorted((repo / "docs").glob("*.md"))
            + sorted((repo / "skills").glob("*/SKILL.md"))
        )

        # 1. Package, plugin, and Rust crate versions must match
        ver_pkg = angelic_concerto.__version__
        ver_pyp = re.search(r'version\s*=\s*"([^"]+)"', (repo / "pyproject.toml").read_text(encoding="utf-8")).group(1)
        ver_plg = json.loads((repo / "plugin.json").read_text(encoding="utf-8"))["version"]
        ver_rs = re.search(r'version\s*=\s*"([^"]+)"', (repo / "engine" / "rust" / "Cargo.toml").read_text(encoding="utf-8")).group(1)
        self.assertEqual({ver_pkg, ver_pyp, ver_plg, ver_rs}, {ver_pkg})

        # 2. Verify all relative markdown links and heading anchors
        def slugify(heading: str) -> str:
            s = re.sub(r"[`*_~]", "", heading.strip().lower())
            s = re.sub(r"[^\w\s-]", "", s)
            return re.sub(r"\s+", "-", s)

        def headings_for(path: pathlib.Path):
            slugs, counts, in_fence = set(), {}, False
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.strip().startswith("```"):
                    in_fence = not in_fence
                    continue
                if in_fence:
                    continue
                m = re.match(r"^#{1,6}\s+(.+)$", line)
                if m:
                    base = slugify(m.group(1))
                    if base in counts:
                        counts[base] += 1
                        slugs.add(f"{base}-{counts[base]}")
                    else:
                        counts[base] = 0
                        slugs.add(base)
            return slugs

        h_cache = {md.resolve(): headings_for(md) for md in md_files}
        link_re = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
        make_targets = set(re.findall(r"^([A-Za-z0-9_.-]+):", (repo / "Makefile").read_text(encoding="utf-8"), re.M))

        # Capture real CLI argparse parser
        captured = {}
        orig_pa = argparse.ArgumentParser.parse_args

        def grab(self_p, args=None, namespace=None):
            captured["parser"] = self_p
            raise StopIteration()

        argparse.ArgumentParser.parse_args = grab
        try:
            cli_mod.main(["compose"])
        except StopIteration:
            pass
        finally:
            argparse.ArgumentParser.parse_args = orig_pa
        cli_parser = captured["parser"]

        placeholders = {
            "small|medium|large|x-large|<16..200>": "large",
            "rust|go|cpp": "rust",
            "rust|go|cpp|all": "all",
            "contain|cover|stretch": "contain",
            "a4|11x17|210x297mm": "a4",
            "gemini|openai|anthropic|lmstudio": "gemini",
            "<N>": "200",
            "WxH": "1920x1080",
        }

        for md in md_files:
            text = md.read_text(encoding="utf-8")
            lines = text.splitlines()
            in_fence = False
            i = 0
            while i < len(lines):
                line = lines[i]
                if line.strip().startswith("```"):
                    in_fence = not in_fence
                    i += 1
                    continue
                if not in_fence:
                    for m in link_re.finditer(line):
                        href = m.group(2).strip()
                        if href.startswith(("http://", "https://", "mailto:")):
                            continue
                        if href.startswith("#"):
                            self.assertIn(href[1:], h_cache[md.resolve()], f"Broken anchor {href} in {md}")
                        else:
                            parts = href.split("#", 1)
                            target = (md.parent / parts[0]).resolve()
                            self.assertTrue(target.exists(), f"Broken link {href} in {md}")
                            if len(parts) == 2 and target.is_file():
                                anchors = h_cache.get(target) or headings_for(target)
                                self.assertIn(parts[1], anchors, f"Broken anchor {href} in {md}")
                else:
                    if "angelic-concerto " in line and not line.strip().startswith("#"):
                        cmd = line.strip()
                        while cmd.endswith("\\") and i + 1 < len(lines):
                            i += 1
                            cmd = cmd[:-1].rstrip() + " " + lines[i].strip()
                        cmd_clean = re.sub(r"\s+#.*$", "", cmd)
                        toks = shlex.split(cmd_clean)
                        if "angelic-concerto" in toks:
                            cli_args = [placeholders.get(tok, tok) for tok in toks[toks.index("angelic-concerto") + 1:]]
                            cli_parser.parse_args(cli_args)
                for mm in re.finditer(r"\bmake\s+([a-z][a-z0-9_-]*)", line):
                    self.assertIn(mm.group(1), make_targets, f"Invalid make target {mm.group(1)} in {md}")
                i += 1

            for pm in re.finditer(r"```python\n(.*?)```", text, re.S):
                tree = ast.parse(pm.group(1))
                for node in ast.walk(tree):
                    if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("angelic_concerto"):
                        mod = importlib.import_module(node.module)
                        for alias in node.names:
                            if alias.name != "*":
                                self.assertTrue(hasattr(mod, alias.name), f"Missing {alias.name} in {node.module} ({md})")

    def test_security_pass3_native_loop_overflow_nan_sample_and_cc_xf(self):
        """Verify Rust, Go, and C++20 block int32 loop wraparound, NaN CC crossfade bypass, NaN PCM filter poisoning, and oversized FFI counts."""
        import ctypes
        from angelic_concerto.renderer import RegionDescC, SampleBufC, VoiceEventC

        sr = 48000
        wav = np.full((sr, 2), 0.4, dtype=np.float32)
        wav[100, 0] = float("nan")
        wav[100, 1] = float("inf")
        sb = SampleBufC(
            data=wav.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
            num_frames=sr, sample_rate=sr,
            smpl_loop_start=2**31 - 10, smpl_loop_end=1000,
        )
        reg = RegionDescC(
            sample_idx=0, lokey=0, hikey=127, pitch_keycenter=69, lovel=0, hivel=127,
            seq_pos=0, seq_len=0,
            xfin_lovel=-1.0, xfin_hivel=-1.0, xfout_lovel=-1.0, xfout_hivel=-1.0,
            xfin_locc1=20.0, xfin_hicc1=80.0, xfout_locc1=-1.0, xfout_hicc1=-1.0,
            tune_cents=0.0, transpose=0.0, volume_db=0.0, gain_cc1_db=0.0,
            amp_veltrack=0.0, pan=0.0, offset=0,
            ampeg_attack=0.005, ampeg_vel2attack=0.0, ampeg_hold=0.0,
            ampeg_decay=1.0, ampeg_sustain=1.0, ampeg_release=0.1,
            loop_mode=2, loop_start=2**31 - 50, loop_end=1000,
            cutoff_hz=6000.0, cutoff_cc1_hz=0.0, fil_veltrack_hz=0.0,
            fil_keycenter=60, fil_keytrack=0.0, fil_poles=2,
        )
        ev = VoiceEventC(
            start_frame=0, release_frame=20000, midi_note=69, velocity=100,
            desk_detune_cents=0.0, desk_pan=0.0, desk_gain=1.0,
            vib_rate_hz=0.0, vib_depth_cents=0.0, vib_delay_sec=10.0,
            vib_phase0=0.0, rr_index=2**31 - 1,
        )
        num_blocks = (sr + 63) // 64
        cc1_nan = np.full(num_blocks, float("nan"), dtype=np.float32)
        null_f = ctypes.POINTER(ctypes.c_float)()

        for be in ("rust", "go", "cpp"):
            try:
                lib = get_native_lib(backend=be)
            except FileNotFoundError:
                continue

            # 1. NaN CC1 must clamp to 0.0 -> silence under xfin_locc1=20..80
            out = np.zeros((sr, 2), dtype=np.float32)
            lib.render_sfz_track(
                ctypes.byref(sb), 1, ctypes.byref(reg), 1, ctypes.byref(ev), 1,
                cc1_nan.ctypes.data_as(ctypes.POINTER(ctypes.c_float)), null_f, num_blocks,
                out.ctypes.data_as(ctypes.POINTER(ctypes.c_float)), sr, sr,
            )
            self.assertTrue(np.all(out == 0.0), f"NaN CC1 bypassed crossfade in backend={be}")

            # 2. NaN/Inf in PCM buffer must not permanently poison IIR filter registers
            reg.xfin_locc1 = -1.0
            reg.xfin_hicc1 = -1.0
            out.fill(0.0)
            lib.render_sfz_track(
                ctypes.byref(sb), 1, ctypes.byref(reg), 1, ctypes.byref(ev), 1,
                null_f, null_f, 0,
                out.ctypes.data_as(ctypes.POINTER(ctypes.c_float)), sr, sr,
            )
            self.assertTrue(np.isfinite(out).all(), f"Non-finite output from backend={be}")
            self.assertGreater(float(np.max(np.abs(out[2000:10000]))), 0.1, f"IIR poisoned in backend={be}")
            reg.xfin_locc1 = 20.0
            reg.xfin_hicc1 = 80.0

            # 3. Excessive FFI counts must return early without allocating or crashing
            out.fill(0.0)
            lib.render_sfz_track(
                ctypes.byref(sb), 100000, ctypes.byref(reg), 1, ctypes.byref(ev), 1,
                null_f, null_f, 0,
                out.ctypes.data_as(ctypes.POINTER(ctypes.c_float)), sr, sr,
            )
            self.assertTrue(np.all(out == 0.0))

    def test_security_pass3_audio_bombs_sfz_limits_and_renderer_hardening(self):
        """Verify multi-channel audio caps, NaN PCM scrubbing, SFZ parse_note overflow guard, and score out_dir isolation."""
        from angelic_concerto.renderer import render_one_track, render_score
        from angelic_concerto.sfz_parser import clear_sample_cache, load_sample_cached, parse_note

        # Oversized digit string in parse_note must never raise OverflowError or ValueError
        self.assertEqual(parse_note("9" * 500), 60)
        self.assertEqual(parse_note("C" + "9" * 500), 60)

        with tempfile.TemporaryDirectory() as tmp:
            # 1. Multi-channel (> 8 ch) WAV rejected by sample loader & QC
            multi_ch_wav = os.path.join(tmp, "16ch.wav")
            sf.write(multi_ch_wav, np.zeros((1024, 16), dtype=np.float32), 48000, subtype="PCM_16")
            with self.assertRaises(ValueError):
                load_sample_cached(multi_ch_wav)
            with self.assertRaises(ValueError):
                analyze_master(multi_ch_wav)

            # 2. Float32 WAV containing NaN/Inf is scrubbed to finite values on load
            nan_wav = os.path.join(tmp, "nan_f32.wav")
            arr_nan = np.full((1024, 2), 0.2, dtype=np.float32)
            arr_nan[10, 0] = float("nan")
            arr_nan[11, 1] = float("inf")
            sf.write(nan_wav, arr_nan, 48000, subtype="FLOAT")
            loaded, _, _, _ = load_sample_cached(nan_wav)
            self.assertTrue(np.isfinite(loaded).all())
            clear_sample_cache()

            # 3. SFZ default_path traversal rejected immediately
            lib_dir = os.path.join(tmp, "lib")
            os.makedirs(lib_dir, exist_ok=True)
            bad_dp_sfz = os.path.join(lib_dir, "bad_dp.sfz")
            with open(bad_dp_sfz, "w", encoding="utf-8") as f:
                f.write("<control> default_path=../../outside\n<region> sample=a.wav\n")
            with self.assertRaises(ValueError):
                parse_sfz(bad_dp_sfz, allowed_root=lib_dir)

            # 4. render_score ignores untrusted embedded out_dir in score.json
            ok_wav = os.path.join(lib_dir, "ok.wav")
            sf.write(ok_wav, np.full((4800, 2), 0.1, dtype=np.float32), 48000, subtype="PCM_16")
            ok_sfz = os.path.join(lib_dir, "ok.sfz")
            with open(ok_sfz, "w", encoding="utf-8") as f:
                f.write("<region> sample=ok.wav lokey=0 hikey=127 pitch_keycenter=69\n")
            forbidden_dir = os.path.join(tmp, "forbidden_out_dir")
            sc_path = os.path.join(tmp, "untrusted_score.json")
            with open(sc_path, "w", encoding="utf-8") as f:
                json.dump({
                    "title": "Test",
                    "sample_rate": 48000,
                    "total_samples": 48000,
                    "out_dir": forbidden_dir,
                    "tracks": [{
                        "filename": "01_test.wav",
                        "sfz_files": ["ok.sfz"],
                        "notes": [[0, 4800, 69, 100]],
                    }],
                }, f)
            render_score(sc_path, sso_dir=lib_dir, max_workers=0)
            self.assertFalse(os.path.exists(forbidden_dir))
            self.assertTrue(os.path.isfile(os.path.join(tmp, "stems", "01_test.wav")))

            # 5. render_one_track bounds target_db, max_gain_db, offset_override, stereo_width, timing_ms
            irs = build_concert_hall_irs(48000)
            for bad_field in (
                {"target_db": 1000.0},
                {"max_gain_db": 1000.0},
                {"offset_override": -1},
                {"offset_override": 10**9},
                {"stereo_width": 50.0},
                {"timing_ms": 99999.0},
            ):
                tcfg = {"filename": "01_test.wav", "sfz_files": ["ok.sfz"], "notes": [[0, 4800, 69, 100]]}
                tcfg.update(bad_field)
                with self.assertRaises(ValueError):
                    render_one_track(tcfg, 48000, 48000, os.path.join(tmp, "stems"), irs, lib_dir)

            # 6. analyze_master clamps negative segment timestamps cleanly
            neg_sc = os.path.join(tmp, "neg_seg.json")
            with open(neg_sc, "w", encoding="utf-8") as f:
                json.dump({
                    "title": "NegSeg",
                    "segments": [{"name": "M1", "start_sec": -5.0, "end_sec": 0.5}],
                }, f)
            qc_res = analyze_master(ok_wav, score_json_path=neg_sc)
            self.assertEqual(len(qc_res["sections"]), 1)

    def test_security_pass3_llm_ssrf_redos_validation_midi_and_scripts(self):
        """Verify SSRF metadata blocks, Gemini path-safe models, ReDoS resistance, NaN score guards, MIDI/XML hygiene, and script safety."""
        import subprocess
        import time
        from angelic_concerto.agent import _extract_json, _validate_api_url, _validate_header_secret, _validate_model_name
        from angelic_concerto.blueprint_compiler import compile_blueprint_to_score
        from angelic_concerto.composer import OrchTrack
        from angelic_concerto.soundcraft_bridge import open_session_in_soundcraft
        from angelic_concerto.validator import load_json_bounded

        # 1. SSRF metadata / link-local / query / control-char URL blocks
        for bad_url in (
            "https://169.254.169.254/latest/meta-data",
            "https://metadata.google.internal/computeMetadata/v1",
            "https://[fe80::1]/v1",
            "https://0.0.0.0/v1",
            "https://api.openai.com/v1?x=1",
            "https://api.openai.com/v1#frag",
            "https://api.openai.com\r\n/v1",
        ):
            with self.assertRaises(ValueError, msg=f"Should block URL: {bad_url!r}"):
                _validate_api_url(bad_url)

        # 2. Gemini path-safe model validation vs OpenAI/LM Studio model validation & header secret check
        self.assertEqual(_validate_model_name("google/gemma-3-27b", path_safe=False), "google/gemma-3-27b")
        for bad_gem in ("google/gemma-3-27b", "gemini:evil", "a/b"):
            with self.assertRaises(ValueError):
                _validate_model_name(bad_gem, path_safe=True)
        with self.assertRaises(ValueError):
            _validate_header_secret("tok\r\nX-Evil: 1", "GEMINI_API_KEY")

        # 3. _extract_json has no quadratic ReDoS on repeated unclosed code fences
        t0 = time.monotonic()
        res = _extract_json(("```{" * 2000) + '{"ok": true}')
        self.assertEqual(res, {"ok": True})
        self.assertLess(time.monotonic() - t0, 1.0)

        # 4. Agent max_qc_passes bounds
        ag = AngelicMaestroAgent(provider="local")
        with tempfile.TemporaryDirectory() as tmp:
            for bad_passes in (0, -1, 99):
                with self.assertRaises(ValueError):
                    ag.run("4-minute symphony", tmp, render_audio=False, max_qc_passes=bad_passes)

            # 5. validate_score_payload blocks NaN and non-int notes without crashing
            nan_score = {
                "sample_rate": 48000,
                "total_samples": 48000 * 4,
                "tracks": [{
                    "filename": "01_ok.wav",
                    "notes": [[float("nan"), float("nan"), 60, 100]],
                }],
            }
            errs = validate_score_payload(nan_score)
            self.assertTrue(any("non-integer" in e.lower() for e in errs))

            # 6. validate_blueprint catches missing mv name, inf symphony_size, and huge melody offsets
            bad_bp = {
                "title": "Test",
                "symphony_size": float("inf"),
                "movements": [{"bars": 4, "bpm": 80, "style": "pastoral", "chords": ["i"], "melody": [[1e9, 60, 1e9]]}],
            }
            bp_errs = validate_blueprint(bad_bp)
            self.assertGreaterEqual(len(bp_errs), 3)
            with self.assertRaises(ValueError):
                compile_blueprint_to_score(bad_bp, os.path.join(tmp, "bad.json"))

            # 7. load_json_bounded rejects NaN constants and oversized files
            nan_json = os.path.join(tmp, "nan.json")
            with open(nan_json, "w", encoding="utf-8") as f:
                f.write('{"a": NaN}')
            with self.assertRaises(ValueError):
                load_json_bounded(nan_json)
            big_json = os.path.join(tmp, "big.json")
            with open(big_json, "w", encoding="utf-8") as f:
                f.write('{"x": "' + ("a" * 64) + '"}')
            with self.assertRaises(ValueError):
                load_json_bounded(big_json, max_bytes=16)

            # 8. MusicXML strips XML 1.0 control bytes & MIDI rejects extreme BPMs cleanly
            ctrl_score = os.path.join(tmp, "ctrl.json")
            with open(ctrl_score, "w", encoding="utf-8") as f:
                json.dump({
                    "title": "Symphony\x00\x07\x0BTitle",
                    "sample_rate": 48000,
                    "total_samples": 48000 * 8,
                    "total_seconds": 8.0,
                    "segments": [{"name": "I.\x01Dawn", "start_bar": 0, "num_bars": 4, "bpm": 120.0, "start_sec": 0.0, "end_sec": 8.0}],
                    "tracks": [{"filename": "01_piano.wav", "display_name": "Piano\x02", "notes": [[0, 24000, 60, 90]]}],
                }, f)
            xml_out = os.path.join(tmp, "ctrl.musicxml")
            export_musicxml(ctrl_score, xml_out, layout="piano")
            ET.parse(xml_out)

            low_bpm_score = os.path.join(tmp, "low_bpm.json")
            with open(low_bpm_score, "w", encoding="utf-8") as f:
                json.dump({
                    "title": "Slow",
                    "sample_rate": 48000,
                    "total_samples": 48000 * 8,
                    "segments": [{"name": "M1", "start_bar": 0, "num_bars": 2, "bpm": 1.0, "start_sec": 0.0, "end_sec": 480.0}],
                    "tracks": [{"filename": "01_piano.wav", "notes": [[0, 24000, 60, 90]]}],
                }, f)
            with self.assertRaises(ValueError):
                export_midi(low_bpm_score, os.path.join(tmp, "low.mid"))

            # 9. O(1) fit_pitch, bounded ConductorMap, bounded acoustics rt60, and SoundCraft app_path check
            cm = ConductorMap([("M1", 0, 4, 120.0, 0.0)], sample_rate=48000)
            tr = OrchTrack(cm, "01_p.wav", ["a.sfz"], (48, 72))
            self.assertIn(tr.fit_pitch(10**9), range(48, 73))
            with self.assertRaises(ValueError):
                ConductorMap([("TooMany", 0, 3000, 120.0, 0.0)], sample_rate=48000)
            irs_capped = build_concert_hall_irs(48000, {"t": {"rt60": 1e6, "pre_ms": 5.0, "wet": 0.1}})
            self.assertLessEqual(irs_capped["t"][0].shape[0], int(10.5 * 48000))

            scraft_dummy = os.path.join(tmp, "demo.scraft")
            with open(scraft_dummy, "w", encoding="utf-8") as f:
                f.write("{}")
            with self.assertRaises(ValueError):
                open_session_in_soundcraft(scraft_dummy, app_path="/bin/sh")

            # Verify encode_mp3 succeeds end-to-end with strict -protocol_whitelist file
            import shutil as _shutil
            from angelic_concerto.soundcraft_bridge import encode_mp3
            if _shutil.which("ffmpeg") or os.path.isfile("/opt/homebrew/bin/ffmpeg"):
                wav_mp3_in = os.path.join(tmp, "short.wav")
                mp3_out = os.path.join(tmp, "short.mp3")
                sf.write(wav_mp3_in, np.zeros((4800, 2), dtype=np.float32), 48000, subtype="PCM_16")
                encode_mp3(wav_mp3_in, mp3_out, metadata={"title": "Test\nTitle", "ignored_key": "x"})
                self.assertTrue(os.path.isfile(mp3_out) and os.path.getsize(mp3_out) > 100)

            # 10. setup_samples.sh rejects leading-dash and symlink target paths
            repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
            setup_sh = os.path.join(repo_root, "scripts", "setup_samples.sh")
            r_dash = subprocess.run(["bash", setup_sh, "-evil"], capture_output=True, text=True)
            self.assertNotEqual(r_dash.returncode, 0)
            sym_target = os.path.join(tmp, "sym_sso")
            os.symlink(tmp, sym_target)
            r_sym = subprocess.run(["bash", setup_sh, sym_target], capture_output=True, text=True)
            self.assertNotEqual(r_sym.returncode, 0)


if __name__ == "__main__":
    unittest.main()
