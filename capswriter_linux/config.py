from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
MODEL_DIR = BASE_DIR / "models" / "SenseVoiceSmall"

SAMPLE_RATE = 16000
MIN_RECORD_SECONDS = 0.25
NUM_THREADS = 8
LANGUAGE = "auto"
