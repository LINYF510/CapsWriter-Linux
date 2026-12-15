import queue
import socket
import sys
import threading

from .config import (
    HOTKEY,
    HOTKEY_HOLD_SECONDS,
    MIN_RECORD_SECONDS,
    MODEL_IDLE_SECONDS,
    SAMPLE_RATE,
    SOCKET_PATH,
)
from .output import TextInjector, notify
from .recognizer import SpeechRecognizer
from .recorder import MicrophoneRecorder


class CapsWriterDaemon:
    def __init__(self):
        self.recognizer = SpeechRecognizer()
        self.recorder = MicrophoneRecorder()
        self.injector = TextInjector()
        self.hotkey = None

        self._record_lock = threading.Lock()
        self._jobs = queue.Queue()
        self._worker = threading.Thread(target=self._process_jobs, daemon=True)
        self._server = None

    def toggle_recording(self):
        if self.recorder.active:
            self.stop_recording()
        else:
            self.start_recording()

    def start_recording(self):
        with self._record_lock:
            if self.recorder.active:
                return
            try:
                self.recorder.start()
            except Exception as exc:
                print(f"无法开始录音：{exc}", flush=True)
                notify(f"无法开始录音：{exc}", 4000)
                return
        print("开始录音……", flush=True)
        notify("开始录音，再按一次快捷键结束并识别。")
        threading.Thread(target=self._preload, daemon=True).start()

    def _preload(self):
        try:
            self.recognizer.preload()
        except Exception as exc:
            print(f"模型预加载失败，将在识别时重试：{exc}", flush=True)

    def stop_recording(self):
        with self._record_lock:
            if not self.recorder.active:
                return
            audio = self.recorder.stop()

        seconds = audio.size / SAMPLE_RATE
        if seconds < MIN_RECORD_SECONDS:
            print(f"录音仅 {seconds:.2f} 秒，低于阈值，已忽略。", flush=True)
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
                injected = self.injector.inject(text)
                if injected:
                    print(f"已发送粘贴指令，结果已复制：{text}", flush=True)
                else:
                    print(f"已复制到剪贴板（自动上屏不可用）：{text}", flush=True)
                    notify("识别结果已复制到剪贴板，请按 Ctrl+V 粘贴。", 4000)
            except Exception as exc:
                print(f"识别或输出失败：{exc}", flush=True)
                notify(f"识别或输出失败：{exc}", 4000)
            finally:
                self._jobs.task_done()

    def _handle_command(self, command: str) -> bytes:
        if command == "toggle":
            self.toggle_recording()
        elif command == "start":
            self.start_recording()
        elif command == "stop":
            self.stop_recording()
        else:
            return b"error\n"
        return b"ok\n"

    def _prepare_socket(self):
        SOCKET_PATH.parent.mkdir(parents=True, exist_ok=True)
        if not SOCKET_PATH.exists():
            return
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as probe:
                probe.settimeout(0.5)
                probe.connect(str(SOCKET_PATH))
        except OSError:
            SOCKET_PATH.unlink()
        else:
            raise RuntimeError("守护进程已在运行，请勿重复启动。")

    def _serve(self):
        while True:
            connection, _ = self._server.accept()
            with connection:
                try:
                    command = connection.recv(64).decode("utf-8").strip()
                    connection.sendall(self._handle_command(command))
                except OSError:
                    continue

    def run(self, evdev_hotkey: bool = False):
        self._prepare_socket()
        self._worker.start()
        self._server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self._server.bind(str(SOCKET_PATH))
        self._server.listen()

        print(f"就绪：通过桌面环境快捷键执行 capswriter-linux toggle 开始/停止录音。", flush=True)
        print(f"命令通道：{SOCKET_PATH}", flush=True)
        print(f"模型按需加载，闲置 {MODEL_IDLE_SECONDS} 秒后自动卸载。", flush=True)

        if evdev_hotkey:
            from .hotkey import HotkeyListener

            self.hotkey = HotkeyListener(
                HOTKEY,
                self.start_recording,
                self.stop_recording,
                HOTKEY_HOLD_SECONDS,
            )
            threading.Thread(target=self.hotkey.run, daemon=True).start()
            print(
                f"evdev 长按模式已启用：按住 {HOTKEY} "
                f"{HOTKEY_HOLD_SECONDS * 1000:.0f} 毫秒录音，松开识别。",
                flush=True,
            )

        try:
            self._serve()
        finally:
            self.close()

    def close(self):
        if self.hotkey is not None:
            self.hotkey.close()
        if self._server is not None:
            self._server.close()
            self._server = None
        SOCKET_PATH.unlink(missing_ok=True)
        if self.recorder.active:
            self.recorder.stop()
        self._jobs.put(None)
        self._worker.join(timeout=2)
        self.injector.close()
        self.recognizer.close()


def run_daemon(evdev_hotkey: bool = False) -> int:
    try:
        CapsWriterDaemon().run(evdev_hotkey=evdev_hotkey)
    except KeyboardInterrupt:
        print("\n已退出。", flush=True)
        return 0
    except Exception as exc:
        print(f"启动失败：{exc}", file=sys.stderr, flush=True)
        return 1
    return 0
