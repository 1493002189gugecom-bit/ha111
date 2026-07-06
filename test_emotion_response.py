import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(__file__))


class EmotionResponseTests(unittest.TestCase):
    def test_process_intent_preserves_public_signature(self):
        import inspect

        from command_processor import process_intent

        self.assertEqual(
            list(inspect.signature(process_intent).parameters),
            [
                "text",
                "intent",
                "control_func",
                "status_func",
                "format_func",
                "speak_func",
                "save_func",
                "history_func",
                "weather_status_func",
                "weather_format_func",
                "context",
                "profile_func",
                "permission_func",
                "preference_func",
                "tts_enabled",
            ],
        )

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

    def test_emotion_styles_reply_without_changing_control_intent(self):
        from command_processor import process_intent

        received = []
        spoken = []
        intent = {"type": "control", "device": "挂灯", "action": "turn_off"}

        result = process_intent(
            "关灯",
            intent,
            control_func=lambda value: received.append(value.copy())
            or {"ok": True},
            speak_func=spoken.append,
            save_func=lambda *args, **kwargs: None,
            tts_enabled=True,
            context={
                "speaker": {"speaker_id": "user_a"},
                "emotion": {"label": "ANGRY", "strategy": "gentle"},
            },
            profile_func=lambda speaker_id: {
                "speaker_id": speaker_id,
                "name": "主人",
                "permissions": {"control": True},
                "preferences": {},
            },
            permission_func=lambda value, profile: (True, None),
            preference_func=lambda value, profile: value,
        )

        self.assertEqual(received, [intent])
        self.assertTrue(result["reply"].startswith("我在。"))
        self.assertEqual(spoken, [result["reply"]])
        self.assertEqual(result["emotion"]["label"], "ANGRY")

    def test_missing_emotion_context_preserves_existing_reply(self):
        from command_processor import process_intent

        result = process_intent(
            "关灯",
            {"type": "control", "device": "挂灯", "action": "turn_off"},
            control_func=lambda value: {"ok": True},
            speak_func=lambda text: None,
            save_func=lambda *args, **kwargs: None,
            tts_enabled=False,
            context={"speaker": {"speaker_id": "user_a"}},
            profile_func=lambda speaker_id: {
                "speaker_id": speaker_id,
                "name": "主人",
                "permissions": {"control": True},
                "preferences": {},
            },
            permission_func=lambda value, profile: (True, None),
            preference_func=lambda value, profile: value,
        )

        self.assertEqual(result["reply"], "主人，挂灯已关闭")
        self.assertEqual(
            result["emotion"],
            {"label": None, "strategy": "normal"},
        )


if __name__ == "__main__":
    unittest.main()
