from pathlib import Path

import numpy as np
import sherpa_onnx

from .config import LANGUAGE, MODEL_DIR, NUM_THREADS, SAMPLE_RATE


class SpeechRecognizer:
    def __init__(self, model_dir: Path = MODEL_DIR):
        model_path = model_dir / "model.int8.onnx"
        if not model_path.exists():
            model_path = model_dir / "model.onnx"
        tokens_path = model_dir / "tokens.txt"

        missing = [path for path in (model_path, tokens_path) if not path.exists()]
        if missing:
            raise FileNotFoundError(
                "识别模型未下载。请先运行：.venv/bin/python download_model.py"
            )

        self._recognizer = sherpa_onnx.OfflineRecognizer.from_sense_voice(
            model=str(model_path),
            tokens=str(tokens_path),
            num_threads=NUM_THREADS,
            sample_rate=SAMPLE_RATE,
            language=LANGUAGE,
            use_itn=True,
        )

    def transcribe(self, audio: np.ndarray) -> str:
        samples = np.ascontiguousarray(audio, dtype=np.float32).reshape(-1)
        if samples.size == 0:
            return ""

        stream = self._recognizer.create_stream()
        stream.accept_waveform(SAMPLE_RATE, samples)
        self._recognizer.decode_streams([stream])
        return stream.result.text.strip()
