"""
SenseVoice Chinese ASR module.
Replaces ASR.py (Whisper) with FunASR SenseVoiceSmall for better Chinese accuracy.

Interface:
    transcribe(file_path: str) -> str  -- returns transcribed text
"""

from logger import setup_logger

logger = setup_logger("ASR")

_model = None


def _load_model():
    """Lazy-load SenseVoice model (downloaded on first call)."""
    global _model
    try:
        from funasr import AutoModel
    except ImportError:
        raise ImportError(
            "funasr not installed. Run: pip install funasr"
        )

    logger.info("Loading SenseVoice model (第一次加载需要下载~40MB)...")
    _model = AutoModel(
        model="iic/SenseVoiceSmall",
        disable_update=True,  # 只推理，不自动更新
    )
    logger.info("SenseVoice model loaded")
    return _model


def transcribe(file_path: str) -> str:
    """
    Transcribe an audio file to Chinese text using SenseVoice.

    Args:
        file_path: Path to WAV audio file (16kHz, mono, float32).

    Returns:
        Transcribed text string, stripped of leading/trailing whitespace.
    """
    global _model
    if _model is None:
        _load_model()

    logger.info(f"开始语音识别: {file_path}")
    try:
        result = _model.generate(
            input=file_path,
            language="zh",       # Force Chinese
            use_itn=True,        # Inverse text normalization (123→一二三)
        )
        # The result is a list of dicts: [{"text": "...", ...}]
        text = result[0]["text"].strip()
        logger.info(f"识别结果: {text}")
        return text
    except Exception as e:
        logger.error(f"语音识别失败: {e}", exc_info=True)
        return ""
