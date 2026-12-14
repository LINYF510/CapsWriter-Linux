import queue
import sys
import threading

import numpy as np

from .config import MIN_RECORD_SECONDS, SAMPLE_RATE
from .hotkey import RightCtrlListener
from .output import TextInjector
from .recognizer import SpeechRecognizer
from .recorder import MicrophoneRecorder


class CapsWriterLinux:
    def __init__(self):
        print("正在加载本地 SenseVoice 模型……", flush=True)
        self.recognizer = SpeechRecognizer()
        self.recorder = MicrophoneRecorder()
        self.injector = TextInjector()
        self.hotkey = RightCtrlListener(self.start_recording, self.stop_recording)

        self._record_lock = threading.Lock()
        self._jobs = queue.Queue()
        self._worker = threading.Thread(target=self._process_jobs, daemon=True)

    def start_recording(self):
        with self._record_lock:
            if self.recorder.active:
                return
            try:
                self.recorder.start()
            except Exception as exc:
                print(f"无法开始录音：{exc}", flush=True)
                return
        print("开始录音……", flush=True)

    def stop_recording(self):
        with self._record_lock:
            if not self.recorder.active:
                return
            audio = self.recorder.stop()

        if audio.size < int(SAMPLE_RATE * MIN_RECORD_SECONDS):
            print("录音时间过短，已忽略。", flush=True)
            return

        self._jobs.put(audio)
        print(f"录音结束（{audio.size / SAMPLE_RATE:.1f} 秒），等待识别……", flush=True)

    def _process_jobs(self):
        while True:
            audio = self._jobs.get()
            if audio is None:
                return
            try:
                text = self.recognizer.transcribe(audio)
                if not text:
                    print("没有识别到语音。", flush=True)
                    continue
                self.injector.inject(text)
                print(f"已上屏并复制：{text}", flush=True)
            except Exception as exc:
                print(f"识别或输出失败：{exc}", flush=True)
            finally:
                self._jobs.task_done()

    def run(self):
        self._worker.start()
        print("就绪：长按右 Ctrl 说话，松开后自动识别并上屏。按 Ctrl+C 退出。", flush=True)
        try:
            self.hotkey.run()
        finally:
            self.hotkey.close()
            if self.recorder.active:
                self.recorder.stop()
            self._jobs.put(None)
            self._worker.join(timeout=2)


def main() -> int:
    try:
        CapsWriterLinux().run()
    except KeyboardInterrupt:
        print("\n已退出。", flush=True)
        return 0
    except Exception as exc:
        print(f"启动失败：{exc}", file=sys.stderr, flush=True)
        return 1
    return 0
