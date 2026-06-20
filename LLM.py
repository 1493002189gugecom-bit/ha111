"""DeepSeek-backed intent recognition for smart-home commands."""

import json
import re
import time

import requests

from config import DEEPSEEK_API_KEY, DEEPSEEK_API_URL
from hamap import DEVICE_MAP, get_device_capabilities, normalize_action
from logger import setup_logger

logger = setup_logger("LLM")

MIN_CONFIDENCE = 0.65

TYPE_ALIASES = {
    "control": "control",
    "query": "query",
    "history": "history",
    "weather": "weather",
    "weather_query": "weather",
    "clarify": "clarify",
    "invalid": "invalid",
    "控制": "control",
    "查询": "query",
    "历史": "history",
    "天气": "weather",
    "天气查询": "weather",
    "澄清": "clarify",
    "确认": "clarify",
    "无效": "invalid",
    "无效指令": "invalid",
}


def extract_json_object(content):
    """Extract a JSON object from a model response."""
    if not isinstance(content, str):
        raise ValueError("模型回复不是字符串")

    text = content.strip()
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if fenced:
        text = fenced.group(1)
    else:
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1 or end < start:
            raise ValueError("模型没有返回 JSON 对象")
        text = text[start : end + 1]

    return json.loads(text)


def _copy_optional_fields(source, target):
    for key in ("confidence", "reason"):
        if key in source:
            target[key] = source[key]
    return target


def _confidence(raw):
    value = raw.get("confidence")
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _clarify(raw, default_reason="我不太确定要控制哪个设备或怎么操作"):
    result = {
        "type": "clarify",
        "reason": raw.get("reason", raw.get("原因", default_reason)),
    }
    confidence = _confidence(raw)
    if confidence is not None:
        result["confidence"] = confidence
    return result


def normalize_intent(raw):
    """Normalize model output to the internal intent schema."""
    if isinstance(raw, str):
        if raw.strip() == "无效指令":
            return {"type": "invalid", "reason": "不是智能家居指令"}
        return {"type": "invalid", "reason": "模型返回了非 JSON 指令"}

    if not isinstance(raw, dict):
        return {"type": "invalid", "reason": "模型返回格式无效"}

    intent_type = raw.get("type", raw.get("类型", "invalid"))
    intent_type = TYPE_ALIASES.get(str(intent_type).strip(), "invalid")

    confidence = _confidence(raw)
    if intent_type in ("control", "query", "weather") and confidence is not None and confidence < MIN_CONFIDENCE:
        return _clarify(raw)

    if intent_type == "clarify":
        return _clarify(raw)

    if intent_type == "invalid":
        result = {
            "type": "invalid",
            "reason": raw.get("reason", raw.get("原因", "不是智能家居指令")),
        }
        return _copy_optional_fields(raw, result)

    if intent_type == "history":
        return _copy_optional_fields(raw, {"type": "history"})

    if intent_type == "weather":
        return _copy_optional_fields(raw, {"type": "weather"})

    device = raw.get("device", raw.get("设备"))
    if not device:
        return _clarify(raw, "缺少设备名称")
    device = str(device).strip()
    if device not in DEVICE_MAP:
        result = {"type": "invalid", "reason": f"未配置设备：{device}"}
        return _copy_optional_fields(raw, result)

    if intent_type == "query":
        return _copy_optional_fields(raw, {"type": "query", "device": device})

    if intent_type == "control":
        action = normalize_action(raw.get("action", raw.get("操作")))
        if not action:
            return _clarify(raw, "缺少或不支持的动作")
        result = {"type": "control", "device": device, "action": action}
        return _copy_optional_fields(raw, result)

    return {"type": "invalid", "reason": "未知意图类型"}


def build_prompt(text):
    """Build a strict JSON-only prompt from configured device capabilities."""
    capabilities = json.dumps(get_device_capabilities(), ensure_ascii=False, indent=2)
    return f"""你是智能家居语音助手的意图解析器。请只输出一个 JSON 对象，不要输出解释、Markdown 或代码块。

用户指令：{text}

设备能力：
{capabilities}

你的任务：
- 根据用户的真实目标和设备能力做语义推断，不要只做关键词匹配。
- 可以把人的自然表达理解成设备目标，例如舒适度、亮度、开关、状态查询。
- 用户询问天气、温度、下雨、风、冷不冷、热不热等外部天气信息时，输出 weather；天气信息由 Home Assistant 天气实体提供。
- action 表示用户希望设备达到的方向：turn_on/turn_off 是开关，increase/decrease 是增强或降低设备相关效果。
- 对空调这类冷热设备，decrease 表示降低体感温度或增强制冷；increase 表示升高体感温度或减少制冷。
- 不要假设设备清单之外的设备存在。
- 如果用户意图、目标设备或动作不确定，输出 clarify，不要输出 control。
- 如果和智能家居无关，输出 invalid。
- confidence 必须是 0 到 1 的数字；低于 {MIN_CONFIDENCE} 时应输出 clarify。

输出 JSON 结构：
- 控制设备：{{"type": "control", "device": "设备名", "action": "turn_on|turn_off|increase|decrease", "confidence": 0.0, "reason": "一句话说明"}}
- 查询状态：{{"type": "query", "device": "设备名", "confidence": 0.0, "reason": "一句话说明"}}
- 天气查询：{{"type": "weather", "confidence": 0.0, "reason": "一句话说明"}}
- 查看历史：{{"type": "history", "confidence": 0.0, "reason": "一句话说明"}}
- 需要确认：{{"type": "clarify", "reason": "需要用户确认的问题", "confidence": 0.0}}
- 无关指令：{{"type": "invalid", "reason": "不是智能家居指令", "confidence": 0.0}}
"""


def get_intent(text):
    """Parse user text into a normalized intent dict."""
    headers = {
        "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": "deepseek-chat",
        "messages": [{"role": "user", "content": build_prompt(text)}],
        "temperature": 0,
        "max_tokens": 180,
    }

    for attempt in range(2):
        try:
            response = requests.post(
                DEEPSEEK_API_URL,
                headers=headers,
                json=payload,
                timeout=8,
            )
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"].strip()
            logger.debug(f"模型原始回复: {content}")
            return normalize_intent(extract_json_object(content))
        except requests.exceptions.RequestException as error:
            if attempt == 0:
                logger.warning(f"DeepSeek API 请求失败，准备重试: {error}")
                time.sleep(0.3)
                continue
            logger.error(f"DeepSeek API 请求失败: {error}")
            return {"type": "clarify", "reason": "DeepSeek API 请求失败，未执行设备控制"}
        except (KeyError, json.JSONDecodeError, ValueError) as error:
            logger.error(f"意图解析失败: {error}")
            return {"type": "clarify", "reason": f"意图解析失败，未执行设备控制：{error}"}

    return {"type": "clarify", "reason": "DeepSeek API 请求失败，未执行设备控制"}
