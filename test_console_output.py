import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(__file__))


class ConsoleOutputTests(unittest.TestCase):
    def test_setup_logger_disables_root_propagation(self):
        from logger import setup_logger

        logger = setup_logger("TEST_LOGGER")

        self.assertFalse(logger.propagate)
        self.assertEqual(len(logger.handlers), 2)

    def test_sensevoice_rich_text_is_cleaned_but_metadata_preserved(self):
        from sensevoice_asr import parse_transcription_result

        parsed = parse_transcription_result(
            "<|zh|><|EMO_UNKNOWN|><|Speech|><|withitn|>今天天气怎么样？"
        )

        self.assertEqual(parsed["text"], "今天天气怎么样？")
        self.assertEqual(parsed["language"], "zh")
        self.assertEqual(parsed["emotion"], "EMO_UNKNOWN")
        self.assertEqual(parsed["event"], "Speech")
        self.assertTrue(parsed["itn"])
        self.assertIn("<|EMO_UNKNOWN|>", parsed["raw_text"])

    def test_sensevoice_native_emotions_are_not_misclassified_as_events(self):
        from sensevoice_asr import parse_transcription_result

        emotions = (
            "HAPPY",
            "SAD",
            "ANGRY",
            "NEUTRAL",
            "FEARFUL",
            "DISGUSTED",
            "SURPRISED",
            "OTHER",
            "EMO_UNKNOWN",
        )
        for emotion in emotions:
            with self.subTest(emotion=emotion):
                parsed = parse_transcription_result(
                    f"<|zh|><|{emotion}|><|Speech|><|withitn|>test"
                )
                self.assertEqual(parsed["emotion"], emotion)
                self.assertEqual(parsed["event"], "Speech")
                self.assertEqual(parsed["text"], "test")

    def test_sensevoice_audio_event_is_preserved(self):
        from sensevoice_asr import parse_transcription_result

        parsed = parse_transcription_result(
            "<|zh|><|NEUTRAL|><|Laughter|><|withitn|>hello"
        )

        self.assertEqual(parsed["emotion"], "NEUTRAL")
        self.assertEqual(parsed["event"], "Laughter")

    def test_process_one_audio_formats_speaker_line_with_source(self):
        import main

        output = []
        original_transcribe = main.transcribe
        original_get_intent = main.get_intent
        original_process_intent = main.process_intent
        original_identify_speaker = main.identify_speaker
        try:
            main.transcribe = lambda path: "今天天气怎么样？"
            main.identify_speaker = lambda path: {
                "speaker_id": "user_a",
                "source": "local_embedding",
                "confidence": 0.83,
                "score": 0.83,
            }
            main.get_intent = lambda text: {"type": "weather", "confidence": 0.9}
            main.process_intent = lambda text, intent, **kwargs: {
                "ok": True,
                "reply": "当前天气：晴",
            }

            main.process_one_audio("voice/test.wav", output_func=output.append, tts_enabled=False)

            self.assertIn("[SPEAKER] user_a (local_embedding, 0.83)", output)
            self.assertIn("[ASR] 今天天气怎么样？", output)
        finally:
            main.transcribe = original_transcribe
            main.get_intent = original_get_intent
            main.process_intent = original_process_intent
            main.identify_speaker = original_identify_speaker

    def test_process_one_audio_exposes_emotion_context(self):
        import main

        captured = {}
        output = []
        originals = (
            main.transcribe,
            main.get_last_transcription,
            main.get_intent,
            main.process_intent,
            main.identify_speaker,
        )
        try:
            main.transcribe = lambda path: "turn off the light"
            main.get_last_transcription = lambda: {
                "text": "turn off the light",
                "emotion": "ANGRY",
                "event": "Laughter",
            }
            main.identify_speaker = lambda path: {
                "speaker_id": "user_a",
                "source": "placeholder",
                "confidence": 1.0,
            }
            main.get_intent = lambda text: {
                "type": "control",
                "device": "light",
                "action": "turn_off",
            }

            def fake_process_intent(text, intent, **kwargs):
                captured["context"] = kwargs["context"]
                return {"ok": True, "reply": "light off"}

            main.process_intent = fake_process_intent
            main.process_one_audio(
                "voice/test.wav",
                output_func=output.append,
                tts_enabled=False,
            )

            self.assertEqual(
                captured["context"]["emotion"],
                {"label": "ANGRY", "strategy": "gentle"},
            )
            self.assertIn("[EMOTION] 生气 -> 温和回应", output)
            self.assertIn("[EVENT] 笑声", output)
        finally:
            (
                main.transcribe,
                main.get_last_transcription,
                main.get_intent,
                main.process_intent,
                main.identify_speaker,
            ) = originals


if __name__ == "__main__":
    unittest.main()
