"""
Silero VAD-based voice activity detection.
Replaces VAD.py with neural-network VAD for better accuracy.

Interface:
    record_audio() -> Generator[str]  -- yields WAV file paths
"""

import os
import time
import math
import numpy as np
import sounddevice as sd
import soundfile as sf
from collections import deque
from logger import setup_logger

logger = setup_logger("VAD")


def _frame_samples_for_silero(sr, frame_duration):
    """Return a block size long enough for Silero's minimum chunk length."""
    min_samples = math.ceil(sr / 31.25)
    return max(int(sr * frame_duration), min_samples)


def _load_silero_vad():
    """Lazy-load Silero VAD model (downloaded on first call)."""
    try:
        from silero_vad import load_silero_vad, VADIterator
    except ImportError:
        raise ImportError(
            "silero-vad not installed. Run: pip install silero-vad onnxruntime"
        )

    model = load_silero_vad()
    return model, VADIterator


def record_audio():
    """
    Generator that yields paths to WAV files containing detected speech.

    Uses Silero VAD to detect speech segments. Waits for speech to start,
    records until speech ends + silence_timeout seconds of silence,
    saves the segment, and yields the file path.

    Yields:
        str: Path to the saved WAV file.
    """
    # --- Config ---
    sr = 16000
    frame_duration = 0.03  # 30ms frames
    frame_samples = _frame_samples_for_silero(sr, frame_duration)
    silence_timeout = 1.2  # seconds of silence before declaring end-of-speech
    pre_buffer_duration = 0.5  # seconds of audio kept before speech start
    save_path = "voice"
    os.makedirs(save_path, exist_ok=True)

    # Pre-buffer for audio before VAD trigger
    pre_buffer = deque(maxlen=int(pre_buffer_duration / frame_duration))

    # --- Load model (lazy) ---
    logger.info("Loading Silero VAD model...")
    model_cls, vad_iterator_cls = _load_silero_vad()
    model = model_cls
    logger.info("Silero VAD model loaded")

    # State
    vad_iterator = vad_iterator_cls(model, threshold=0.5)
    recording = []  # accumulated audio samples during speech
    recording_active = False
    silence_start = None
    speech_duration = 0.0
    done = False
    filename = None

    def audio_callback(indata, frames, time_info, status):
        nonlocal recording, recording_active, silence_start, speech_duration
        nonlocal done, filename

        audio = indata[:, 0].copy()  # shape (frames,), float32
        # Pre-buffer (always)
        pre_buffer.append(audio.copy())

        # Silero VAD expects shape (1, T) float32
        audio_tensor = audio.reshape(1, -1).astype(np.float32)
        speech_probs = vad_iterator(audio_tensor, return_seconds=True)

        if speech_probs is not None:
            if "start" in speech_probs:
                if not recording_active:
                    logger.debug("Speech start detected")
                    # Drain pre-buffer into recording
                    recording = [buf.copy() for buf in pre_buffer]
                    recording.append(audio.copy())
                    recording_active = True
                    speech_duration = 0.0
                    silence_start = None

            elif "end" in speech_probs:
                if recording_active:
                    silence_start = time.time()

        # Simple probability check as fallback when VADIterator returns None
        if speech_probs is None and recording_active:
            import torch
            chunk = torch.from_numpy(audio.reshape(1, -1))
            prob = model(chunk, 16000).item()
            if prob > 0.3:
                speech_duration += frames / sr
                recording.append(audio.copy())
                silence_start = None
            else:
                if silence_start is None:
                    silence_start = time.time()
                recording.append(audio.copy())
        elif recording_active:
            speech_duration += frames / sr
            recording.append(audio.copy())

        # Check for end-of-speech by silence timeout
        if recording_active and silence_start is not None:
            if time.time() - silence_start > silence_timeout:
                logger.info(
                    f"End of speech detected ({speech_duration:.1f}s of speech)"
                )
                timestamp = int(time.time())
                filename = f"{save_path}/audio_{timestamp}.wav"
                audio_data = np.concatenate(recording)
                sf.write(filename, audio_data, sr)

                # Reset
                recording_active = False
                recording = []
                pre_buffer.clear()
                speech_duration = 0.0
                silence_start = None
                done = True

    # --- Start audio stream ---
    with sd.InputStream(
        channels=1,
        samplerate=sr,
        blocksize=frame_samples,
        callback=audio_callback,
        dtype=np.float32,
    ):
        logger.info("语音监听已启动 (Silero VAD)")
        try:
            while True:
                if done and filename:
                    yield filename
                    done = False
                    filename = None
                else:
                    time.sleep(0.1)
        except KeyboardInterrupt:
            logger.info("监听已停止")
        finally:
            vad_iterator.reset_states()
