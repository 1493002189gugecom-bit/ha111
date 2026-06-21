"""Formal multi-sample speaker enrollment with automatic sample filtering."""

import os
import sys
import time

import numpy as np
import sounddevice as sd
import soundfile as sf

from config import SPEAKER_MODEL_CACHE, SPEAKER_MODEL_SOURCE, SPEAKER_REGISTRY_FILE
from speaker_recognition import _load_speechbrain_embedder
from speaker_registry import enroll_speaker


def record_fixed_sample(output_path, sample_index, duration=3.0, sample_rate=16000):
    """Record one fixed-length mono sample."""
    _ = sample_index
    frames = int(sample_rate * duration)
    audio = sd.rec(frames, samplerate=sample_rate, channels=1, dtype="float32")
    sd.wait()
    sf.write(output_path, audio, sample_rate)
    return output_path


def score_audio_sample(audio_path, min_duration=1.0, min_rms=0.01):
    """Score an enrollment sample and mark obviously poor samples as rejected."""
    audio, sample_rate = sf.read(audio_path, dtype="float32")
    if getattr(audio, "ndim", 1) > 1:
        audio = audio.mean(axis=1)

    duration = len(audio) / float(sample_rate)
    rms = float(np.sqrt(np.mean(np.square(audio)))) if len(audio) else 0.0
    peak = float(np.max(np.abs(audio))) if len(audio) else 0.0
    silence_ratio = float(np.mean(np.abs(audio) < 0.01)) if len(audio) else 1.0
    clipping_ratio = float(np.mean(np.abs(audio) > 0.98)) if len(audio) else 0.0

    score = 0.0
    score += min(duration / 2.0, 1.0) * 0.35
    score += min(rms / 0.08, 1.0) * 0.35
    score += max(0.0, 1.0 - silence_ratio) * 0.2
    score += max(0.0, 1.0 - clipping_ratio * 10.0) * 0.1

    reject = duration < min_duration or rms < min_rms or silence_ratio > 0.85
    return {
        "path": audio_path,
        "score": round(score, 4),
        "reject": reject,
        "duration": round(duration, 3),
        "rms": round(rms, 5),
        "silence_ratio": round(silence_ratio, 4),
        "clipping_ratio": round(clipping_ratio, 4),
    }


def select_enrollment_samples(scored_samples, keep_count=3):
    """Keep the highest-scoring, non-rejected enrollment samples."""
    accepted = [item for item in scored_samples if not item.get("reject")]
    accepted.sort(key=lambda item: item.get("score", 0.0), reverse=True)
    return accepted[:keep_count]


def _default_output_path(output_dir, sample_index):
    return os.path.join(output_dir, f"sample_{sample_index}.wav")


def run_standard_enrollment(
    speaker_id,
    output_dir,
    registry_path=SPEAKER_REGISTRY_FILE,
    sample_count=5,
    keep_count=3,
    record_func=record_fixed_sample,
    score_func=score_audio_sample,
    enroll_func=enroll_speaker,
    embedder=None,
    output_func=print,
):
    """Record five samples, keep the best ones, and enroll the speaker."""
    os.makedirs(output_dir, exist_ok=True)
    scored = []

    for sample_index in range(1, sample_count + 1):
        output_func(f"[{sample_index}/{sample_count}] 准备录音，按回车后开始")
        if sys.stdin and sys.stdin.isatty():
            input()
        output_path = _default_output_path(output_dir, sample_index)
        output_func("请用自然语气说一句完整的话")
        record_func(output_path, sample_index)
        result = score_func(output_path)
        scored.append(result)
        duration = result.get("duration", "n/a")
        rms = result.get("rms", "n/a")
        output_func(
            f"样本 {sample_index}: score={result['score']}, duration={duration}s, "
            f"rms={rms}, reject={result['reject']}"
        )
        time.sleep(0.2)

    selected = select_enrollment_samples(scored, keep_count=keep_count)
    if len(selected) < keep_count:
        raise RuntimeError("高质量样本不足，请在更安静环境下重试")

    embedder = embedder or _load_speechbrain_embedder(SPEAKER_MODEL_CACHE, SPEAKER_MODEL_SOURCE)
    record = enroll_func(
        speaker_id,
        [item["path"] for item in selected],
        registry_path=registry_path,
        embedder=embedder,
    )
    record["selected_samples"] = selected
    return record


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    if len(argv) < 1:
        print("用法: python standard_speaker_enrollment.py <speaker_id> [output_dir]")
        return 2

    speaker_id = argv[0].strip().lower()
    output_dir = argv[1] if len(argv) > 1 else os.path.join("voice", speaker_id)
    record = run_standard_enrollment(speaker_id, output_dir=output_dir)
    print(f"已登记说话人: {record['speaker_id']}")
    print(f"入库样本数: {record['samples']}")
    print(f"注册表: {SPEAKER_REGISTRY_FILE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
