"""CLI helper to enroll speaker voiceprints for local identification."""

import sys

from config import SPEAKER_MODEL_CACHE, SPEAKER_MODEL_SOURCE, SPEAKER_REGISTRY_FILE
from speaker_recognition import _load_speechbrain_embedder
from speaker_registry import enroll_speaker


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    if len(argv) < 2:
        print("用法: python speaker_enrollment.py <speaker_id> <audio1.wav> [audio2.wav ...]")
        return 2

    speaker_id = argv[0].strip().lower()
    audio_paths = argv[1:]
    embedder = _load_speechbrain_embedder(SPEAKER_MODEL_CACHE, SPEAKER_MODEL_SOURCE)
    record = enroll_speaker(
        speaker_id,
        audio_paths,
        registry_path=SPEAKER_REGISTRY_FILE,
        embedder=embedder,
    )
    print(f"已登记说话人: {record['speaker_id']}")
    print(f"样本数: {record['samples']}")
    print(f"注册表: {SPEAKER_REGISTRY_FILE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
