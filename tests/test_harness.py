"""Automated unit & integration tests for the Angelic Concerto harness."""

import json
import math
import os
import tempfile
import unittest
from unittest import mock
import numpy as np
import soundfile as sf

from angelic_concerto.acoustics import apply_hall_convolution, build_concert_hall_irs
from angelic_concerto.agent import AngelicMaestroAgent, load_skill_context
from angelic_concerto.blueprint_compiler import compile_blueprint_to_score
from angelic_concerto.cli import main as cli_main
from angelic_concerto.composer import ConductorMap, OrchTrack
from angelic_concerto.qc import analyze_master
from angelic_concerto.renderer import render_one_track
from angelic_concerto.sfz_parser import parse_note, parse_sfz
from angelic_concerto.validator import evaluate_qc_gates, validate_blueprint, validate_score_payload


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
        """End-to-end integration test: synthetic SFZ + WAV -> C++ multi-desk render -> 5-tier IR -> QC."""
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
        """Verify AngelicMaestroAgent loads all 5 skills + rules and completes deterministic plan-only run."""
        ctx = load_skill_context()
        for expected in (
            "Core Rules",
            "Skill: concert-orchestrator",
            "Skill: autonomous-maestro-agent",
            "Skill: jrpg-symphonic-composer",
            "Skill: acoustic-hall-engineer",
            "Skill: symphonic-mastering-qc",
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
        """Verify plugin.json, native agent markdown, SVG logo, and all 5 skill files are valid."""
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
        ):
            self.assertTrue(os.path.isfile(os.path.join(repo_root, "skills", skill, "SKILL.md")))


if __name__ == "__main__":
    unittest.main()
