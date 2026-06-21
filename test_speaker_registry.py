import json
import os
import sys
import tempfile
import unittest

import numpy as np
import soundfile as sf

sys.path.insert(0, os.path.dirname(__file__))


class SpeakerRegistryTests(unittest.TestCase):
    def test_load_audio_for_embedding_returns_mono_tensor_and_sample_rate(self):
        from speaker_recognition import _load_audio_for_embedding

        with tempfile.TemporaryDirectory() as temp_dir:
            audio_path = os.path.join(temp_dir, "stereo.wav")
            audio = np.column_stack(
                [
                    np.linspace(-0.2, 0.2, 1600, dtype=np.float32),
                    np.linspace(0.2, -0.2, 1600, dtype=np.float32),
                ]
            )
            sf.write(audio_path, audio, 16000)

            waveform, sample_rate = _load_audio_for_embedding(audio_path)

            self.assertEqual(sample_rate, 16000)
            self.assertEqual(tuple(waveform.shape), (1600,))

    def test_speechbrain_loader_uses_copy_skip_cache_strategy(self):
        from speaker_recognition import _speechbrain_loader_kwargs

        with tempfile.TemporaryDirectory() as temp_dir:
            kwargs = _speechbrain_loader_kwargs(temp_dir)

            self.assertEqual(kwargs["savedir"], temp_dir)
            self.assertEqual(kwargs["local_strategy"].name, "COPY_SKIP_CACHE")
            self.assertTrue(kwargs["fetch_config"].allow_network)

    def test_speechbrain_loader_disables_network_when_local_files_exist(self):
        from speaker_recognition import _speechbrain_loader_kwargs

        with tempfile.TemporaryDirectory() as temp_dir:
            for name in (
                "hyperparams.yaml",
                "embedding_model.ckpt",
                "classifier.ckpt",
                "label_encoder.txt",
                "mean_var_norm_emb.ckpt",
            ):
                with open(os.path.join(temp_dir, name), "w", encoding="utf-8") as file:
                    file.write("x")

            kwargs = _speechbrain_loader_kwargs(temp_dir)
            self.assertFalse(kwargs["fetch_config"].allow_network)

    def test_local_embedding_matches_best_registered_speaker(self):
        from speaker_recognition import identify_speaker

        with tempfile.TemporaryDirectory() as temp_dir:
            registry_path = os.path.join(temp_dir, "voiceprints.json")
            with open(registry_path, "w", encoding="utf-8") as file:
                json.dump(
                    {
                        "user_a": {"embedding": [1.0, 0.0], "samples": 2},
                        "user_b": {"embedding": [-1.0, 0.0], "samples": 2},
                    },
                    file,
                    ensure_ascii=False,
                    indent=2,
                )

            result = identify_speaker(
                "voice/demo.wav",
                provider="local_embedding",
                registry_path=registry_path,
                backend=lambda path: [0.98, 0.02],
                match_threshold=0.6,
            )

            self.assertEqual(result["speaker_id"], "user_a")
            self.assertEqual(result["source"], "local_embedding")
            self.assertGreater(result["score"], 0.9)

    def test_local_embedding_returns_unknown_below_threshold(self):
        from speaker_recognition import identify_speaker

        with tempfile.TemporaryDirectory() as temp_dir:
            registry_path = os.path.join(temp_dir, "voiceprints.json")
            with open(registry_path, "w", encoding="utf-8") as file:
                json.dump(
                    {
                        "user_a": {"embedding": [1.0, 0.0], "samples": 1},
                    },
                    file,
                    ensure_ascii=False,
                    indent=2,
                )

            result = identify_speaker(
                "voice/demo.wav",
                provider="local_embedding",
                registry_path=registry_path,
                backend=lambda path: [0.0, 1.0],
                match_threshold=0.6,
            )

            self.assertEqual(result["speaker_id"], "unknown")
            self.assertEqual(result["source"], "local_embedding")
            self.assertLess(result["score"], 0.6)

    def test_enroll_speaker_persists_mean_embedding(self):
        from speaker_registry import enroll_speaker, load_voiceprints

        with tempfile.TemporaryDirectory() as temp_dir:
            registry_path = os.path.join(temp_dir, "voiceprints.json")

            stored = enroll_speaker(
                "user_c",
                ["voice/a.wav", "voice/b.wav"],
                registry_path=registry_path,
                embedder=lambda path: [1.0, 0.0] if path.endswith("a.wav") else [0.0, 1.0],
            )

            self.assertEqual(stored["speaker_id"], "user_c")
            self.assertEqual(stored["samples"], 2)
            self.assertEqual(stored["embedding"], [0.5, 0.5])

            saved = load_voiceprints(registry_path)
            self.assertEqual(saved["user_c"]["embedding"], [0.5, 0.5])


if __name__ == "__main__":
    unittest.main()
