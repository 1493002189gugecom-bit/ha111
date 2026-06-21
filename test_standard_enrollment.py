import os
import sys
import tempfile
import unittest

import numpy as np
import soundfile as sf

sys.path.insert(0, os.path.dirname(__file__))


class StandardEnrollmentTests(unittest.TestCase):
    def test_score_audio_sample_penalizes_short_or_quiet_audio(self):
        from standard_speaker_enrollment import score_audio_sample

        with tempfile.TemporaryDirectory() as temp_dir:
            good_path = os.path.join(temp_dir, "good.wav")
            quiet_path = os.path.join(temp_dir, "quiet.wav")
            short_path = os.path.join(temp_dir, "short.wav")

            sr = 16000
            t_good = np.linspace(0, 2, sr * 2, endpoint=False)
            t_quiet = np.linspace(0, 2, sr * 2, endpoint=False)
            t_short = np.linspace(0, 0.3, int(sr * 0.3), endpoint=False)

            sf.write(good_path, 0.08 * np.sin(2 * np.pi * 220 * t_good), sr)
            sf.write(quiet_path, 0.001 * np.sin(2 * np.pi * 220 * t_quiet), sr)
            sf.write(short_path, 0.08 * np.sin(2 * np.pi * 220 * t_short), sr)

            good = score_audio_sample(good_path)
            quiet = score_audio_sample(quiet_path)
            short = score_audio_sample(short_path)

            self.assertGreater(good["score"], quiet["score"])
            self.assertGreater(good["score"], short["score"])
            self.assertFalse(good["reject"])
            self.assertTrue(short["reject"])

    def test_select_enrollment_samples_keeps_best_non_rejected_audio(self):
        from standard_speaker_enrollment import select_enrollment_samples

        scored = [
            {"path": "a.wav", "score": 0.9, "reject": False},
            {"path": "b.wav", "score": 0.2, "reject": True},
            {"path": "c.wav", "score": 0.8, "reject": False},
            {"path": "d.wav", "score": 0.7, "reject": False},
            {"path": "e.wav", "score": 0.4, "reject": False},
        ]

        selected = select_enrollment_samples(scored, keep_count=3)

        self.assertEqual([item["path"] for item in selected], ["a.wav", "c.wav", "d.wav"])

    def test_run_standard_enrollment_records_five_samples_and_enrolls_selected(self):
        from standard_speaker_enrollment import run_standard_enrollment

        recorded = []
        enrolled = {}

        def fake_recorder(output_path, sample_index):
            recorded.append((output_path, sample_index))
            return output_path

        def fake_scorer(path):
            score_map = {
                "sample_1.wav": 0.9,
                "sample_2.wav": 0.85,
                "sample_3.wav": 0.2,
                "sample_4.wav": 0.8,
                "sample_5.wav": 0.3,
            }
            name = os.path.basename(path)
            return {
                "path": path,
                "score": score_map[name],
                "reject": name == "sample_3.wav",
            }

        def fake_enroll(speaker_id, audio_paths, registry_path, embedder):
            enrolled["speaker_id"] = speaker_id
            enrolled["audio_paths"] = audio_paths
            enrolled["registry_path"] = registry_path
            return {"speaker_id": speaker_id, "samples": len(audio_paths)}

        with tempfile.TemporaryDirectory() as temp_dir:
            result = run_standard_enrollment(
                "user_c",
                output_dir=temp_dir,
                registry_path=os.path.join(temp_dir, "voiceprints.json"),
                sample_count=5,
                keep_count=3,
                record_func=fake_recorder,
                score_func=fake_scorer,
                enroll_func=fake_enroll,
                embedder=lambda path: [1.0, 0.0],
                output_func=lambda text: None,
            )

            self.assertEqual(len(recorded), 5)
            self.assertEqual(enrolled["speaker_id"], "user_c")
            self.assertEqual(
                [os.path.basename(path) for path in enrolled["audio_paths"]],
                ["sample_1.wav", "sample_2.wav", "sample_4.wav"],
            )
            self.assertEqual(result["samples"], 3)


if __name__ == "__main__":
    unittest.main()
