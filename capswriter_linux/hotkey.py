import selectors
import threading
from pathlib import Path

import evdev
from evdev import ecodes


class HotkeyError(RuntimeError):
    pass


class RightCtrlListener:
    def __init__(self, on_press, on_release):
        self._on_press = on_press
        self._on_release = on_release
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
            if ecodes.KEY_RIGHTCTRL in keys:
                self._devices.append(device)
            else:
                device.close()

        if self._devices:
            return

        message = "没有找到可读取的右 Ctrl 键盘设备。"
        if denied:
            message += (
                "\n请为当前用户配置 input 组权限，然后重新登录："
                "\n  sudo usermod -a -G input $USER"
            )
        raise HotkeyError(message)

    def run(self):
        self._open_keyboards()
        self._selector = selectors.DefaultSelector()
        for device in self._devices:
            self._selector.register(device, selectors.EVENT_READ)
            print(f"监听键盘：{device.name} ({device.path})", flush=True)

        try:
            while not self._stop_event.is_set():
                for key, _ in self._selector.select(timeout=0.25):
                    device = key.fileobj
                    for event in device.read():
                        if event.type != ecodes.EV_KEY or event.code != ecodes.KEY_RIGHTCTRL:
                            continue
                        if event.value == 1:
                            self._on_press()
                        elif event.value == 0:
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
