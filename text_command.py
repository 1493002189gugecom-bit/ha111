"""Text command entry point for testing the smart-home control path."""

import sys

from command_processor import process_intent
from LLM import get_intent


def _no_save(*args, **kwargs):
    return None


def run_text_command(
    text,
    get_intent_func=get_intent,
    control_func=None,
    status_func=None,
    format_func=None,
    weather_status_func=None,
    weather_format_func=None,
    speaker_id="unknown",
):
    """Run one text command and return printable output lines."""
    lines = [f"输入: {text}"]
    intent = get_intent_func(text)
    intent_type = intent.get("type", "invalid") if isinstance(intent, dict) else "invalid"
    lines.append(f"意图: {intent_type}")
    lines.append(f"说话人: {speaker_id}")

    kwargs = {
        "save_func": _no_save,
        "tts_enabled": False,
        "context": {"speaker": {"speaker_id": speaker_id, "source": "text"}},
    }
    if control_func is not None:
        kwargs["control_func"] = control_func
    if status_func is not None:
        kwargs["status_func"] = status_func
    if format_func is not None:
        kwargs["format_func"] = format_func
    if weather_status_func is not None:
        kwargs["weather_status_func"] = weather_status_func
    if weather_format_func is not None:
        kwargs["weather_format_func"] = weather_format_func

    result = process_intent(text, intent, **kwargs)
    lines.append(f"结果: {result.get('reply', result)}")
    if result.get("result", {}).get("entity_id"):
        lines.append(f"实体: {result['result']['entity_id']}")
    return lines


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    if not argv:
        print('用法: python text_command.py "打开挂灯"')
        return 2

    text = " ".join(argv).strip()
    for line in run_text_command(text):
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
