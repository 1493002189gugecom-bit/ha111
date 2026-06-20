"""Voice assistant runtime entry point."""

import asyncio
import multiprocessing
import queue
import threading
import time

from command_processor import process_intent
from config import ASR_ENGINE, CONSOLE_OUTPUT
from LLM import get_intent
from logger import setup_logger

if ASR_ENGINE == "whisper":
    from ASR import transcribe
    from VAD import record_audio
else:
    from sensevoice_asr import transcribe
    from silero_vad_recorder import record_audio

logger = setup_logger("MAIN")

audio_queue = queue.Queue()
result_queue = queue.Queue()


def observe(label, value, output_func=print):
    """Print an observable pipeline step for local simulation testing."""
    if CONSOLE_OUTPUT:
        output_func(f"[{label}] {value}")


def listen_loop():
    """Record speech segments and place audio paths onto the queue."""
    try:
        for path in record_audio():
            logger.info(f"录音完成，放入队列: {path}")
            audio_queue.put(path)
    except Exception as error:
        logger.error(f"[listen_loop] 异常: {error}", exc_info=True)


def process_one_audio(path, output_func=print, tts_enabled=None):
    """Process a single audio file. Kept as a direct-call helper."""
    try:
        logger.info(f"开始识别: {path}")
        text = transcribe(path)
        logger.info(f"识别内容: {text}")
        observe("ASR", text, output_func=output_func)
        intent = get_intent(text)
        logger.info(f"解析意图: {intent}")
        observe("INTENT", intent, output_func=output_func)
        if tts_enabled is None:
            result = process_intent(text, intent)
        else:
            result = process_intent(text, intent, tts_enabled=tts_enabled)
        logger.info(f"处理结果: {result}")
        observe("RESULT", result.get("reply", result), output_func=output_func)
        return result
    except Exception as error:
        logger.error(f"[process_one_audio] 异常: {error}", exc_info=True)
        return {"ok": False, "reply": str(error)}


async def process_audio_async(path):
    """Transcribe an audio file in a worker thread."""
    try:
        logger.info(f"开始识别: {path}")
        text = await asyncio.to_thread(transcribe, path)
        logger.info(f"识别内容: {text}")
        observe("ASR", text)
        result_queue.put(text)
    except Exception as error:
        logger.error(f"[process_audio_async] 异常: {error}", exc_info=True)


def handle_result():
    """Convert recognized text into an intent and execute it."""
    try:
        while True:
            text = result_queue.get()
            intent = get_intent(text)
            logger.info(f"解析意图: {intent}")
            observe("INTENT", intent)
            result = process_intent(text, intent)
            logger.info(f"处理结果: {result}")
            observe("RESULT", result.get("reply", result))
    except Exception as error:
        logger.error(f"[handle_result] 异常: {error}", exc_info=True)


def process_loop():
    """Consume audio paths and run ASR asynchronously."""
    try:
        async def runner():
            while True:
                path = audio_queue.get()
                if path:
                    await process_audio_async(path)

        asyncio.run(runner())
    except Exception as error:
        logger.error(f"[process_loop] 异常: {error}", exc_info=True)


def main():
    multiprocessing.freeze_support()
    threading.Thread(target=process_loop, daemon=True).start()
    threading.Thread(target=listen_loop, daemon=True).start()
    threading.Thread(target=handle_result, daemon=True).start()

    logger.info("语音助手启动，Ctrl+C 退出")

    try:
        while True:
            time.sleep(0.1)
    except KeyboardInterrupt:
        logger.info("再见主人")
        print("再见主人")


if __name__ == "__main__":
    main()
