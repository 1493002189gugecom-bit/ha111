# SenseVoice Emotion-Aware Response Design

## Goal

Use SenseVoiceSmall's native emotion output to adjust the assistant's response
style for the current utterance. Preserve the model's original emotion label,
keep device-control behavior unchanged, and degrade safely when emotion
recognition is uncertain.

## Scope

This change covers:

- Correct parsing of SenseVoice emotion and audio-event tags.
- Preservation of the raw emotion label in transcription metadata.
- Deterministic mapping from emotion labels to response strategies.
- Passing the response strategy to the LLM response layer.
- Concise console output and focused automated tests.

Audio-event-driven behavior, long-term mood tracking, emotion-based device
automation, and a second emotion model are outside this change.

## Model Labels

The local SenseVoiceSmall vocabulary supports these emotion labels:

- `HAPPY`
- `SAD`
- `ANGRY`
- `NEUTRAL`
- `FEARFUL`
- `DISGUSTED`
- `SURPRISED`
- `OTHER`
- `EMO_UNKNOWN`

`EMO_UNKNOWN` means the model did not make a reliable classification. The
system will not enable `ban_emo_unk`; uncertain audio must remain uncertain
rather than being forced into an emotion class.

## Architecture

The processing flow is:

```text
audio
  -> SenseVoiceSmall
  -> rich-tag parser
  -> transcription metadata
  -> emotion strategy mapper
  -> deterministic response styling
  -> response for the current turn
```

### Rich-Tag Parser

The parser separates these concerns:

- Language tags populate `language`.
- Native emotion tags populate `emotion`.
- Audio-event tags populate `event`.
- ITN tags populate `itn`.
- Recognized text is returned without rich tags.
- The unmodified model output remains available as `raw_text`.

This corrects the current behavior where only tags beginning with `EMO_` are
recognized as emotions and labels such as `HAPPY` can fall through into the
event field.

### Emotion Strategy Mapper

The mapper is deterministic and has no model or network dependency:

| Native emotion | Response strategy | Intended behavior |
| --- | --- | --- |
| `SAD`, `ANGRY`, `FEARFUL` | `gentle` | Warm, concise, and fewer follow-up questions |
| `HAPPY` | `positive` | Natural response with a mildly positive tone |
| `DISGUSTED`, `SURPRISED` | `cautious` | Restrained response without guessing the cause |
| `NEUTRAL`, `OTHER`, `EMO_UNKNOWN` | `normal` | Existing default response behavior |
| Missing or unsupported label | `normal` | Safe fallback |

The native label and mapped strategy are separate fields. Mapping never
overwrites the original model output.

### Response Integration

The current project uses DeepSeek only for intent recognition; user-facing
replies are generated deterministically in `command_processor.py`. The
response layer therefore receives the mapped strategy and applies a
deterministic style rule without making another LLM request. The strategy is
style context only:

- It may alter wording, warmth, brevity, and whether to ask a follow-up.
- It must not alter the recognized user request.
- It must not alter intent classification, device entities, service names,
  control parameters, confirmation requirements, or authorization.
- It applies only to the current utterance and is not persisted as user mood.

The strategy remains present in the processing context so a future
conversational response model can consume the same interface without changing
emotion parsing or device execution.

## Data Contract

The transcription metadata continues to expose the existing fields:

```python
{
    "raw_text": str,
    "text": str,
    "language": str | None,
    "emotion": str | None,
    "event": str | None,
    "itn": bool,
}
```

The processing result adds or derives an emotion response strategy without
removing the native `emotion` value. Existing callers that only consume
recognized text remain compatible.

## Console And Logging

Normal console output shows a compact, human-readable emotion summary only
when an emotion label is available, for example:

```text
[EMOTION] 生气 -> 温和回应
```

The raw SenseVoice tags remain available through debug logging. Duplicate
logging must not be reintroduced.

## Failure Handling

- Missing, malformed, or unknown emotion tags map to `normal`.
- Emotion mapping failure must not block ASR, intent recognition, Home
  Assistant operations, weather queries, or TTS.
- If no transcription metadata is available, the existing response flow runs
  without emotion context.
- Emotion labels are treated as acoustic estimates, not statements about the
  user's actual psychological state.

## Testing

Automated tests will verify:

- Every supported native emotion tag is parsed into `emotion`.
- Emotion tags are not stored as audio events.
- Existing language, event, ITN, raw-text, and cleaned-text parsing remains
  correct.
- Every native emotion maps to the specified response strategy.
- Missing and unsupported labels fall back to `normal`.
- The strategy reaches the response layer for the current turn only.
- Emotion context cannot modify device intent, entity, service, or parameters.
- Console output remains concise and does not duplicate log lines.

## Acceptance Criteria

- A result such as `<|zh|><|ANGRY|><|Speech|><|withitn|>关灯` preserves
  `ANGRY`, recognizes `Speech` as the event, and returns `关灯` as clean text.
- The assistant uses the `gentle` response strategy for that turn.
- The resulting Home Assistant command is identical to the command that would
  be produced without emotion context.
- `EMO_UNKNOWN` and absent emotion tags preserve normal assistant behavior.
- All existing and new automated tests pass.
