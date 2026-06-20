"""One-shot local microphone simulation runner."""

import sys

from main import process_one_audio, record_audio


def run_once(
    record_audio_func=record_audio,
    process_audio_func=process_one_audio,
    output_func=print,
    tts_enabled=None,
):
    """Wait for one spoken command, process it, then exit."""
    output_func("[READY] 请对麦克风说一句控制命令")
    for path in record_audio_func():
        output_func(f"[AUDIO] {path}")
        result = process_audio_func(path, tts_enabled=tts_enabled)
        output_func("[DONE] 单次语音仿真结束")
        return result

    result = {"ok": False, "reply": "未获取到音频"}
    output_func(f"[RESULT] {result['reply']}")
    return result


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    tts_enabled = False if "--no-tts" in argv else None
    run_once(tts_enabled=tts_enabled)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
