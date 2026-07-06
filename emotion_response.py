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
    """Map a native emotion label to a stable response strategy."""
    return EMOTION_TO_STRATEGY.get(emotion, "normal")


def build_emotion_context(asr_metadata):
    """Build per-utterance emotion context without changing ASR metadata."""
    metadata = asr_metadata if isinstance(asr_metadata, dict) else {}
    label = metadata.get("emotion")
    return {"label": label, "strategy": get_response_strategy(label)}


def format_emotion_observation(emotion_context):
    """Return a compact console summary, or None when no label is available."""
    if not isinstance(emotion_context, dict) or not emotion_context.get("label"):
        return None
    label = emotion_context["label"]
    strategy = emotion_context.get("strategy", "normal")
    return (
        f"{EMOTION_NAMES.get(label, label)} -> "
        f"{STRATEGY_NAMES.get(strategy, STRATEGY_NAMES['normal'])}"
    )


def style_reply(reply, strategy):
    """Apply a deterministic, idempotent response prefix."""
    text = str(reply)
    prefix = STYLE_PREFIXES.get(strategy, "")
    if not prefix or text.startswith(prefix):
        return text
    return f"{prefix}{text}"
