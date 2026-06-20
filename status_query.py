"""Query Home Assistant device state."""

import requests

from config import HOME_ASSISTANT_TOKEN, HOME_ASSISTANT_URL
from hamap import get_entity_id
from logger import setup_logger

logger = setup_logger("STATUS_QUERY")


def _headers():
    return {
        "Authorization": f"Bearer {HOME_ASSISTANT_TOKEN}",
        "Content-Type": "application/json",
    }


def get_device_status(device_name, session=None):
    """Return a Home Assistant state object for a configured device."""
    session = session or requests
    entity_id = get_entity_id(device_name)
    if not entity_id:
        logger.warning(f"未配置设备: {device_name}")
        return None

    url = f"{HOME_ASSISTANT_URL}/api/states/{entity_id}"

    try:
        response = session.get(url, headers=_headers(), timeout=5)
    except requests.exceptions.RequestException as error:
        logger.error(f"查询设备状态时发生错误: {error}")
        return None

    if response.status_code == 200:
        logger.info(f"设备状态查询成功: {device_name}")
        return response.json()

    logger.warning(f"设备状态查询失败: {device_name}, 状态码: {response.status_code}")
    return None


def format_status_reply(state):
    """Return a readable Chinese state reply."""
    if not state:
        return "无法查询设备状态"

    device_name = state.get("attributes", {}).get("friendly_name", "设备")
    is_on = state.get("state") == "on"
    if is_on:
        return f"{device_name}当前是开启状态"
    return f"{device_name}当前是关闭状态"
