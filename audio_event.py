"""Audio-event metadata derived from SenseVoice rich-text tags."""

EVENT_NAMES = {
    "Speech": "语音",
    "BGM": "背景音乐",
    "Laughter": "笑声",
    "Applause": "掌声",
    "Cry": "哭声",
    "Sneeze": "喷嚏",
    "Breath": "呼吸声",
    "Cough": "咳嗽",
    "Sing": "歌声",
    "Speech_Noise": "带噪语音",
    "Event_UNK": "未知声音",
}

HIDDEN_EVENTS = {"Speech", "Event_UNK"}


def build_audio_event_context(asr_metadata):
    """Preserve the native event label and attach a display name."""
    metadata = asr_metadata if isinstance(asr_metadata, dict) else {}
    label = metadata.get("event")
    return {
        "label": label,
        "name": EVENT_NAMES.get(label, label),
        "notable": bool(label and label not in HIDDEN_EVENTS),
    }


def format_audio_event_observation(event_context):
    """Return a compact observation for notable events only."""
    if not isinstance(event_context, dict) or not event_context.get("notable"):
        return None
    return event_context.get("name") or event_context.get("label")
