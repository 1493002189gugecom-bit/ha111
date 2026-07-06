"""Core command processing shared by text and voice entry points."""

from config import TTS_ENABLED
from control import control_device
from emotion_response import style_reply
from history import get_recent_commands, save_command
from speaker_profiles import apply_speaker_preferences, get_speaker_profile, is_intent_allowed
from status_query import format_status_reply, get_device_status
from TTS import speak
from weather_query import format_weather_reply, get_weather_status

ACTION_TEXT = {
    "turn_on": "打开",
    "turn_off": "关闭",
    "increase": "调高",
    "decrease": "调低",
}


def get_intent_type(intent):
    return intent.get("type", intent.get("类型", ""))


def get_intent_device(intent):
    return intent.get("device", intent.get("设备", ""))


def get_intent_action(intent):
    return intent.get("action", intent.get("操作", ""))


def action_to_text(action):
    return ACTION_TEXT.get(action, action)


def _maybe_speak(text, speak_func, tts_enabled):
    if tts_enabled:
        speak_func(text)


def _speaker_from_context(context):
    if not isinstance(context, dict):
        return {"speaker_id": "unknown", "source": "missing"}

    speaker = context.get("speaker")
    if isinstance(speaker, dict):
        return {
            "speaker_id": speaker.get("speaker_id", "unknown"),
            "source": speaker.get("source", "context"),
            **speaker,
        }
    if isinstance(speaker, str):
        return {"speaker_id": speaker, "source": "context"}
    return {"speaker_id": "unknown", "source": "missing"}


def _speaker_name(profile):
    return profile.get("name") or "主人"


def _history_scope(profile):
    return profile.get("preferences", {}).get("history_scope", "global")


def _temperature_comment(state, profile):
    attributes = state.get("attributes", {}) if isinstance(state, dict) else {}
    temperature = attributes.get("temperature")
    preferred = profile.get("preferences", {}).get("temperature_range", {})
    minimum = preferred.get("min")
    maximum = preferred.get("max")

    if temperature is None or minimum is None or maximum is None:
        return ""
    if temperature < minimum:
        return "对你来说现在偏冷"
    if temperature > maximum:
        return "对你来说现在偏热"
    return "对你来说现在比较舒适"


def _process_intent_core(
    text,
    intent,
    control_func=control_device,
    status_func=get_device_status,
    format_func=format_status_reply,
    speak_func=speak,
    save_func=save_command,
    history_func=get_recent_commands,
    weather_status_func=get_weather_status,
    weather_format_func=format_weather_reply,
    context=None,
    profile_func=get_speaker_profile,
    permission_func=is_intent_allowed,
    preference_func=apply_speaker_preferences,
    tts_enabled=TTS_ENABLED,
):
    """Process one normalized or legacy intent and return a structured result."""
    if not isinstance(intent, dict):
        reply = "指令解析失败，请重新输入"
        save_func(text, {"type": "invalid", "reason": reply}, success=False, context=context)
        return {"ok": False, "reply": reply, "intent": intent}

    speaker = _speaker_from_context(context)
    profile = profile_func(speaker.get("speaker_id", "unknown"))
    intent_type = get_intent_type(intent)
    device = get_intent_device(intent)
    action = get_intent_action(intent)

    if intent_type in ("invalid", "无效", "无效指令") or "error" in intent:
        reply = intent.get("reason", intent.get("error", "不是智能家居指令"))
        save_func(text, intent, success=False, context=context)
        return {"ok": False, "reply": reply, "intent": intent, "speaker": speaker}

    if intent_type in ("clarify", "澄清", "确认"):
        reply = intent.get("reason", "我不太确定要控制哪个设备或怎么操作")
        # Model clarification reasons are useful in logs but too verbose for TTS.
        save_func(text, intent, success=False, context=context)
        return {"ok": False, "reply": reply, "intent": intent, "speaker": speaker}

    intent = preference_func(intent, profile)
    allowed, denial_reason = permission_func(intent, profile)
    if not allowed:
        reply = denial_reason or "当前用户没有权限执行这条指令"
        _maybe_speak(reply, speak_func, tts_enabled)
        save_func(text, intent, success=False, context=context)
        return {"ok": False, "reply": reply, "intent": intent, "speaker": speaker}

    if intent_type in ("control", "控制"):
        result = control_func(intent)
        if result:
            reply = f"{_speaker_name(profile)}，{device}已{action_to_text(action)}"
            _maybe_speak(reply, speak_func, tts_enabled)
            save_func(text, intent, success=True, context=context)
            return {
                "ok": True,
                "reply": reply,
                "intent": intent,
                "result": result,
                "speaker": speaker,
            }

        error = result.get("error", "控制失败") if isinstance(result, dict) else "控制失败"
        reply = f"{_speaker_name(profile)}，{device}控制失败"
        _maybe_speak(reply, speak_func, tts_enabled)
        save_func(text, intent, success=False, context=context)
        return {
            "ok": False,
            "reply": reply,
            "error": error,
            "intent": intent,
            "result": result,
            "speaker": speaker,
        }

    if intent_type in ("query", "查询"):
        state = status_func(device)
        if state:
            reply = format_func(state)
            _maybe_speak(reply, speak_func, tts_enabled)
            save_func(text, intent, success=True, context=context)
            return {
                "ok": True,
                "reply": reply,
                "intent": intent,
                "state": state,
                "speaker": speaker,
            }

        reply = "无法查询设备状态"
        _maybe_speak(reply, speak_func, tts_enabled)
        save_func(text, intent, success=False, context=context)
        return {"ok": False, "reply": reply, "intent": intent, "speaker": speaker}

    if intent_type in ("weather", "天气", "天气查询"):
        state = weather_status_func()
        if state:
            reply = weather_format_func(state)
            comment = _temperature_comment(state, profile)
            if comment:
                reply = f"{reply}。{comment}"
            _maybe_speak(reply, speak_func, tts_enabled)
            save_func(text, intent, success=True, context=context)
            return {
                "ok": True,
                "reply": reply,
                "intent": intent,
                "state": state,
                "speaker": speaker,
            }

        reply = "无法查询天气"
        _maybe_speak(reply, speak_func, tts_enabled)
        save_func(text, intent, success=False, context=context)
        return {"ok": False, "reply": reply, "intent": intent, "speaker": speaker}

    if intent_type in ("history", "历史"):
        speaker_id = speaker.get("speaker_id") if _history_scope(profile) == "own" else None
        commands = history_func(5, speaker_id=speaker_id)
        if commands:
            reply = "最近5条命令："
            for command in commands:
                reply += f"\n{command['timestamp']}: {command['text']}"
            spoken = f"{_speaker_name(profile)}，历史记录已显示在日志中"
        else:
            reply = "没有历史记录"
            spoken = reply
        _maybe_speak(spoken, speak_func, tts_enabled)
        save_func(text, intent, success=True, context=context)
        return {"ok": True, "reply": reply, "intent": intent, "speaker": speaker}

    reply = f"未知的意图类型: {intent_type}"
    save_func(text, intent, success=False, context=context)
    return {"ok": False, "reply": reply, "intent": intent, "speaker": speaker}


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


def _audio_event_from_context(context):
    if not isinstance(context, dict):
        return {"label": None, "name": None, "notable": False}
    audio_event = context.get("audio_event")
    if not isinstance(audio_event, dict):
        return {"label": None, "name": None, "notable": False}
    return {
        "label": audio_event.get("label"),
        "name": audio_event.get("name"),
        "notable": bool(audio_event.get("notable")),
    }


def process_intent(
    text,
    intent,
    control_func=control_device,
    status_func=get_device_status,
    format_func=format_status_reply,
    speak_func=speak,
    save_func=save_command,
    history_func=get_recent_commands,
    weather_status_func=get_weather_status,
    weather_format_func=format_weather_reply,
    context=None,
    profile_func=get_speaker_profile,
    permission_func=is_intent_allowed,
    preference_func=apply_speaker_preferences,
    tts_enabled=TTS_ENABLED,
):
    """Execute an intent, then style only its user-facing response."""
    emotion = _emotion_from_context(context)
    audio_event = _audio_event_from_context(context)

    def styled_speak(value):
        speak_func(style_reply(value, emotion["strategy"]))

    result = _process_intent_core(
        text,
        intent,
        control_func=control_func,
        status_func=status_func,
        format_func=format_func,
        speak_func=styled_speak,
        save_func=save_func,
        history_func=history_func,
        weather_status_func=weather_status_func,
        weather_format_func=weather_format_func,
        context=context,
        profile_func=profile_func,
        permission_func=permission_func,
        preference_func=preference_func,
        tts_enabled=tts_enabled,
    )
    if isinstance(result, dict):
        if "reply" in result:
            result["reply"] = style_reply(result["reply"], emotion["strategy"])
        result["emotion"] = emotion
        result["audio_event"] = audio_event
    return result
