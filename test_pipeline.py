"""Quick pipeline test - no microphone needed."""

import importlib
import os
import sys

# Add ool dir to path
sys.path.insert(0, os.path.dirname(__file__))

# Test 1: Silero VAD module loads
print("=== Test 1: Import silero_vad ===")
from silero_vad import record_audio
print("  OK silero_vad imported")

# Test 2: SenseVoice ASR module loads
print("\n=== Test 2: Import sensevoice_asr ===")
from sensevoice_asr import transcribe
print("  OK sensevoice_asr imported")

# Test 3: Verify main.py imports resolve with sensevoice engine
print("\n=== Test 3: Verify main.py imports (sensevoice) ===")
import config
assert config.ASR_ENGINE == "sensevoice"
try:
    from main import audio_queue, listen_loop, process_loop, handle_result
    print("  OK all main.py imports resolve with sensevoice engine")
except Exception as e:
    print(f"  Import error: {e}")

# Test 4: Verify main.py imports with whisper engine
print("\n=== Test 4: Verify main.py imports (whisper fallback) ===")
import main as main_mod

# Force reimport with whisper engine
config.ASR_ENGINE = "whisper"
importlib.reload(main_mod)
print("  OK main.py imports resolve with whisper engine (old VAD/ASR kept)")

# Reset
config.ASR_ENGINE = "sensevoice"

print("\n=== All tests complete ===")
