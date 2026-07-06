# SenseVoice Emotion-Aware Response Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Preserve SenseVoiceSmall emotion labels and use deterministic rules to adjust only the current spoken response while leaving intent and Home Assistant execution unchanged.

**Architecture:** `sensevoice_asr.py` parses native rich-text tags into separate metadata fields. A new focused `emotion_response.py` module maps raw emotion labels to response strategies, formats console observations, and styles replies. `main.py` places emotion context into each voice request, while `command_processor.py` applies the strategy only after intent parsing and before TTS/return.

**Tech Stack:** Python 3, FunASR/SenseVoiceSmall rich-text output, standard-library `unittest`

---

### Task 1: Correct SenseVoice Rich-Tag Classification

**Files:**
- Modify: `sensevoice_asr.py:14-43`
- Modify: `test_console_output.py:16-30`

- [ ] **Step 1: Write failing parser tests**

Add table-driven coverage proving every native emotion is classified as an
emotion and common audio events remain events:

```python
def test_sensevoice_native_emotions_are_not_misclassified_as_events(self):
    from sensevoice_asr import parse_transcription_result

    emotions = (
        "HAPPY", "SAD", "ANGRY", "NEUTRAL", "FEARFUL",
        "DISGUSTED", "SURPRISED", "OTHER", "EMO_UNKNOWN",
    )
    for emotion in emotions:
        with self.subTest(emotion=emotion):
            parsed = parse_transcription_result(
                f"<|zh|><|{emotion}|><|Speech|><|withitn|>测试"
            )
            self.assertEqual(parsed["emotion"], emotion)
            self.assertEqual(parsed["event"], "Speech")
            self.assertEqual(parsed["text"], "测试")

def test_sensevoice_audio_event_is_preserved(self):
    from sensevoice_asr import parse_transcription_result

    parsed = parse_transcription_result(
        "<|zh|><|NEUTRAL|><|Laughter|><|withitn|>你好"
    )

    self.assertEqual(parsed["emotion"], "NEUTRAL")
    self.assertEqual(parsed["event"], "Laughter")
```

- [ ] **Step 2: Run tests and verify the current parser fails**

Run:

```powershell
python -m unittest test_console_output.ConsoleOutputTests.test_sensevoice_native_emotions_are_not_misclassified_as_events -v
```

Expected: FAIL because `HAPPY` is currently stored in `event`.

- [ ] **Step 3: Implement explicit tag sets**

Add explicit constants and classify only known fields:

```python
LANGUAGE_TAGS = {"zh", "en", "ja", "ko", "yue", "nospeech"}
EMOTION_TAGS = {
    "HAPPY",
    "SAD",
    "ANGRY",
    "NEUTRAL",
    "FEARFUL",
    "DISGUSTED",
    "SURPRISED",
    "OTHER",
    "EMO_UNKNOWN",
}
EVENT_TAGS = {
    "Speech",
    "BGM",
    "Laughter",
    "Applause",
    "Cry",
    "Sneeze",
    "Breath",
    "Cough",
    "Sing",
    "Speech_Noise",
    "Event_UNK",
}
```

Update the parser loop:

```python
for tag in tags:
    if tag in LANGUAGE_TAGS:
        metadata["language"] = tag
    elif tag in EMOTION_TAGS:
        metadata["emotion"] = tag
    elif tag in EVENT_TAGS:
        metadata["event"] = tag
    elif tag == "withitn":
        metadata["itn"] = True
```

- [ ] **Step 4: Run focused tests**

Run:

```powershell
python -m unittest test_console_output.py -v
```

Expected: all console/parser tests PASS.

- [ ] **Step 5: Commit parser correction**

```powershell
git add sensevoice_asr.py test_console_output.py
git commit -m "fix: parse SenseVoice emotion tags"
```

### Task 2: Add Deterministic Emotion Strategies

**Files:**
- Create: `emotion_response.py`
- Create: `test_emotion_response.py`

- [ ] **Step 1: Write failing strategy tests**

Create tests for complete mapping, fallback, context extraction, display, and
reply styling:

```python
import unittest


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

    def test_style_reply_is_deterministic(self):
        from emotion_response import style_reply

        self.assertEqual(style_reply("操作完成", "gentle"), "我在。操作完成")
        self.assertEqual(style_reply("操作完成", "positive"), "好的，操作完成")
        self.assertEqual(style_reply("操作完成", "cautious"), "我明白。操作完成")
        self.assertEqual(style_reply("操作完成", "normal"), "操作完成")
```

- [ ] **Step 2: Run tests and verify module is missing**

Run:

```powershell
python -m unittest test_emotion_response.py -v
```

Expected: ERROR with `ModuleNotFoundError: No module named 'emotion_response'`.

- [ ] **Step 3: Implement the focused strategy module**

Create:

```python
"""Deterministic response strategies derived from SenseVoice emotion tags."""

EMOTION_TO_STRATEGY = {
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

EMOTION_NAMES = {
    "HAPPY": "开心",
    "SAD": "悲伤",
    "ANGRY": "生气",
    "NEUTRAL": "中性",
    "FEARFUL": "恐惧",
    "DISGUSTED": "厌恶",
    "SURPRISED": "惊讶",
    "OTHER": "其他",
    "EMO_UNKNOWN": "无法判断",
}

STRATEGY_NAMES = {
    "gentle": "温和回应",
    "positive": "积极回应",
    "cautious": "谨慎回应",
    "normal": "正常回应",
}

STYLE_PREFIXES = {
    "gentle": "我在。",
    "positive": "好的，",
    "cautious": "我明白。",
    "normal": "",
}


def get_response_strategy(emotion):
    return EMOTION_TO_STRATEGY.get(emotion, "normal")


def build_emotion_context(asr_metadata):
    metadata = asr_metadata if isinstance(asr_metadata, dict) else {}
    label = metadata.get("emotion")
    return {"label": label, "strategy": get_response_strategy(label)}


def format_emotion_observation(emotion_context):
    if not isinstance(emotion_context, dict) or not emotion_context.get("label"):
        return None
    label = emotion_context["label"]
    strategy = emotion_context.get("strategy", "normal")
    return (
        f"{EMOTION_NAMES.get(label, label)} -> "
        f"{STRATEGY_NAMES.get(strategy, STRATEGY_NAMES['normal'])}"
    )


def style_reply(reply, strategy):
    text = str(reply)
    prefix = STYLE_PREFIXES.get(strategy, "")
    if not prefix or text.startswith(prefix):
        return text
    return f"{prefix}{text}"
```

- [ ] **Step 4: Run focused tests**

Run:

```powershell
python -m unittest test_emotion_response.py -v
```

Expected: all emotion strategy tests PASS.

- [ ] **Step 5: Commit strategy module**

```powershell
git add emotion_response.py test_emotion_response.py
git commit -m "feat: add emotion response strategies"
```

### Task 3: Carry Emotion Through the Voice Pipeline

**Files:**
- Modify: `main.py:10-140`
- Modify: `test_console_output.py`
- Modify: `test_speaker_pipeline.py`

- [ ] **Step 1: Write failing pipeline tests**

Add a direct-call test that supplies an angry ASR result and verifies both the
compact observation and processing context:

```python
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
        main.transcribe = lambda path: "关灯"
        main.get_last_transcription = lambda: {
            "text": "关灯",
            "emotion": "ANGRY",
            "event": "Speech",
        }
        main.identify_speaker = lambda path: {
            "speaker_id": "user_a",
            "source": "placeholder",
            "confidence": 1.0,
        }
        main.get_intent = lambda text: {
            "type": "control",
            "device": "挂灯",
            "action": "turn_off",
        }

        def fake_process_intent(text, intent, **kwargs):
            captured["context"] = kwargs["context"]
            return {"ok": True, "reply": "挂灯已关闭"}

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
    finally:
        (
            main.transcribe,
            main.get_last_transcription,
            main.get_intent,
            main.process_intent,
            main.identify_speaker,
        ) = originals
```

Add coverage for the asynchronous ASR path:

```python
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
        main.transcribe = lambda path: "关灯"
        main.get_last_transcription = lambda: {
            "text": "关灯",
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
```

- [ ] **Step 2: Run focused tests and verify failure**

Run:

```powershell
python -m unittest test_console_output.py test_speaker_pipeline.py -v
```

Expected: FAIL because `main.py` does not create or display emotion context.

- [ ] **Step 3: Wire strategy construction into both voice paths**

Import:

```python
from emotion_response import build_emotion_context, format_emotion_observation
```

After retrieving ASR metadata in `process_one_audio`, build and store emotion
context:

```python
asr_metadata = get_last_transcription()
context["asr"] = asr_metadata
context["emotion"] = build_emotion_context(asr_metadata)
emotion_display = format_emotion_observation(context["emotion"])
if emotion_display:
    observe("EMOTION", emotion_display, output_func=output_func)
```

In `process_audio_async`, add the same derived value to the queued item:

```python
asr_metadata = get_last_transcription()
item["asr"] = asr_metadata
item["emotion"] = build_emotion_context(asr_metadata)
emotion_display = format_emotion_observation(item["emotion"])
if emotion_display:
    observe("EMOTION", emotion_display)
```

In `handle_result`, copy a dict-valued `item["emotion"]` into `context`.

- [ ] **Step 4: Run focused pipeline tests**

Run:

```powershell
python -m unittest test_console_output.py test_speaker_pipeline.py -v
```

Expected: all parser, console, and speaker pipeline tests PASS.

- [ ] **Step 5: Commit voice-pipeline wiring**

```powershell
git add main.py test_console_output.py test_speaker_pipeline.py
git commit -m "feat: carry emotion through voice pipeline"
```

### Task 4: Style Replies Without Changing Device Execution

**Files:**
- Modify: `command_processor.py:1-205`
- Modify: `test_emotion_response.py`
- Modify: `test_speaker_pipeline.py`

- [ ] **Step 1: Write failing integration and safety tests**

Verify the returned and spoken reply is styled, while the exact normalized
intent passed to the device control function remains unchanged:

```python
def test_emotion_styles_reply_without_changing_control_intent(self):
    from command_processor import process_intent

    received = []
    spoken = []
    intent = {"type": "control", "device": "挂灯", "action": "turn_off"}

    result = process_intent(
        "关灯",
        intent,
        control_func=lambda value: received.append(value.copy()) or {"ok": True},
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
    )

    self.assertEqual(received, [intent])
    self.assertTrue(result["reply"].startswith("我在。"))
    self.assertEqual(spoken, [result["reply"]])
    self.assertEqual(result["emotion"]["label"], "ANGRY")
```

Also verify missing emotion context leaves an existing reply byte-for-byte
unchanged.

- [ ] **Step 2: Run the safety test and verify failure**

Run:

```powershell
python -m unittest test_emotion_response.py -v
```

Expected: FAIL because `process_intent` does not yet apply emotion strategy.

- [ ] **Step 3: Apply styling only after intent and device processing**

Import `style_reply` and add focused helpers:

```python
from emotion_response import style_reply


def _emotion_from_context(context):
    if not isinstance(context, dict):
        return {"label": None, "strategy": "normal"}
    emotion = context.get("emotion")
    if not isinstance(emotion, dict):
        return {"label": None, "strategy": "normal"}
    return {
        "label": emotion.get("label"),
        "strategy": emotion.get("strategy", "normal"),
    }


def _style_reply_for_context(reply, context):
    emotion = _emotion_from_context(context)
    return style_reply(reply, emotion["strategy"]), emotion
```

At each response branch, style the completed reply immediately before TTS and
return:

```python
reply, emotion = _style_reply_for_context(reply, context)
_maybe_speak(reply, speak_func, tts_enabled)
```

Include `"emotion": emotion` in each structured result. Do not pass emotion to
`get_intent`, `control_func`, `status_func`, weather functions, permission
checks, or device preference logic.

- [ ] **Step 4: Run feature and regression tests**

Run:

```powershell
python -m unittest test_emotion_response.py test_console_output.py test_speaker_pipeline.py -v
python -m unittest discover -v
python -m py_compile sensevoice_asr.py emotion_response.py main.py command_processor.py
```

Expected: all tests PASS and compilation exits with code 0.

- [ ] **Step 5: Commit completed feature**

```powershell
git add command_processor.py test_emotion_response.py test_speaker_pipeline.py docs/superpowers/specs/2026-07-06-sensevoice-emotion-response-design.md
git commit -m "feat: adapt replies to SenseVoice emotion"
```
