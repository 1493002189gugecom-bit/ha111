import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(__file__))


class AudioEventTests(unittest.TestCase):
    def test_notable_event_preserves_label_and_formats_name(self):
        from audio_event import (
            build_audio_event_context,
            format_audio_event_observation,
        )

        event = build_audio_event_context({"event": "Laughter"})

        self.assertEqual(
            event,
            {"label": "Laughter", "name": "笑声", "notable": True},
        )
        self.assertEqual(format_audio_event_observation(event), "笑声")

    def test_normal_speech_is_preserved_but_hidden_from_console(self):
        from audio_event import (
            build_audio_event_context,
            format_audio_event_observation,
        )

        event = build_audio_event_context({"event": "Speech"})

        self.assertEqual(event["label"], "Speech")
        self.assertFalse(event["notable"])
        self.assertIsNone(format_audio_event_observation(event))

    def test_missing_event_uses_safe_empty_context(self):
        from audio_event import build_audio_event_context

        self.assertEqual(
            build_audio_event_context(None),
            {"label": None, "name": None, "notable": False},
        )


if __name__ == "__main__":
    unittest.main()
