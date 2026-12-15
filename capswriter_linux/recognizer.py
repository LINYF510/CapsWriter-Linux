import ctypes
import gc
import threading
from pathlib import Path

import numpy as np
import sherpa_onnx

from .config import LANGUAGE, MODEL_DIR, MODEL_IDLE_SECONDS, NUM_THREADS, SAMPLE_RATE


class SpeechRecognizer:
    def __init__(self, model_dir: Path = MODEL_DIR, idle_seconds: float = MODEL_IDLE_SECONDS):
        if idle_seconds <= 0:
            raise ValueError("MODEL_IDLE_SECONDS 必须大于 0")
        self._model_dir = model_dir
        self._idle_seconds = idle_seconds
        self._recognizer = None
        self._lock = threading.Lock()
        self._timer = None
        self._generation = 0

    def _load_locked(self):
        if self._recognizer is not None:
            return self._recognizer

        model_path = self._model_dir / "model.int8.onnx"
        if not model_path.exists():
            model_path = self._model_dir / "model.onnx"
        tokens_path = self._model_dir / "tokens.txt"

        missing = [path for path in (model_path, tokens_path) if not path.exists()]
        if missing:
            from .model_fetch import ensure_model

            print("未检测到识别模型，开始自动下载……", flush=True)
            ensure_model(self._model_dir)
            # 下载后重新选择模型文件，兼容此前只剩 model.onnx 的目录。
            model_path = self._model_dir / "model.int8.onnx"
            if not model_path.exists():
                model_path = self._model_dir / "model.onnx"

        print("正在加载本地 SenseVoice 模型……", flush=True)
        self._recognizer = sherpa_onnx.OfflineRecognizer.from_sense_voice(
            model=str(model_path),
            tokens=str(tokens_path),
            num_threads=NUM_THREADS,
            sample_rate=SAMPLE_RATE,
            language=LANGUAGE,
            use_itn=True,
        )
        print("模型加载完成。", flush=True)
        return self._recognizer

    def _schedule_unload_locked(self):
        self._generation += 1
        if self._timer is not None:
            self._timer.cancel()
        self._timer = threading.Timer(
            self._idle_seconds,
            self._unload_if_idle,
            args=(self._generation,),
        )
        self._timer.daemon = True
        self._timer.start()

    @staticmethod
    def _release_model_memory():
        gc.collect()
        # glibc 可能在对象释放后继续保留堆内存，主动归还空闲页面。
        ctypes.CDLL("libc.so.6").malloc_trim(0)

    def _unload_if_idle(self, generation):
        with self._lock:
            if generation != self._generation or self._recognizer is None:
                return
            self._recognizer = None
            self._timer = None
            self._release_model_memory()
        print(f"模型已闲置 {self._idle_seconds:g} 秒，自动卸载完成。", flush=True)

    def preload(self):
        with self._lock:
            self._load_locked()
            self._schedule_unload_locked()

    def transcribe(self, audio: np.ndarray) -> str:
        samples = np.ascontiguousarray(audio, dtype=np.float32).reshape(-1)
        if samples.size == 0:
            return ""

        with self._lock:
            recognizer = self._load_locked()
            try:
                stream = recognizer.create_stream()
                stream.accept_waveform(SAMPLE_RATE, samples)
                recognizer.decode_streams([stream])
                return stream.result.text.strip()
            finally:
                self._schedule_unload_locked()

    def close(self):
        with self._lock:
            self._generation += 1
            if self._timer is not None:
                self._timer.cancel()
                self._timer = None
            self._recognizer = None
