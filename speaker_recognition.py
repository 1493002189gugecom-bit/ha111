"""Pluggable speaker identification entry point."""

import os
import re
from pathlib import Path

import soundfile as sf
import torch
from config import (
    DEFAULT_SPEAKER_ID,
    SPEAKER_ID_ENABLED,
    SPEAKER_MATCH_THRESHOLD,
    SPEAKER_MODEL_CACHE,
    SPEAKER_MODEL_SOURCE,
    SPEAKER_PROVIDER,
    SPEAKER_REGISTRY_FILE,
)
from speechbrain.utils.fetching import FetchConfig, LocalStrategy
from speaker_profiles import normalize_speaker_id
from speaker_registry import load_voiceprints, match_speaker

KNOWN_SPEAKER_HINTS = ("user_a", "user_b", "guest", "unknown")
_SPEECHBRAIN_EMBEDDER = None


def _normalize_result(speaker_id, source, confidence=1.0, **extra):
    result = {
        "speaker_id": normalize_speaker_id(speaker_id, default="unknown"),
        "source": source,
        "confidence": float(confidence),
    }
    result.update(extra)
    return result


def _speaker_from_filename(audio_path, default_speaker_id):
    if not audio_path:
        return default_speaker_id

    stem = Path(audio_path).stem.lower()
    for hint in KNOWN_SPEAKER_HINTS:
        if hint in stem:
            return hint

    match = re.search(r"speaker[-_]?([a-z0-9]+)", stem)
    if match:
        return f"user_{match.group(1)}"

    return default_speaker_id


def _run_custom_recognizer(recognizer, audio_path, default_speaker_id):
    result = recognizer(audio_path)
    if isinstance(result, dict):
        speaker_id = result.get("speaker_id", default_speaker_id)
        source = result.get("source", "custom")
        confidence = result.get("confidence", 1.0)
        normalized = _normalize_result(speaker_id, source, confidence)
        for key, value in result.items():
            normalized.setdefault(key, value)
        return normalized

    if isinstance(result, str):
        return _normalize_result(result, "custom", 1.0)

    return _normalize_result(
        default_speaker_id,
        "custom_fallback",
        0.0,
        error="invalid recognizer output",
    )


def _placeholder_recognizer(audio_path, default_speaker_id):
    env_hint = os.getenv("SIMULATED_SPEAKER_ID")
    if env_hint:
        return _normalize_result(env_hint, "placeholder", 1.0)

    return _normalize_result(
        _speaker_from_filename(audio_path, default_speaker_id),
        "placeholder",
        1.0,
    )


def _load_speechbrain_embedder(savedir, source):
    global _SPEECHBRAIN_EMBEDDER

    if _SPEECHBRAIN_EMBEDDER is None:
        from speechbrain.inference.speaker import EncoderClassifier

        os.makedirs(savedir, exist_ok=True)
        classifier = EncoderClassifier.from_hparams(**_speechbrain_loader_kwargs(savedir, source))

        def embed_audio(audio_path):
            waveform, sample_rate = _load_audio_for_embedding(audio_path)
            normalized = classifier.audio_normalizer(waveform, sample_rate)
            embedding = classifier.encode_batch(normalized)
            flat = embedding.squeeze().detach().cpu().numpy().astype("float32")
            return flat.tolist()

        _SPEECHBRAIN_EMBEDDER = embed_audio

    return _SPEECHBRAIN_EMBEDDER


def _speechbrain_loader_kwargs(savedir, source=SPEAKER_MODEL_SOURCE):
    required = (
        "hyperparams.yaml",
        "embedding_model.ckpt",
        "classifier.ckpt",
        "label_encoder.txt",
        "mean_var_norm_emb.ckpt",
    )
    allow_network = not all(os.path.exists(os.path.join(savedir, name)) for name in required)
    return {
        "source": source,
        "savedir": savedir,
        "run_opts": {"device": "cpu"},
        "local_strategy": LocalStrategy.COPY_SKIP_CACHE,
        "fetch_config": FetchConfig(allow_network=allow_network),
    }


def _load_audio_for_embedding(audio_path):
    waveform, sample_rate = sf.read(audio_path, dtype="float32")
    if getattr(waveform, "ndim", 1) > 1:
        waveform = waveform.mean(axis=1)
    return torch.tensor(waveform), sample_rate


def _local_embedding_recognizer(
    audio_path,
    default_speaker_id,
    model_cache,
    registry_path,
    match_threshold,
    backend=None,
):
    voiceprints = load_voiceprints(registry_path)
    if not voiceprints:
        return _normalize_result(
            default_speaker_id,
            "local_embedding",
            0.0,
            score=0.0,
            ready=False,
            reason="no registered voiceprints",
            registry_path=registry_path,
        )

    try:
        embedder = backend or _load_speechbrain_embedder(model_cache, SPEAKER_MODEL_SOURCE)
    except ImportError as error:
        return _normalize_result(
            default_speaker_id,
            "local_embedding",
            0.0,
            score=0.0,
            ready=False,
            reason=f"speechbrain unavailable: {error}",
            registry_path=registry_path,
            model_cache=model_cache,
        )

    embedding = embedder(audio_path)
    speaker_id, score = match_speaker(embedding, voiceprints, match_threshold)
    return _normalize_result(
        speaker_id,
        "local_embedding",
        max(score, 0.0),
        score=score,
        ready=True,
        registry_path=registry_path,
        model_cache=model_cache,
    )


def identify_speaker(
    audio_path=None,
    recognizer=None,
    enabled=SPEAKER_ID_ENABLED,
    provider=SPEAKER_PROVIDER,
    default_speaker_id=DEFAULT_SPEAKER_ID,
    model_cache=SPEAKER_MODEL_CACHE,
    registry_path=SPEAKER_REGISTRY_FILE,
    match_threshold=SPEAKER_MATCH_THRESHOLD,
    backend=None,
):
    """Return a normalized speaker result without binding to one model."""
    if not enabled:
        return _normalize_result("unknown", "disabled", 0.0)

    if recognizer is not None:
        return _run_custom_recognizer(recognizer, audio_path, default_speaker_id)

    provider = (provider or "placeholder").strip().lower()
    if provider == "local_embedding":
        return _local_embedding_recognizer(
            audio_path,
            default_speaker_id,
            model_cache,
            registry_path,
            match_threshold,
            backend=backend,
        )

    return _placeholder_recognizer(audio_path, default_speaker_id)
