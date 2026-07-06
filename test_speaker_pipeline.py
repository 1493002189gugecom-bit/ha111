import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(__file__))


class SpeakerPipelineTests(unittest.TestCase):
    def test_process_audio_async_queues_emotion_context(self):
        import asyncio
        import queue
        import main

        originals = (
            main.transcribe,
            main.get_last_transcription,
            main.identify_speaker,
            main.result_queue,
        )
        try:
            main.transcribe = lambda path: "turn off the light"
            main.get_last_transcription = lambda: {
                "text": "turn off the light",
                "emotion": "ANGRY",
                "event": "Speech",
            }
            main.identify_speaker = lambda path: {
                "speaker_id": "user_a",
                "source": "placeholder",
            }
            main.result_queue = queue.Queue()

            asyncio.run(main.process_audio_async("voice/test.wav"))
            item = main.result_queue.get_nowait()

            self.assertEqual(
                item["emotion"],
                {"label": "ANGRY", "strategy": "gentle"},
            )
        finally:
            (
                main.transcribe,
                main.get_last_transcription,
                main.identify_speaker,
                main.result_queue,
            ) = originals

    def test_placeholder_speaker_recognizer_uses_filename_hint_then_fallback(self):
        from speaker_recognition import identify_speaker

        hinted = identify_speaker(
            "voice/user_b_sample.wav",
            enabled=True,
            provider="placeholder",
            default_speaker_id="user_a",
        )
        fallback = identify_speaker(
            "voice/audio_001.wav",
            enabled=True,
            provider="placeholder",
            default_speaker_id="user_a",
        )

        self.assertEqual(hinted["speaker_id"], "user_b")
        self.assertEqual(hinted["source"], "placeholder")
        self.assertEqual(fallback["speaker_id"], "user_a")

    def test_process_one_audio_identifies_speaker_before_processing_intent(self):
        import main

        captured = {}
        output = []
        original_transcribe = main.transcribe
        original_get_intent = main.get_intent
        original_process_intent = main.process_intent
        original_identify_speaker = main.identify_speaker
        try:
            main.transcribe = lambda path: "打开挂灯"
            main.identify_speaker = lambda path: {
                "speaker_id": "user_a",
                "source": "placeholder",
                "confidence": 1.0,
            }
            main.get_intent = lambda text: {
                "type": "control",
                "device": "挂灯",
                "action": "turn_on",
            }

            def fake_process_intent(text, intent, **kwargs):
                captured["text"] = text
                captured["intent"] = intent
                captured["context"] = kwargs.get("context")
                return {"ok": True, "reply": "主人，挂灯已打开"}

            main.process_intent = fake_process_intent

            result = main.process_one_audio(
                "voice/test.wav",
                output_func=output.append,
                tts_enabled=False,
            )

            self.assertTrue(result["ok"])
            self.assertEqual(captured["context"]["audio_path"], "voice/test.wav")
            self.assertEqual(captured["context"]["speaker"]["speaker_id"], "user_a")
            self.assertIn("[SPEAKER] user_a (placeholder, 1.00)", output)
        finally:
            main.transcribe = original_transcribe
            main.get_intent = original_get_intent
            main.process_intent = original_process_intent
            main.identify_speaker = original_identify_speaker

    def test_process_intent_checks_speaker_permissions_before_control(self):
        from command_processor import process_intent

        spoken = []
        saves = []
        result = process_intent(
            "关闭空调",
            {"type": "control", "device": "空调", "action": "turn_off"},
            control_func=lambda intent: self.fail("control should not run"),
            speak_func=spoken.append,
            save_func=lambda *args, **kwargs: saves.append((args, kwargs)),
            tts_enabled=True,
            context={"speaker": {"speaker_id": "guest"}},
            profile_func=lambda speaker_id: {
                "speaker_id": speaker_id,
                "name": "访客",
                "permissions": {"control": False},
            },
        )

        self.assertFalse(result["ok"])
        self.assertIn("没有权限", result["reply"])
        self.assertEqual(spoken, [result["reply"]])
        self.assertFalse(saves[0][1]["success"])

    def test_process_intent_uses_profile_name_in_reply(self):
        from command_processor import process_intent

        result = process_intent(
            "打开挂灯",
            {"type": "control", "device": "挂灯", "action": "turn_on"},
            control_func=lambda intent: {
                "ok": True,
                "entity_id": "input_boolean.guadeng",
                "state": "on",
            },
            speak_func=lambda text: None,
            save_func=lambda *args, **kwargs: None,
            tts_enabled=False,
            context={"speaker": {"speaker_id": "user_b"}},
            profile_func=lambda speaker_id: {
                "speaker_id": speaker_id,
                "name": "小王",
                "permissions": {"control": True},
                "preferences": {},
            },
        )

        self.assertEqual(result["reply"], "小王，挂灯已打开")

    def test_history_uses_speaker_scoped_preference(self):
        from command_processor import process_intent

        calls = []
        result = process_intent(
            "查看历史记录",
            {"type": "history"},
            history_func=lambda limit, speaker_id=None: calls.append((limit, speaker_id)) or [
                {"timestamp": "2026-06-20 13:00:00", "text": "打开挂灯"}
            ],
            speak_func=lambda text: None,
            save_func=lambda *args, **kwargs: None,
            tts_enabled=False,
            context={"speaker": {"speaker_id": "guest"}},
            profile_func=lambda speaker_id: {
                "speaker_id": speaker_id,
                "name": "访客",
                "permissions": {"history": True},
                "preferences": {"history_scope": "own"},
            },
        )

        self.assertTrue(result["ok"])
        self.assertEqual(calls, [(5, "guest")])
        self.assertIn("打开挂灯", result["reply"])

    def test_weather_reply_uses_speaker_temperature_preference(self):
        from command_processor import process_intent

        result = process_intent(
            "今天天气怎么样",
            {"type": "weather", "confidence": 0.9},
            weather_status_func=lambda: {
                "state": "sunny",
                "attributes": {"temperature": 30, "humidity": 50},
            },
            weather_format_func=lambda state: "当前天气：晴，温度 30°C，湿度 50%",
            speak_func=lambda text: None,
            save_func=lambda *args, **kwargs: None,
            tts_enabled=False,
            context={"speaker": {"speaker_id": "user_b"}},
            profile_func=lambda speaker_id: {
                "speaker_id": speaker_id,
                "name": "小王",
                "permissions": {"weather": True},
                "preferences": {
                    "temperature_range": {"min": 20, "max": 26}
                },
            },
        )

        self.assertTrue(result["ok"])
        self.assertIn("对你来说现在偏热", result["reply"])


if __name__ == "__main__":
    unittest.main()
