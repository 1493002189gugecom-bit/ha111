import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(__file__))


class EmotionResponseTests(unittest.TestCase):
    def test_native_emotions_map_to_expected_strategies(self):
        from emotion_response import get_response_strategy

        expected = {
            "SAD": "gentle",
            "ANGRY": "gentle",
            "FEARFUL": "gentle",
            "HAPPY": "positive",
            "DISGUSTED": "cautious",
            "SURPRISED": "cautious",
            "NEUTRAL": "normal",
            "OTHER": "normal",
            "EMO_UNKNOWN": "normal",
        }
        for emotion, strategy in expected.items():
            with self.subTest(emotion=emotion):
                self.assertEqual(get_response_strategy(emotion), strategy)

    def test_missing_or_unsupported_emotion_uses_normal(self):
        from emotion_response import get_response_strategy

        self.assertEqual(get_response_strategy(None), "normal")
        self.assertEqual(get_response_strategy("UNSUPPORTED"), "normal")

    def test_build_emotion_context_preserves_native_label(self):
        from emotion_response import build_emotion_context

        self.assertEqual(
            build_emotion_context({"emotion": "ANGRY"}),
            {"label": "ANGRY", "strategy": "gentle"},
        )

    def test_format_emotion_observation_is_human_readable(self):
        from emotion_response import format_emotion_observation

        self.assertEqual(
            format_emotion_observation(
                {"label": "ANGRY", "strategy": "gentle"}
            ),
            "生气 -> 温和回应",
        )
        self.assertIsNone(format_emotion_observation({"label": None}))

    def test_style_reply_is_deterministic(self):
        from emotion_response import style_reply

        self.assertEqual(style_reply("操作完成", "gentle"), "我在。操作完成")
        self.assertEqual(style_reply("操作完成", "positive"), "好的，操作完成")
        self.assertEqual(style_reply("操作完成", "cautious"), "我明白。操作完成")
        self.assertEqual(style_reply("操作完成", "normal"), "操作完成")
        self.assertEqual(style_reply("我在。操作完成", "gentle"), "我在。操作完成")


if __name__ == "__main__":
    unittest.main()
