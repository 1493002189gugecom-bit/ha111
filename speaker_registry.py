"""Voiceprint registry utilities for local speaker identification."""

import json
import math
import os


def load_voiceprints(registry_path):
    if not registry_path or not os.path.exists(registry_path):
        return {}

    with open(registry_path, "r", encoding="utf-8") as file:
        data = json.load(file)
    return data if isinstance(data, dict) else {}


def save_voiceprints(registry_path, voiceprints):
    directory = os.path.dirname(registry_path)
    if directory:
        os.makedirs(directory, exist_ok=True)
    with open(registry_path, "w", encoding="utf-8") as file:
        json.dump(voiceprints, file, ensure_ascii=False, indent=2)


def mean_embedding(embeddings):
    if not embeddings:
        raise ValueError("no embeddings to average")

    length = len(embeddings[0])
    total = [0.0] * length
    for embedding in embeddings:
        if len(embedding) != length:
            raise ValueError("embedding dimensions do not match")
        for index, value in enumerate(embedding):
            total[index] += float(value)
    return [value / len(embeddings) for value in total]


def cosine_similarity(left, right):
    if len(left) != len(right):
        raise ValueError("embedding dimensions do not match")

    dot = sum(float(a) * float(b) for a, b in zip(left, right))
    left_norm = math.sqrt(sum(float(a) * float(a) for a in left))
    right_norm = math.sqrt(sum(float(b) * float(b) for b in right))
    if not left_norm or not right_norm:
        return 0.0
    return dot / (left_norm * right_norm)


def match_speaker(embedding, voiceprints, threshold):
    best_speaker = "unknown"
    best_score = -1.0

    for speaker_id, record in voiceprints.items():
        candidate = record.get("embedding")
        if not candidate:
            continue
        score = cosine_similarity(embedding, candidate)
        if score > best_score:
            best_score = score
            best_speaker = speaker_id

    if best_score < threshold:
        return "unknown", best_score
    return best_speaker, best_score


def enroll_speaker(speaker_id, audio_paths, registry_path, embedder):
    if not audio_paths:
        raise ValueError("audio_paths is empty")

    embeddings = [embedder(path) for path in audio_paths]
    averaged = mean_embedding(embeddings)

    voiceprints = load_voiceprints(registry_path)
    voiceprints[speaker_id] = {
        "speaker_id": speaker_id,
        "embedding": averaged,
        "samples": len(audio_paths),
        "audio_paths": list(audio_paths),
    }
    save_voiceprints(registry_path, voiceprints)
    return voiceprints[speaker_id]
