"""Voice assistant runtime entry point."""

import asyncio
import multiprocessing
import queue
import threading
import time
import json

from audio_event import build_audio_event_context, format_audio_event_observation
from command_processor import process_intent
from config import ASR_ENGINE, CONSOLE_OUTPUT
from emotion_response import build_emotion_context, format_emotion_observation
from LLM import get_intent
from logger import setup_logger
from speaker_recognition import identify_speaker

if ASR_ENGINE == "whisper":
    from ASR import transcribe
    from VAD import record_audio
else:
    from sensevoice_asr import get_last_transcription, transcribe
    from silero_vad_recorder import record_audio

logger = setup_logger("MAIN")

audio_queue = queue.Queue()
result_queue = queue.Queue()


def observe(label, value, output_func=print):
    """Print an observable pipeline step for local simulation testing."""
    if CONSOLE_OUTPUT:
        output_func(f"[{label}] {value}")


def format_speaker_observation(speaker):
    speaker_id = speaker.get("speaker_id", "unknown")
    source = speaker.get("source", "unknown")
    score = speaker.get("score", speaker.get("confidence"))
    if score is None:
        return f"{speaker_id} ({source})"
    try:
        return f"{speaker_id} ({source}, {float(score):.2f})"
    except (TypeError, ValueError):
        return f"{speaker_id} ({source})"


def format_intent_observation(intent):
    if not isinstance(intent, dict):
        return str(intent)
    keys = ("type", "device", "action", "confidence", "reason")
    compact = {key: intent[key] for key in keys if key in intent}
    return json.dumps(compact or intent, ensure_ascii=False)


def summarize_result(result):
    if not isinstance(result, dict):
        return str(result)
    reply = result.get("reply")
    if reply:
        return reply
    return json.dumps(result, ensure_ascii=False)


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
        speaker = identify_speaker(path)
        observe("SPEAKER", format_speaker_observation(speaker), output_func=output_func)
        intent = get_intent(text)
        logger.info(f"解析意图: {intent}")
        observe("INTENT", format_intent_observation(intent), output_func=output_func)
        context = {"audio_path": path, "speaker": speaker}
        if ASR_ENGINE != "whisper":
            asr_metadata = get_last_transcription()
            context["asr"] = asr_metadata
            context["emotion"] = build_emotion_context(asr_metadata)
            context["audio_event"] = build_audio_event_context(asr_metadata)
            emotion_display = format_emotion_observation(context["emotion"])
            if emotion_display:
                observe("EMOTION", emotion_display, output_func=output_func)
            event_display = format_audio_event_observation(context["audio_event"])
            if event_display:
                observe("EVENT", event_display, output_func=output_func)
        if tts_enabled is None:
            result = process_intent(text, intent, context=context)
        else:
            result = process_intent(text, intent, tts_enabled=tts_enabled, context=context)
        logger.info(f"处理结果: {summarize_result(result)}")
        observe("RESULT", summarize_result(result), output_func=output_func)
        result.setdefault("speaker", speaker)
        return result
    except Exception as error:
        logger.error(f"[process_one_audio] 异常: {error}", exc_info=True)
        return {"ok": False, "reply": str(error)}


async def process_audio_async(path):
    """Transcribe an audio file in a worker thread."""
    try:
        logger.info(f"开始识别: {path}")
        speaker = await asyncio.to_thread(identify_speaker, path)
        text = await asyncio.to_thread(transcribe, path)
        logger.info(f"识别内容: {text}")
        observe("SPEAKER", format_speaker_observation(speaker))
        observe("ASR", text)
        item = {"audio_path": path, "text": text, "speaker": speaker}
        if ASR_ENGINE != "whisper":
            asr_metadata = get_last_transcription()
            item["asr"] = asr_metadata
            item["emotion"] = build_emotion_context(asr_metadata)
            item["audio_event"] = build_audio_event_context(asr_metadata)
            emotion_display = format_emotion_observation(item["emotion"])
            if emotion_display:
                observe("EMOTION", emotion_display)
            event_display = format_audio_event_observation(item["audio_event"])
            if event_display:
                observe("EVENT", event_display)
        result_queue.put(item)
    except Exception as error:
        logger.error(f"[process_audio_async] 异常: {error}", exc_info=True)


def handle_result():
    """Convert recognized text into an intent and execute it."""
    try:
        while True:
            item = result_queue.get()
            if isinstance(item, dict):
                text = item.get("text", "")
                context = {
                    "audio_path": item.get("audio_path"),
                    "speaker": item.get("speaker", {"speaker_id": "unknown"}),
                }
                if item.get("asr") is not None:
                    context["asr"] = item.get("asr")
                if isinstance(item.get("emotion"), dict):
                    context["emotion"] = item["emotion"]
                if isinstance(item.get("audio_event"), dict):
                    context["audio_event"] = item["audio_event"]
            else:
                text = item
                context = {"speaker": {"speaker_id": "unknown", "source": "legacy"}}
            intent = get_intent(text)
            logger.info(f"解析意图: {intent}")
            observe("INTENT", format_intent_observation(intent))
            result = process_intent(text, intent, context=context)
            logger.info(f"处理结果: {summarize_result(result)}")
            observe("RESULT", summarize_result(result))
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
