import os

from dotenv import load_dotenv

load_dotenv()
BASE_DIR = os.path.dirname(__file__)

DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_API_URL = os.getenv(
    "DEEPSEEK_API_URL",
    "https://api.deepseek.com/v1/chat/completions",
)

HOME_ASSISTANT_TOKEN = os.getenv("HOME_ASSISTANT_TOKEN", "")
HOME_ASSISTANT_URL = os.getenv("HOME_ASSISTANT_URL", "http://localhost:8123")
WEATHER_ENTITY_ID = os.getenv("WEATHER_ENTITY_ID", "weather.forecast_wo_de_jia")

ASR_ENGINE = os.getenv("ASR_ENGINE", "sensevoice").lower()


def get_bool(name, default=False):
    """Read a boolean environment variable."""
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on", "y"}


TTS_ENABLED = get_bool("TTS_ENABLED", default=True)
CONSOLE_OUTPUT = get_bool("CONSOLE_OUTPUT", default=True)
INPUT_MODE = os.getenv("INPUT_MODE", "voice").lower()

SPEAKER_ID_ENABLED = get_bool("SPEAKER_ID_ENABLED", default=True)
SPEAKER_PROVIDER = os.getenv("SPEAKER_PROVIDER", "placeholder").lower()
DEFAULT_SPEAKER_ID = os.getenv("DEFAULT_SPEAKER_ID", "user_a").strip() or "user_a"
SPEAKER_MODEL_CACHE = os.getenv(
    "SPEAKER_MODEL_CACHE",
    os.path.join(BASE_DIR, "model_cache", "speaker"),
)
SPEAKER_REGISTRY_FILE = os.getenv(
    "SPEAKER_REGISTRY_FILE",
    os.path.join(BASE_DIR, "speaker_voiceprints.json"),
)
SPEAKER_MATCH_THRESHOLD = float(os.getenv("SPEAKER_MATCH_THRESHOLD", "0.65"))
SPEAKER_MODEL_SOURCE = os.getenv(
    "SPEAKER_MODEL_SOURCE",
    "speechbrain/spkrec-ecapa-voxceleb",
)

if not DEEPSEEK_API_KEY:
    print("警告: DEEPSEEK_API_KEY未设置，请在.env文件中配置")
if not HOME_ASSISTANT_TOKEN:
    print("警告: HOME_ASSISTANT_TOKEN未设置，请在.env文件中配置")
