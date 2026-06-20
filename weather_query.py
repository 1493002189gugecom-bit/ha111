"""Query Home Assistant weather state."""

import requests

from config import HOME_ASSISTANT_TOKEN, HOME_ASSISTANT_URL, WEATHER_ENTITY_ID
from logger import setup_logger

logger = setup_logger("WEATHER_QUERY")

CONDITION_TEXT = {
    "clear-night": "晴朗夜间",
    "cloudy": "多云",
    "fog": "有雾",
    "hail": "冰雹",
    "lightning": "雷电",
    "lightning-rainy": "雷雨",
    "partlycloudy": "局部多云",
    "pouring": "暴雨",
    "rainy": "下雨",
    "snowy": "下雪",
    "snowy-rainy": "雨夹雪",
    "sunny": "晴",
    "windy": "有风",
    "windy-variant": "大风多云",
    "exceptional": "异常天气",
}


def _headers():
    return {
        "Authorization": f"Bearer {HOME_ASSISTANT_TOKEN}",
        "Content-Type": "application/json",
    }


def get_weather_status(session=None, entity_id=WEATHER_ENTITY_ID):
    """Return the configured Home Assistant weather state object."""
    session = session or requests
    if not entity_id:
        logger.warning("未配置天气实体")
        return None

    url = f"{HOME_ASSISTANT_URL}/api/states/{entity_id}"

    try:
        response = session.get(url, headers=_headers(), timeout=5)
    except requests.exceptions.RequestException as error:
        logger.error(f"查询天气时发生错误: {error}")
        return None

    if response.status_code == 200:
        logger.info(f"天气查询成功: {entity_id}")
        return response.json()

    logger.warning(f"天气查询失败: {entity_id}, 状态码: {response.status_code}")
    return None


def _format_number(value):
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def format_weather_reply(state):
    """Return a readable Chinese weather reply."""
    if not state:
        return "无法查询天气"

    condition = CONDITION_TEXT.get(state.get("state"), state.get("state", "未知"))
    attributes = state.get("attributes", {})
    parts = [f"当前天气：{condition}"]

    temperature = attributes.get("temperature")
    if temperature is not None:
        unit = attributes.get("temperature_unit", "°C")
        parts.append(f"温度 {_format_number(temperature)}{unit}")

    humidity = attributes.get("humidity")
    if humidity is not None:
        parts.append(f"湿度 {_format_number(humidity)}%")

    wind_speed = attributes.get("wind_speed")
    if wind_speed is not None:
        unit = attributes.get("wind_speed_unit", "")
        parts.append(f"风速 {_format_number(wind_speed)}{unit}")

    return "，".join(parts)
