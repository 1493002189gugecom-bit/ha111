"""Control Home Assistant devices from normalized intents."""

import requests

from config import HOME_ASSISTANT_TOKEN, HOME_ASSISTANT_URL
from hamap import get_entity_id, get_service_for_action, normalize_action
from logger import setup_logger

logger = setup_logger("CONTROL")


class ControlResult(dict):
    """Dict result that remains compatible with old boolean checks."""

    def __bool__(self):
        return bool(self.get("ok"))


def _result(ok, entity_id=None, state=None, error=None):
    return ControlResult(
        {
            "ok": ok,
            "entity_id": entity_id,
            "state": state,
            "error": error,
        }
    )


def _headers():
    return {
        "Authorization": f"Bearer {HOME_ASSISTANT_TOKEN}",
        "Content-Type": "application/json",
    }


def _normalize_control_intent(intent):
    device = intent.get("device", intent.get("设备"))
    raw_action = intent.get("action", intent.get("操作"))
    return device, normalize_action(raw_action), raw_action


def control_device(intent, session=None):
    """Control a configured Home Assistant entity.

    Returns a structured result:
    {"ok": bool, "entity_id": str|None, "state": str|None, "error": str|None}
    """
    session = session or requests
    device, action, raw_action = _normalize_control_intent(intent)

    entity_id = get_entity_id(device)
    if not entity_id:
        return _result(False, error=f"未配置设备：{device}")

    service = get_service_for_action(entity_id, action)
    if not service:
        return _result(False, entity_id=entity_id, error=f"当前设备暂不支持动作：{raw_action}")

    domain = entity_id.split(".", 1)[0]
    url = f"{HOME_ASSISTANT_URL}/api/services/{domain}/{service}"
    data = {"entity_id": entity_id}

    try:
        response = session.post(
            url,
            headers=_headers(),
            json=data,
            timeout=5,
        )
    except requests.exceptions.RequestException as error:
        logger.error(f"控制设备时发生错误: {error}")
        return _result(False, entity_id=entity_id, error=f"Home Assistant 无法连接：{error}")

    if response.status_code not in (200, 201):
        logger.warning(f"设备控制失败: {device} {action}, 状态码: {response.status_code}")
        return _result(False, entity_id=entity_id, error=f"Home Assistant 控制失败：HTTP {response.status_code}")

    state = "on" if service == "turn_on" else "off"
    logger.info(f"设备控制成功: {device} {action}")
    return _result(True, entity_id=entity_id, state=state)
