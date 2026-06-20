"""Core command processing shared by text and voice entry points."""

from config import TTS_ENABLED
from control import control_device
from history import get_recent_commands, save_command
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
    tts_enabled=TTS_ENABLED,
):
    """Process one normalized or legacy intent and return a structured result."""
    if not isinstance(intent, dict):
        reply = "指令解析失败，请重新输入"
        save_func(text, {"type": "invalid", "reason": reply}, success=False)
        return {"ok": False, "reply": reply, "intent": intent}

    intent_type = get_intent_type(intent)
    device = get_intent_device(intent)
    action = get_intent_action(intent)

    if intent_type in ("invalid", "无效", "无效指令") or "error" in intent:
        reply = intent.get("reason", intent.get("error", "不是智能家居指令"))
        save_func(text, intent, success=False)
        return {"ok": False, "reply": reply, "intent": intent}

    if intent_type in ("clarify", "澄清", "确认"):
        reply = intent.get("reason", "我不太确定要控制哪个设备或怎么操作")
        _maybe_speak(reply, speak_func, tts_enabled)
        save_func(text, intent, success=False)
        return {"ok": False, "reply": reply, "intent": intent}

    if intent_type in ("control", "控制"):
        result = control_func(intent)
        if result:
            reply = f"主人，{device}已{action_to_text(action)}"
            _maybe_speak(reply, speak_func, tts_enabled)
            save_func(text, intent, success=True)
            return {"ok": True, "reply": reply, "intent": intent, "result": result}

        error = result.get("error", "控制失败") if isinstance(result, dict) else "控制失败"
        reply = f"主人，{device}控制失败"
        _maybe_speak(reply, speak_func, tts_enabled)
        save_func(text, intent, success=False)
        return {
            "ok": False,
            "reply": reply,
            "error": error,
            "intent": intent,
            "result": result,
        }

    if intent_type in ("query", "查询"):
        state = status_func(device)
        if state:
            reply = format_func(state)
            _maybe_speak(reply, speak_func, tts_enabled)
            save_func(text, intent, success=True)
            return {"ok": True, "reply": reply, "intent": intent, "state": state}

        reply = "无法查询设备状态"
        _maybe_speak(reply, speak_func, tts_enabled)
        save_func(text, intent, success=False)
        return {"ok": False, "reply": reply, "intent": intent}

    if intent_type in ("weather", "天气", "天气查询"):
        state = weather_status_func()
        if state:
            reply = weather_format_func(state)
            _maybe_speak(reply, speak_func, tts_enabled)
            save_func(text, intent, success=True)
            return {"ok": True, "reply": reply, "intent": intent, "state": state}

        reply = "无法查询天气"
        _maybe_speak(reply, speak_func, tts_enabled)
        save_func(text, intent, success=False)
        return {"ok": False, "reply": reply, "intent": intent}

    if intent_type in ("history", "历史"):
        commands = history_func(5)
        if commands:
            reply = "最近5条命令："
            for command in commands:
                reply += f"\n{command['timestamp']}: {command['text']}"
            spoken = "主人，历史记录已显示在日志中"
        else:
            reply = "没有历史记录"
            spoken = reply
        _maybe_speak(spoken, speak_func, tts_enabled)
        save_func(text, intent, success=True)
        return {"ok": True, "reply": reply, "intent": intent}

    reply = f"未知的意图类型: {intent_type}"
    save_func(text, intent, success=False)
    return {"ok": False, "reply": reply, "intent": intent}
