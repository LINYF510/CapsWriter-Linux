import selectors
import threading
import time
from pathlib import Path

import evdev
from evdev import ecodes


class HotkeyError(RuntimeError):
    pass


class HotkeyListener:
    def __init__(self, key_name, on_press, on_release, hold_seconds):
        try:
            self._key_code = getattr(ecodes, f"KEY_{key_name.upper()}")
        except AttributeError as exc:
            raise HotkeyError(f"未知快捷键：{key_name}") from exc
        if hold_seconds <= 0:
            raise ValueError("HOTKEY_HOLD_SECONDS 必须大于 0")
        self._key_name = key_name
        self._on_press = on_press
        self._on_release = on_release
        self._hold_seconds = hold_seconds
        self._stop_event = threading.Event()
        self._devices = []
        self._selector = None

    def _open_keyboards(self):
        denied = []
        for path in sorted(Path("/dev/input").glob("event*")):
            try:
                device = evdev.InputDevice(path)
            except PermissionError:
                denied.append(path)
                continue
            except OSError:
                continue

            keys = device.capabilities().get(ecodes.EV_KEY, [])
            if self._key_code in keys:
                self._devices.append(device)
            else:
                device.close()

        if self._devices:
            return

        message = f"没有找到可读取的 {self._key_name} 键盘设备。"
        if denied:
            message += (
                "\n请为当前用户配置键盘设备读取权限（推荐 udev uaccess 规则，"
                "\n详见 readme「evdev 长按模式」一节），或执行："
                "\n  sudo usermod -a -G input $USER 并重新登录"
            )
        raise HotkeyError(message)

    def run(self):
        self._open_keyboards()
        self._selector = selectors.DefaultSelector()
        for device in self._devices:
            self._selector.register(device, selectors.EVENT_READ)
            print(f"监听键盘：{device.name} ({device.path})", flush=True)

        pressed = False
        activated = False
        deadline = 0.0
        try:
            while not self._stop_event.is_set():
                timeout = 0.25
                if pressed and not activated:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        activated = True
                        self._on_press()
                    else:
                        timeout = min(timeout, remaining)

                for key, _ in self._selector.select(timeout=timeout):
                    device = key.fileobj
                    for event in device.read():
                        if event.type != ecodes.EV_KEY or event.code != self._key_code:
                            continue
                        if event.value == 1:
                            if not pressed:
                                pressed = True
                                deadline = time.monotonic() + self._hold_seconds
                        elif event.value == 0:
                            should_stop = pressed and activated
                            pressed = False
                            activated = False
                            if should_stop:
                                self._on_release()
        finally:
            self.close()

    def close(self):
        self._stop_event.set()
        if self._selector is not None:
            self._selector.close()
            self._selector = None
        for device in self._devices:
            device.close()
        self._devices = []
