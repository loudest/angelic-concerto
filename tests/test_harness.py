"""Automated unit & integration tests for the Angelic Concerto harness."""

import json
import math
import os
import tempfile
import unittest
import numpy as np
import soundfile as sf

from angelic_concerto.acoustics import apply_hall_convolution, build_concert_hall_irs
from angelic_concerto.composer import ConductorMap, OrchTrack
from angelic_concerto.qc import analyze_master
from angelic_concerto.renderer import render_one_track
from angelic_concerto.sfz_parser import parse_note, parse_sfz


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


if __name__ == "__main__":
    unittest.main()
