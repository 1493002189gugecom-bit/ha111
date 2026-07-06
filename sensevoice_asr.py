"""
SenseVoice Chinese ASR module.
Replaces ASR.py (Whisper) with FunASR SenseVoiceSmall for better Chinese accuracy.

Interface:
    transcribe(file_path: str) -> str  -- returns cleaned transcribed text
"""

import re

from logger import setup_logger

logger = setup_logger("ASR")

_model = None
_LAST_TRANSCRIPTION = None

LANGUAGE_TAGS = {"zh", "en", "ja", "ko", "yue", "nospeech"}
EMOTION_TAGS = {
    "HAPPY",
    "SAD",
    "ANGRY",
    "NEUTRAL",
    "FEARFUL",
    "DISGUSTED",
    "SURPRISED",
    "OTHER",
    "EMO_UNKNOWN",
}
EVENT_TAGS = {
    "Speech",
    "BGM",
    "Laughter",
    "Applause",
    "Cry",
    "Sneeze",
    "Breath",
    "Cough",
    "Sing",
    "Speech_Noise",
    "Event_UNK",
}


def parse_transcription_result(text):
    """Split SenseVoice rich-text tags from user-facing text."""
    raw_text = (text or "").strip()
    tags = re.findall(r"<\|([^|]+)\|>", raw_text)
    cleaned = re.sub(r"<\|[^|]+\|>", "", raw_text).strip()

    metadata = {
        "raw_text": raw_text,
        "text": cleaned,
        "language": None,
        "emotion": None,
        "event": None,
        "itn": False,
    }
    for tag in tags:
        if tag in LANGUAGE_TAGS:
            metadata["language"] = tag
        elif tag in EMOTION_TAGS:
            metadata["emotion"] = tag
        elif tag in EVENT_TAGS:
            metadata["event"] = tag
        elif tag == "withitn":
            metadata["itn"] = True
    return metadata


def get_last_transcription():
    return _LAST_TRANSCRIPTION


def _load_model():
    """Lazy-load SenseVoice model (downloaded on first call)."""
    global _model
    try:
        from funasr import AutoModel
    except ImportError:
        raise ImportError("funasr not installed. Run: pip install funasr")

    logger.info("Loading SenseVoice model (第一次加载需要下载~40MB)...")
    _model = AutoModel(
        model="iic/SenseVoiceSmall",
        disable_update=True,
    )
    logger.info("SenseVoice model loaded")
    return _model


def transcribe(file_path: str) -> str:
    """
    Transcribe an audio file to Chinese text using SenseVoice.

    Returns cleaned user-facing text, while retaining rich tags in metadata.
    """
    global _model, _LAST_TRANSCRIPTION
    if _model is None:
        _load_model()

    logger.info(f"开始语音识别: {file_path}")
    try:
        result = _model.generate(
            input=file_path,
            language="zh",
            use_itn=True,
        )
        parsed = parse_transcription_result(result[0]["text"])
        _LAST_TRANSCRIPTION = parsed
        logger.info(f"识别结果: {parsed['text']}")
        logger.debug(f"识别原文: {parsed['raw_text']}")
        return parsed["text"]
    except Exception as error:
        logger.error(f"语音识别失败: {error}", exc_info=True)
        _LAST_TRANSCRIPTION = None
        return ""
