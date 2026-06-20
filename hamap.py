"""Device and action mapping for Home Assistant."""

DEVICE_MAP = {
    "挂灯": "input_boolean.guadeng",
    "空调": "input_boolean.kongtiao",
}

DEVICE_CAPABILITIES = {
    "挂灯": {
        "entity_id": "input_boolean.guadeng",
        "domain": "input_boolean",
        "capabilities": ["turn_on", "turn_off", "query"],
        "description": "可开关的挂灯，用于照明。",
    },
    "空调": {
        "entity_id": "input_boolean.kongtiao",
        "domain": "input_boolean",
        "capabilities": ["turn_on", "turn_off", "increase", "decrease", "query"],
        "description": "调节室内冷热舒适度的空调。decrease 表示让环境更凉或增强制冷；increase 表示减少制冷或让环境更暖。当前是仿真开关，执行层会把降温需求映射为打开虚拟空调。",
    },
}

ACTION_ALIASES = {
    "打开": "turn_on",
    "开启": "turn_on",
    "开": "turn_on",
    "关闭": "turn_off",
    "关掉": "turn_off",
    "关": "turn_off",
    "调高": "increase",
    "调低": "decrease",
    "调亮": "increase",
    "调暗": "decrease",
    "升高": "increase",
    "降低": "decrease",
    "turn_on": "turn_on",
    "turn_off": "turn_off",
    "increase": "increase",
    "decrease": "decrease",
}

DOMAIN_ACTION_SERVICES = {
    "input_boolean": {
        "turn_on": "turn_on",
        "turn_off": "turn_off",
        # Virtual devices do not have numeric state; map semantic changes to a safe switch behavior.
        "increase": "turn_on",
        "decrease": "turn_on",
    },
    "switch": {
        "turn_on": "turn_on",
        "turn_off": "turn_off",
    },
    "light": {
        "turn_on": "turn_on",
        "turn_off": "turn_off",
    },
}

# Backward-compatible names used by older code.
ACTION_MAP = ACTION_ALIASES
SUPPORTED_HA_ACTIONS = DOMAIN_ACTION_SERVICES["input_boolean"]


def normalize_action(action):
    """Return the internal action name for a Chinese or internal action alias."""
    if not action:
        return None
    return ACTION_ALIASES.get(str(action).strip())


def get_entity_id(device_name):
    """Return the Home Assistant entity id for a configured device."""
    if not device_name:
        return None
    return DEVICE_MAP.get(str(device_name).strip())


def get_device_names():
    """Return configured device names."""
    return list(DEVICE_MAP.keys())


def get_device_capabilities():
    """Return model-facing device capability metadata."""
    return [
        {"name": name, **metadata}
        for name, metadata in DEVICE_CAPABILITIES.items()
    ]


def get_service_for_action(entity_id, action):
    """Return the HA service name for an entity domain/action pair."""
    if not entity_id or not action:
        return None
    domain = entity_id.split(".", 1)[0]
    return DOMAIN_ACTION_SERVICES.get(domain, {}).get(action)
