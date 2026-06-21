"""Speaker profiles and preference hooks."""

from copy import deepcopy


DEFAULT_PROFILE = {
    "speaker_id": "unknown",
    "name": "访客",
    "permissions": {
        "control": True,
        "query": True,
        "weather": True,
        "history": False,
    },
    "preferences": {
        "history_scope": "own",
        "temperature_range": {"min": 20, "max": 26},
    },
}

SPEAKER_PROFILES = {
    "user_a": {
        "speaker_id": "user_a",
        "name": "主人",
        "permissions": {
            "control": True,
            "query": True,
            "weather": True,
            "history": True,
        },
        "preferences": {
            "history_scope": "global",
            "temperature_range": {"min": 20, "max": 25},
        },
    },
    "user_b": {
        "speaker_id": "user_b",
        "name": "小王",
        "permissions": {
            "control": True,
            "query": True,
            "weather": True,
            "history": True,
        },
        "preferences": {
            "history_scope": "own",
            "temperature_range": {"min": 22, "max": 27},
        },
    },
    "guest": DEFAULT_PROFILE,
    "unknown": DEFAULT_PROFILE,
}


def normalize_speaker_id(speaker_id, default="unknown"):
    if not speaker_id:
        return default
    return str(speaker_id).strip().lower() or default


def get_speaker_profile(speaker_id):
    normalized = normalize_speaker_id(speaker_id)
    profile = deepcopy(SPEAKER_PROFILES.get(normalized, DEFAULT_PROFILE))
    profile["speaker_id"] = normalized
    return profile


def apply_speaker_preferences(intent, profile):
    """Return a copy so later preference tuning can mutate safely."""
    _ = profile
    return dict(intent)


def is_intent_allowed(intent, profile):
    intent_type = intent.get("type", intent.get("类型", "invalid"))
    permissions = profile.get("permissions", {})
    allowed = permissions.get(intent_type, True)
    if allowed:
        return True, None

    name = profile.get("name") or profile.get("speaker_id", "该用户")
    if intent_type == "control":
        return False, f"{name}没有权限控制设备"
    if intent_type == "history":
        return False, f"{name}没有权限查看历史记录"
    return False, f"{name}没有权限执行这个操作"
