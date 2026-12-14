import threading

import numpy as np
import sounddevice as sd

from .config import SAMPLE_RATE


class MicrophoneRecorder:
    def __init__(self):
        self._lock = threading.Lock()
        self._stream = None
        self._chunks = []

    @property
    def active(self) -> bool:
        with self._lock:
            return self._stream is not None

    def _callback(self, indata, frames, time_info, status):
        del frames, time_info
        if status:
            print(f"录音状态：{status}", flush=True)
        self._chunks.append(indata.copy())

    def start(self):
        with self._lock:
            if self._stream is not None:
                return
            self._chunks = []
            stream = sd.InputStream(
                samplerate=SAMPLE_RATE,
                channels=1,
                dtype="float32",
                blocksize=SAMPLE_RATE // 10,
                callback=self._callback,
            )
            try:
                stream.start()
            except Exception:
                stream.close()
                self._chunks = []
                raise
            self._stream = stream

    def stop(self) -> np.ndarray:
        with self._lock:
            stream = self._stream
            self._stream = None
        if stream is None:
            return np.empty(0, dtype=np.float32)

        try:
            stream.stop()
        finally:
            stream.close()

        with self._lock:
            chunks = self._chunks
            self._chunks = []
        if not chunks:
            return np.empty(0, dtype=np.float32)
        return np.concatenate(chunks).reshape(-1)
