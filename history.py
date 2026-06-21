import json
import os
from datetime import datetime

from logger import setup_logger

logger = setup_logger("HISTORY")

HISTORY_FILE = "command_history.json"


def save_command(text, intent, success=True, context=None):
    """Persist one command record."""
    if not os.path.exists(HISTORY_FILE):
        history = []
    else:
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as file:
                history = json.load(file)
        except Exception:
            history = []

    record = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "text": text,
        "intent": intent,
        "success": success,
    }
    if context is not None:
        record["context"] = context

    history.append(record)
    if len(history) > 100:
        history = history[-100:]

    try:
        with open(HISTORY_FILE, "w", encoding="utf-8") as file:
            json.dump(history, file, ensure_ascii=False, indent=2)
    except Exception as error:
        logger.error(f"保存历史记录失败: {error}")


def get_recent_commands(limit=10, speaker_id=None):
    """Return the latest command records."""
    if not os.path.exists(HISTORY_FILE):
        return []

    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as file:
            history = json.load(file)
        if speaker_id:
            history = [
                item
                for item in history
                if item.get("context", {}).get("speaker", {}).get("speaker_id") == speaker_id
            ]
        return history[-limit:]
    except Exception as error:
        logger.error(f"读取历史记录失败: {error}")
        return []


def clear_history():
    """Clear saved command history."""
    try:
        if os.path.exists(HISTORY_FILE):
            os.remove(HISTORY_FILE)
            logger.info("历史记录已清空")
            return True
        return False
    except Exception as error:
        logger.error(f"清空历史记录失败: {error}")
        return False
